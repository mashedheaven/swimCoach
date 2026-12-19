package com.swimsensei.app

import android.net.Uri
import android.provider.OpenableColumns
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

private val STAGES = listOf("Loading AI models", "Extracting frames", "Detecting pose", "Running stroke classifiers",
    "Measuring biomechanics", "Rendering feedback")

@Composable
fun AnalyzeScreen(app: SwimSenseiApp, done: (Int) -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var video by remember { mutableStateOf<File?>(null) }
    var strokeHint by remember { mutableStateOf("") }
    var consent by remember { mutableStateOf(false) }
    var stage by remember { mutableStateOf<String?>(null) }
    var progress by remember { mutableStateOf(0f) }
    var error by remember { mutableStateOf<String?>(null) }
    var tips by remember { mutableStateOf<List<String>>(emptyList()) }
    var pendingRecording by remember { mutableStateOf<File?>(null) }
    var recordedAt by remember { mutableStateOf<String?>(null) }   // when filming started: matches a watch swim

    fun importUri(uri: Uri) {
        scope.launch {
            val (file, taken) = withContext(Dispatchers.IO) {
                val name = context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
                    if (it.moveToFirst()) it.getString(0) else null
                } ?: "swim.mp4"
                // the photo picker shares when the video was taken; the server falls back to the file's metadata
                val takenMs = runCatching {
                    context.contentResolver.query(uri, arrayOf("datetaken"), null, null, null)?.use {
                        if (it.moveToFirst() && !it.isNull(0)) it.getLong(0) else null
                    }
                }.getOrNull()
                val dst = File(context.cacheDir, "upload-${System.currentTimeMillis()}-$name")
                context.contentResolver.openInputStream(uri)?.use { input -> dst.outputStream().use { input.copyTo(it) } }
                dst to takenMs
            }
            video = file
            recordedAt = taken?.takeIf { it > 0 }?.let { java.time.Instant.ofEpochMilli(it).toString() }
        }
    }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri -> uri?.let(::importUri) }
    val recorder = rememberLauncherForActivityResult(ActivityResultContracts.CaptureVideo()) { ok ->
        val f = pendingRecording
        if (ok && f != null) {
            video = f
            // the camera finishes writing the file when recording stops: start = last modified − length
            val durMs = runCatching {
                android.media.MediaMetadataRetriever().use { r ->
                    r.setDataSource(f.path)
                    r.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull()
                }
            }.getOrNull()
            recordedAt = durMs?.let { java.time.Instant.ofEpochMilli(f.lastModified() - it).toString() }
        }
    }

    Column(Modifier.fillMaxSize().background(Color(0xFFF5F7FA)).statusBarsPadding().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Analyse a swim", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
        SectionCard("Video") {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button({ picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.VideoOnly)) }) { Text("Choose a video") }
                OutlinedButton({
                    val dir = File(context.cacheDir, "recordings").apply { mkdirs() }
                    val f = File(dir, "rec-${System.currentTimeMillis()}.mp4")
                    pendingRecording = f
                    recorder.launch(FileProvider.getUriForFile(context, "com.swimsensei.app.files", f))
                }) { Text("Record") }
            }
            video?.let { Text("🎞 ${it.name.substringAfter('-').substringAfter('-')}", color = Color.DarkGray) }
            Text("Side-on, whole body in frame, steady camera, 10–60 s of continuous swimming. Only the first 60 s are analysed.",
                style = MaterialTheme.typography.bodySmall, color = Color.Gray)
        }
        SectionCard("Stroke (optional)") {
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                listOf("" to "Auto", "freestyle" to "Free", "breaststroke" to "Breast", "butterfly" to "Fly").forEach { (v, l) ->
                    FilterChip(strokeHint == v, { strokeHint = v }, label = { Text(l) })
                }
            }
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Checkbox(consent, { consent = it })
            Text("I have consent from everyone in this video")
        }
        error?.let { e -> ErrorText(e); tips.forEach { Text("• $it", style = MaterialTheme.typography.bodySmall) } }
        if (stage != null) {
            Text(stage!!)
            LinearProgressIndicator(progress = { progress }, modifier = Modifier.fillMaxWidth())
        } else {
            Button(
                enabled = video != null && consent,
                modifier = Modifier.fillMaxWidth(),
                onClick = {
                    val file = video ?: return@Button
                    error = null; tips = emptyList(); stage = "Uploading…"; progress = 0.05f
                    scope.launch {
                        try {
                            val job = app.api.uploadVideo(file, strokeHint.ifBlank { null }, recordedAt)
                            while (true) {
                                delay(1500)
                                val s = app.api.job(job.jobId)
                                if (s.status == "done" && s.result?.videoId != null) { stage = null; done(s.result!!.videoId!!); return@launch }
                                if (s.status == "error") { stage = null; error = s.error ?: "Analysis failed"; tips = s.tips ?: emptyList(); return@launch }
                                val i = STAGES.indexOf(s.stage).coerceAtLeast(0)
                                stage = "${s.stage ?: "Working"}…"
                                progress = (0.1 + (i + (s.stageProgress ?: 0.0)) / STAGES.size * 0.85).toFloat().coerceAtMost(0.95f)
                            }
                        } catch (e: Exception) { stage = null; error = app.errorText(e) }
                    }
                },
            ) { Text("Analyse") }
        }
    }
}

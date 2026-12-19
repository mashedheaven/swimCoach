package com.swimsensei.app

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import com.swimsensei.shared.Analysis
import com.swimsensei.shared.Fmt
import com.swimsensei.shared.HistoryRow
import com.swimsensei.shared.LinkedDevice
import com.swimsensei.shared.SwimSession
import com.swimsensei.shared.WatchSummary
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

@Composable
fun LoginScreen(app: SwimSenseiApp) {
    var signingUp by remember { mutableStateOf(false) }
    var name by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var server by remember { mutableStateOf(app.settings.serverUrl) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()

    Column(
        Modifier.fillMaxSize().statusBarsPadding().verticalScroll(rememberScrollState()).padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Spacer(Modifier.height(32.dp))
        Text("SwimSensei", style = MaterialTheme.typography.displaySmall, fontWeight = FontWeight.Bold)
        Text("Your AI swim coach", color = Color.Gray)
        SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
            SegmentedButton(!signingUp, { signingUp = false }, SegmentedButtonDefaults.itemShape(0, 2)) { Text("Log in") }
            SegmentedButton(signingUp, { signingUp = true }, SegmentedButtonDefaults.itemShape(1, 2)) { Text("Sign up") }
        }
        if (signingUp) OutlinedTextField(name, { name = it }, label = { Text("Name") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
        OutlinedTextField(email, { email = it.trim() }, label = { Text("Email") }, modifier = Modifier.fillMaxWidth(), singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email))
        OutlinedTextField(password, { password = it }, label = { Text("Password") }, modifier = Modifier.fillMaxWidth(), singleLine = true,
            visualTransformation = PasswordVisualTransformation(), keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password))
        error?.let { ErrorText(it) }
        Button(
            onClick = {
                app.settings.serverUrl = server
                busy = true; error = null
                scope.launch {
                    try {
                        if (signingUp) app.api.signup(name, email, password)
                        val r = app.api.login(email, password)
                        app.settings.token = r.token
                        Session.user = r.user
                    } catch (e: Exception) { error = e.message } finally { busy = false }
                }
            },
            enabled = !busy && email.isNotBlank() && password.isNotBlank() && (!signingUp || name.isNotBlank()),
            modifier = Modifier.fillMaxWidth(),
        ) { if (busy) CircularProgressIndicator(Modifier.size(18.dp), color = Color.White, strokeWidth = 2.dp) else Text(if (signingUp) "Create account" else "Log in") }
        HorizontalDivider()
        OutlinedTextField(server, { server = it }, label = { Text("Server") }, modifier = Modifier.fillMaxWidth(), singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
            supportingText = { Text("Your computer's Wi-Fi address, port 5001. The emulator uses http://10.0.2.2:5001.") })
    }
}

@Composable
fun DashboardScreen(app: SwimSenseiApp, open: (Int) -> Unit) {
    var rows by remember { mutableStateOf<List<HistoryRow>>(emptyList()) }
    var summary by remember { mutableStateOf<WatchSummary?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }
    LaunchedEffect(Unit) {
        try {
            rows = app.api.history()
            summary = runCatching { app.api.watchSummary() }.getOrNull()
        } catch (e: Exception) { error = app.errorText(e) }
        loading = false
    }
    val latest = rows.lastOrNull()
    val scored = rows.mapNotNull { it.score }
    LazyColumn(Modifier.fillMaxSize().background(Color(0xFFF5F7FA)).statusBarsPadding(), contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { Text("SwimSensei", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold) }
        error?.let { item { ErrorText(it) } }
        item {
            SectionCard {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                    ScoreRing(latest?.score, 96.dp)
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("Hi ${Session.user?.name ?: "swimmer"}", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        if (latest != null) {
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                                StrokeChip(latest.confirmedStroke ?: latest.stroke)
                                Text(latest.skillLevel ?: "", style = MaterialTheme.typography.labelMedium, color = Color.Gray)
                            }
                            Text("Latest · ${Fmt.date(latest.uploadTime)}", style = MaterialTheme.typography.labelMedium, color = Color.Gray)
                        } else if (!loading) Text("Analyse your first swim to get a score.", color = Color.Gray)
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    StatTile("Sessions", "${rows.size}")
                    StatTile("Average", if (scored.isEmpty()) "–" else pct(scored.average()))
                    StatTile("Watch swims", "${summary?.week?.sessions ?: 0}", "this week")
                }
            }
        }
        summary?.latestAnalysis?.topCue?.let { cue ->
            item {
                SectionCard("Focus for your next swim") {
                    Text(cue)
                    summary?.latestAnalysis?.drill?.let { Text("Drill: ${it.name}${it.reps?.let { r -> " · $r" } ?: ""}", color = Pool) }
                }
            }
        }
        item { Text("Analyses", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold) }
        if (loading) item { CircularProgressIndicator() }
        items(rows.reversed(), key = { it.videoId }) { r ->
            SectionCard {
                Row(Modifier.fillMaxWidth().clickable { open(r.videoId) }, verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(r.filename ?: "Video ${r.videoId}", maxLines = 1)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                            StrokeChip(r.confirmedStroke ?: r.stroke)
                            Text(Fmt.date(r.uploadTime), style = MaterialTheme.typography.labelSmall, color = Color.Gray)
                        }
                    }
                    Text(pct(r.score), style = MaterialTheme.typography.titleLarge, color = Pool, fontWeight = FontWeight.Bold)
                }
            }
        }
    }
}

@Composable
fun AnalysisScreen(app: SwimSenseiApp, videoId: Int, back: () -> Unit) {
    var a by remember { mutableStateOf<Analysis?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf<String?>(null) }
    var choosing by remember { mutableStateOf(false) }
    var reload by remember { mutableStateOf(0) }
    val scope = rememberCoroutineScope()
    LaunchedEffect(reload) {
        try { a = app.api.analysis(videoId) } catch (e: Exception) { error = app.errorText(e) }
    }
    fun confirm(stroke: String) {
        choosing = false
        scope.launch {
            try {
                val r = app.api.setStroke(videoId, stroke)
                r.jobId?.let { job ->
                    busy = "Re-analysing as $stroke…"
                    while (true) {
                        delay(2000)
                        val s = app.api.job(job)
                        if (s.status == "done") break
                        if (s.status == "error") throw Exception(s.error ?: "Re-analysis failed")
                        busy = "${s.stage ?: "Re-analysing"}…"
                    }
                }
                busy = null; reload++
            } catch (e: Exception) { busy = null; error = app.errorText(e) }
        }
    }

    Column(Modifier.fillMaxSize().background(Color(0xFFF5F7FA)).statusBarsPadding().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        TextButton(onClick = back) { Text("‹ Back") }
        error?.let { ErrorText(it) }
        val an = a ?: run { if (error == null) CircularProgressIndicator(); return@Column }
        SectionCard {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                ScoreRing(an.scores.overall)
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    StrokeChip(an.stroke)
                    an.skillLevel?.let { Text(it, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold) }
                    Text(an.filename ?: "", style = MaterialTheme.typography.labelSmall, color = Color.Gray)
                }
            }
            Column(Modifier.fillMaxWidth().background(PoolLight, RoundedCornerShape(12.dp)).padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                when {
                    busy != null -> Row(verticalAlignment = Alignment.CenterVertically) { CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp); Spacer(Modifier.width(8.dp)); Text(busy!!) }
                    an.confirmedStroke != null -> Text("✓ You confirmed ${an.confirmedStroke!!.replaceFirstChar { it.uppercase() }}", color = Good)
                    choosing -> Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        listOf("freestyle", "breaststroke", "butterfly").filter { it != an.stroke }.forEach { s ->
                            OutlinedButton({ confirm(s) }) { Text(s.replaceFirstChar { it.uppercase() }) }
                        }
                    }
                    else -> {
                        Text("Is ${an.stroke.replaceFirstChar { it.uppercase() }} right? (${(an.classification.confidence * 100).toInt()}% confidence)")
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button({ confirm(an.stroke) }) { Text("Yes, correct") }
                            OutlinedButton({ choosing = true }) { Text("Wrong stroke?") }
                        }
                    }
                }
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            StatTile("Technique", pct(an.scores.technique), "vs experts")
            StatTile("Rhythm", pct(an.scores.consistency), if (an.scores.consistency == null) "not measurable" else "consistency")
        }
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            StatTile("Stroke rate", an.metrics?.strokeRate?.let { "${Math.round(it)}/min" } ?: "–",
                (if (an.metrics?.strokeRateSource == "watch") "by your watch · " else "") +
                    (an.metrics?.referenceStrokeRate?.let { "experts ~${it.toInt()}/min" } ?: ""))
            StatTile("Normal postures", pct(an.scores.anomalyFree), "anomaly-free")
        }
        // what a watch worn during the clip felt (its accelerometer + gyroscope), and how it changed the result
        an.watch?.let { w ->
            w.probabilities?.let { probs ->
                SectionCard("Your watch during this clip") {
                    val swimPct = w.swimmingFraction?.takeIf { it < 0.95 }?.let { " (swimming ${Math.round(it * 100)}% of the clip)" } ?: ""
                    Text("Wrist motion says ${(w.style ?: "–").replaceFirstChar { it.uppercase() }}$swimPct", fontWeight = FontWeight.SemiBold)
                    ProbabilityBars(probs)
                    w.fused?.let { f ->
                        Text("Video and watch combined: ${f.stroke.replaceFirstChar { it.uppercase() }} ${Math.round(f.confidence * 100)}%")
                        f.note?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = Color.Gray) }
                    }
                    w.strokeRate?.let { Text("Stroke rate ${Math.round(it)}/min, measured at the wrist", style = MaterialTheme.typography.bodySmall, color = Color.Gray) }
                    if (w.aligned == false) Text("This video's time didn't line up with the swim, so this is the whole swim's average.",
                        style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                    val suggestion = w.suggests
                    if (suggestion != null && an.confirmedStroke == null) {
                        Button({ confirm(suggestion) }) { Text("Re-analyse as ${suggestion.replaceFirstChar { it.uppercase() }}") }
                    }
                }
            }
        }
        an.feedback?.cues?.takeIf { it.isNotEmpty() }?.let { cues ->
            SectionCard("What to work on") {
                cues.forEach { c ->
                    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        Spacer(Modifier.padding(top = 6.dp).size(10.dp).clip(CircleShape).background(
                            when (c.severity) { "fix" -> Bad; "watch" -> Warn; else -> Good }))
                        Column {
                            Text(c.label ?: "Tip", fontWeight = FontWeight.SemiBold)
                            Text(c.message ?: "", color = Color.DarkGray)
                        }
                    }
                }
            }
        }
        an.frames?.takeIf { it.isNotEmpty() }?.let { frames ->
            SectionCard("Annotated frames") {
                LazyRow(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    items(frames) { f ->
                        Column {
                            AsyncImage(model = app.api.mediaUrl(f.url), contentDescription = "Frame at ${f.time} s",
                                contentScale = ContentScale.Crop, modifier = Modifier.size(160.dp, 100.dp).clip(RoundedCornerShape(10.dp)))
                            Text("%.1f s%s".format(f.time, if (f.anomaly == true) " · unusual" else ""), style = MaterialTheme.typography.labelSmall,
                                color = if (f.anomaly == true) Warn else Color.Gray)
                        }
                    }
                }
            }
        }
        an.drills?.takeIf { it.isNotEmpty() }?.let { drills ->
            SectionCard("Drills for you") {
                drills.forEach { d ->
                    Column {
                        Text(d.name, fontWeight = FontWeight.SemiBold)
                        d.focus?.let { Text(it) }
                        d.reps?.let { Text(it, color = Color.Gray, style = MaterialTheme.typography.labelMedium) }
                    }
                }
            }
        }
        an.warnings?.takeIf { it.isNotEmpty() }?.let { w -> SectionCard("Notes") { w.forEach { Text(it, color = Color.Gray, style = MaterialTheme.typography.bodySmall) } } }
    }
}

@Composable
fun WatchScreen(app: SwimSenseiApp) {
    var sessions by remember { mutableStateOf<List<SwimSession>>(emptyList()) }
    var devices by remember { mutableStateOf<List<LinkedDevice>>(emptyList()) }
    var code by remember { mutableStateOf("") }
    var message by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var reload by remember { mutableStateOf(0) }
    val scope = rememberCoroutineScope()
    LaunchedEffect(reload) {
        try { sessions = app.api.swimSessions(); devices = app.api.devices() } catch (e: Exception) { error = app.errorText(e) }
    }
    LazyColumn(Modifier.fillMaxSize().background(Color(0xFFF5F7FA)).statusBarsPadding(), contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { Text("Watch", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold) }
        item {
            SectionCard("Link a watch") {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(code, { code = it.uppercase().filter { c -> c.isLetterOrDigit() }.take(6) }, label = { Text("6-character code") },
                        singleLine = true, modifier = Modifier.weight(1f),
                        keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Characters))
                    Button(enabled = code.length == 6, onClick = {
                        error = null; message = null
                        scope.launch {
                            try { app.api.linkDevice(code); message = "Watch linked. It finishes signing in within a few seconds."; code = ""; reload++ }
                            catch (e: Exception) { error = app.errorText(e) }
                        }
                    }) { Text("Link") }
                }
                Text("Open SwimSensei on your Wear OS watch or Apple Watch. Enter the code it shows. Swims recorded on the watch appear below.",
                    style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                message?.let { Text("✓ $it", color = Good) }
                error?.let { ErrorText(it) }
            }
        }
        if (devices.isNotEmpty()) item {
            SectionCard("Linked devices") {
                devices.forEach { d ->
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(d.name ?: "Watch")
                            Text("Last seen ${Fmt.date(d.lastSeen ?: d.linkedAt)}", style = MaterialTheme.typography.labelSmall, color = Color.Gray)
                        }
                        TextButton({ scope.launch { runCatching { app.api.unlinkDevice(d.id) }; reload++ } }) { Text("Unlink", color = Bad) }
                    }
                }
            }
        }
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Watch swims", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                TextButton({ reload++ }) { Text("Refresh") }
            }
        }
        if (sessions.isEmpty()) item { Text("No watch swims yet. Start a pool swim in SwimSensei on your watch.", color = Color.Gray) }
        items(sessions, key = { it.serverId ?: it.clientId.hashCode() }) { s ->
            SectionCard {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(Fmt.date(s.startedAt), fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                    (s.strokeStyle ?: s.motionStyle)?.let { StrokeChip(it) }
                    Text(if (s.source == "wear_os") "  Wear OS" else "  Apple Watch", style = MaterialTheme.typography.labelSmall, color = Color.Gray)
                }
                Row {
                    Metric("Distance", Fmt.distance(s.distanceM), Modifier.weight(1f))
                    Metric("Time", Fmt.duration(s.durationS), Modifier.weight(1f))
                    Metric("Pace", Fmt.pace(s.pacePer100mS), Modifier.weight(1f))
                }
                Row {
                    Metric("Laps", s.laps?.toString() ?: "–", Modifier.weight(1f))
                    Metric("Strokes/lap", s.strokesPerLap?.let { "%.0f".format(it) } ?: "–", Modifier.weight(1f))
                    Metric("Avg HR", s.avgHr?.let { "${Math.round(it)} bpm" } ?: "–", Modifier.weight(1f))
                }
                // second-by-second strokes and stroke rate from the watch's accelerometer + gyroscope
                s.motion?.let { m ->
                    m.segments?.takeIf { it.isNotEmpty() }?.let { StrokeTimeline(it, m.timeS) }
                    m.strokeRate?.let { Text("Stroke rate ${Math.round(it)}/min · from wrist motion", style = MaterialTheme.typography.bodySmall, color = Color.Gray) }
                }
                s.serverId?.let { id ->   // removes the swim and its motion recording from the server
                    TextButton({ scope.launch { runCatching { app.api.deleteSwim(id) }; reload++ } }) { Text("Delete swim", color = Bad) }
                }
            }
        }
    }
}

@Composable
fun SettingsScreen(app: SwimSenseiApp) {
    var server by remember { mutableStateOf(app.settings.serverUrl) }
    var status by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()
    Column(Modifier.fillMaxSize().background(Color(0xFFF5F7FA)).statusBarsPadding().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Settings", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
        SectionCard("Account") {
            Text(Session.user?.name ?: "")
            Text(Session.user?.email ?: "", color = Color.Gray)
            OutlinedButton({ app.settings.token = null; Session.user = null }) { Text("Log out", color = Bad) }
        }
        SectionCard("Server") {
            OutlinedTextField(server, { server = it }, singleLine = true, modifier = Modifier.fillMaxWidth())
            Button({
                app.settings.serverUrl = server
                scope.launch { status = runCatching { app.api.me(); "Connected" }.getOrElse { it.message } }
            }) { Text("Save and test") }
            status?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = Color.Gray) }
            Text("Run the SwimSensei backend on your computer (./run_local.sh) and use its Wi-Fi address, e.g. http://192.168.1.20:5001.",
                style = MaterialTheme.typography.bodySmall, color = Color.Gray)
        }
        Text("Feedback supplements, never replaces, a qualified coach.", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
    }
}

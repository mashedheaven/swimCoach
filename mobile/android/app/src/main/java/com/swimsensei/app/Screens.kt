package com.swimsensei.app

import androidx.compose.foundation.background
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.Icons
import androidx.compose.material3.IconButton
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.res.painterResource
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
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
        Modifier.fillMaxSize().background(Surface).statusBarsPadding().verticalScroll(rememberScrollState()).padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Spacer(Modifier.height(24.dp))
        Box(Modifier.size(72.dp).background(Lane, RoundedCornerShape(24.dp)), contentAlignment = Alignment.Center) {
            Icon(painterResource(R.drawable.ic_swim), contentDescription = null, tint = Ink, modifier = Modifier.size(42.dp))
        }
        Text("SwimSensei", style = MaterialTheme.typography.displaySmall, fontWeight = FontWeight.ExtraBold, color = Ink)
        Text("Your AI swim coach", color = Muted, style = MaterialTheme.typography.bodyLarge)
        LaneRope(12, Modifier.width(180.dp))
        SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
            SegmentedButton(!signingUp, { signingUp = false }, SegmentedButtonDefaults.itemShape(0, 2)) { Text("Log in") }
            SegmentedButton(signingUp, { signingUp = true }, SegmentedButtonDefaults.itemShape(1, 2)) { Text("Sign up") }
        }
        SectionCard {
            if (signingUp) OutlinedTextField(name, { name = it }, label = { Text("Name") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
            OutlinedTextField(email, { email = it.trim() }, label = { Text("Email") }, modifier = Modifier.fillMaxWidth(), singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email))
            OutlinedTextField(password, { password = it }, label = { Text("Password") }, modifier = Modifier.fillMaxWidth(), singleLine = true,
                visualTransformation = PasswordVisualTransformation(), keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password))
        }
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
            modifier = Modifier.fillMaxWidth().height(56.dp),
        ) { if (busy) CircularProgressIndicator(Modifier.size(18.dp), color = Color.White, strokeWidth = 2.dp) else Text(if (signingUp) "Create account" else "Log in") }
        Column(Modifier.fillMaxWidth().background(Tonal, RoundedCornerShape(20.dp)).padding(16.dp)) {
            OutlinedTextField(server, { server = it }, label = { Text("Server") }, modifier = Modifier.fillMaxWidth(), singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                supportingText = { Text("Your computer's Wi-Fi address, port 5001. The emulator uses http://10.0.2.2:5001.") })
        }
    }
}

@Composable
fun DashboardScreen(app: SwimSenseiApp, analyze: () -> Unit = {}, open: (Int) -> Unit) {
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
    Box(Modifier.fillMaxSize().background(Surface)) {
    LazyColumn(Modifier.fillMaxSize().statusBarsPadding(),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 96.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item {
            DeckTitle("SwimSensei") {
                Box(Modifier.size(40.dp).background(Lane, CircleShape), contentAlignment = Alignment.Center) {
                    Text(Session.user?.name?.take(1)?.uppercase() ?: "", fontWeight = FontWeight.ExtraBold, color = Ink)
                }
            }
        }
        error?.let { item { ErrorText(it) } }
        // Hero: latest score on the deep end.
        item {
            Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(32.dp))) {
                PoolTiles(Modifier.matchParentSize())
                Row(Modifier.padding(20.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                    ScoreRing(latest?.score, 108.dp, track = Color.White.copy(alpha = 0.16f), ink = Color.White, ring = Lane)
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("Hi ${Session.user?.name?.substringBefore(' ') ?: "swimmer"}", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold, color = Color.White)
                        if (latest != null) {
                            val st = latest.confirmedStroke ?: latest.stroke
                            Row(Modifier.background(Color.White.copy(alpha = 0.14f), RoundedCornerShape(50)).padding(horizontal = 10.dp, vertical = 4.dp),
                                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                Box(Modifier.size(8.dp).background(strokeColor(st), CircleShape))
                                Text(listOfNotNull(st?.replaceFirstChar { it.uppercase() }, latest.skillLevel).joinToString(" · "),
                                    style = MaterialTheme.typography.labelMedium, color = Color.White)
                            }
                            Text("Latest analysis · ${Fmt.date(latest.uploadTime)}", style = MaterialTheme.typography.labelMedium, color = Color(0xFFBFDCE8))
                        } else if (!loading) Text("Analyse your first swim to get a score.", color = Color(0xFFBFDCE8))
                    }
                }
            }
        }
        item {
            StatRow {
                StatTile("Sessions", "${rows.size}")
                StatTile("Average", if (scored.isEmpty()) "–" else pct(scored.average()))
                StatTile("Watch swims", summary?.week?.sessions?.toString() ?: "–", "this week")
            }
        }
        summary?.latestAnalysis?.topCue?.let { cue ->
            item {
                SectionCard("Focus for your next swim") {
                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Icon(painterResource(R.drawable.ic_target), contentDescription = null, tint = Bad, modifier = Modifier.size(22.dp))
                        Text(cue, style = MaterialTheme.typography.bodyMedium)
                    }
                    summary?.latestAnalysis?.drill?.let { d ->
                        Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(painterResource(R.drawable.ic_swim), contentDescription = null, tint = Pool, modifier = Modifier.size(22.dp))
                            Text(buildAnnotatedString {
                                withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append(d.name) }
                                d.reps?.let { append(" · $it") }
                            }, style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                }
            }
        }
        item {
            SectionCard("Analyses") {
                if (loading) CircularProgressIndicator()
                else if (rows.isEmpty() && error == null) Text("Nothing here yet. Tap Analyze to add a swim video.", color = Muted)
                rows.reversed().forEachIndexed { i, r ->
                    val st = r.confirmedStroke ?: r.stroke
                    if (i > 0) HorizontalDivider(color = Color(0xFFE1EDF1))
                    Row(Modifier.fillMaxWidth().clickable { open(r.videoId) }.padding(vertical = 8.dp),
                        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Box(Modifier.size(44.dp).background(strokeColor(st).copy(alpha = 0.13f), RoundedCornerShape(14.dp)), contentAlignment = Alignment.Center) {
                            Icon(painterResource(R.drawable.ic_swim), contentDescription = null, tint = strokeColor(st), modifier = Modifier.size(22.dp))
                        }
                        Column(Modifier.weight(1f)) {
                            Text(r.filename ?: "Video ${r.videoId}", maxLines = 1, fontWeight = FontWeight.Bold, overflow = TextOverflow.Ellipsis)
                            Text(listOfNotNull(st?.replaceFirstChar { it.uppercase() }, Fmt.date(r.uploadTime)).joinToString(" · "),
                                style = MaterialTheme.typography.labelMedium, color = Muted)
                        }
                        Text(pct(r.score), style = MaterialTheme.typography.titleLarge, color = scoreColor(r.score),
                            fontWeight = FontWeight.SemiBold, fontFamily = FontFamily.Monospace)
                    }
                }
            }
        }
    }
    ExtendedFloatingActionButton(
        onClick = analyze,
        icon = { Icon(painterResource(R.drawable.ic_video), contentDescription = null) },
        text = { Text("Analyze", fontWeight = FontWeight.ExtraBold) },
        containerColor = Lane, contentColor = Ink, shape = RoundedCornerShape(20.dp),
        modifier = Modifier.align(Alignment.BottomEnd).padding(16.dp),
    )
    }
}

private fun analysisTitle(a: Analysis?) = a?.filename ?: "Analysis"

@Composable
fun AnalysisScreen(app: SwimSenseiApp, videoId: Int, back: () -> Unit) {
    var a by remember { mutableStateOf<Analysis?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf<String?>(null) }
    var choosing by remember { mutableStateOf(false) }
    var reload by remember { mutableStateOf(0) }
    val scope = rememberCoroutineScope()
    LaunchedEffect(reload) {
        try { a = app.api.analysis(videoId); error = null } catch (e: Exception) { error = app.errorText(e) }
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

    Column(Modifier.fillMaxSize().background(Surface).statusBarsPadding().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = back) { Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = Ink) }
            Text(analysisTitle(a), style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
        error?.let { ErrorText(it) }
        val an = a ?: run { if (error == null) CircularProgressIndicator(); return@Column }
        SectionCard {
            // Score card: ring, the stroke as the headline, level and how sure the classifier is.
            Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                ScoreRing(an.scores.overall, 140.dp)
                Text(an.stroke.replaceFirstChar { it.uppercase() }, style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.ExtraBold)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    an.skillLevel?.let { LevelChip(it) }
                    Text("${pct(an.classification.confidence * 100)}%" + if (an.watch?.fused != null) " · video + watch" else "",
                        style = MaterialTheme.typography.labelMedium, color = Muted)
                }
            }
            Column(Modifier.fillMaxWidth().background(Tonal, RoundedCornerShape(20.dp)).padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                when {
                    busy != null -> Row(verticalAlignment = Alignment.CenterVertically) { CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp); Spacer(Modifier.width(8.dp)); Text(busy!!) }
                    an.confirmedStroke != null -> Text("✓ You confirmed ${an.confirmedStroke!!.replaceFirstChar { it.uppercase() }}", color = Good)
                    choosing -> FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        listOf("freestyle", "breaststroke", "butterfly").filter { it != an.stroke }.forEach { s ->
                            OutlinedButton({ confirm(s) }) { Text(s.replaceFirstChar { it.uppercase() }) }
                        }
                    }
                    else -> {
                        Text("Is ${an.stroke.replaceFirstChar { it.uppercase() }} right? (${pct(an.classification.confidence * 100)}% confidence)")
                        val tight = PaddingValues(horizontal = 16.dp, vertical = 8.dp)   // both fit side by side on a 360 dp phone
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button({ confirm(an.stroke) }, contentPadding = tight) { Text("Yes, correct") }
                            OutlinedButton({ choosing = true }, contentPadding = tight) { Text("Wrong stroke?") }
                        }
                    }
                }
            }
        }
        StatRow {
            StatTile("Technique", pct(an.scores.technique), "vs experts")
            StatTile("Rhythm", pct(an.scores.consistency), if (an.scores.consistency == null) "not measurable" else "consistency")
        }
        StatRow {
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
                        f.note?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = Muted) }
                    }
                    w.strokeRate?.let { Text("Stroke rate ${Math.round(it)}/min, measured at the wrist", style = MaterialTheme.typography.bodySmall, color = Muted) }
                    if (w.aligned == false) Text("This video's time didn't line up with the swim, so this is the whole swim's average.",
                        style = MaterialTheme.typography.bodySmall, color = Muted)
                    val suggestion = w.suggests
                    if (suggestion != null && an.confirmedStroke == null) {
                        Button({ confirm(suggestion) }) { Text("Re-analyse as ${suggestion.replaceFirstChar { it.uppercase() }}") }
                    }
                }
            }
        }
        an.feedback?.cues?.takeIf { it.isNotEmpty() }?.let { cues ->
            SectionCard("Coaching") {
                cues.forEachIndexed { i, c ->
                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Box(Modifier.size(28.dp).background(Pool, CircleShape), contentAlignment = Alignment.Center) {
                            Text("${i + 1}", color = Color.White, style = MaterialTheme.typography.labelMedium, fontFamily = FontFamily.Monospace)
                        }
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                                Text(c.label ?: "Tip", fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f, fill = false))
                                SeverityChip(c.severity)
                            }
                            Text(c.message ?: "", color = Color(0xFF22404C), style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                }
            }
        }
        an.frames?.takeIf { it.isNotEmpty() }?.let { frames ->
            SectionCard("Annotated frames") {
                LazyRow(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    items(frames) { f ->
                        var loading by remember(f.url) { mutableStateOf(true) }
                        Column(Modifier.clip(RoundedCornerShape(18.dp)).background(Surface)) {
                            Box(Modifier.size(200.dp, 112.dp).background(PoolLight)) {
                                if (loading) Skeleton(Modifier.matchParentSize())   // it animates, so take it away afterwards
                                AsyncImage(model = app.api.mediaUrl(f.url), contentDescription = "Frame at ${f.time} s", contentScale = ContentScale.Crop,
                                    modifier = Modifier.matchParentSize(), onSuccess = { loading = false }, onError = { loading = false })
                            }
                            Text("%.1f s%s".format(f.time, if (f.anomaly == true) " · unusual" else ""), style = MaterialTheme.typography.labelSmall,
                                color = if (f.anomaly == true) Warn else Ink, fontFamily = FontFamily.Monospace,
                                modifier = Modifier.padding(horizontal = 10.dp, vertical = 8.dp))
                        }
                    }
                }
            }
        }
        an.drills?.takeIf { it.isNotEmpty() }?.let { drills ->
            SectionCard("Drills") {
                drills.forEach { d ->
                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(painterResource(R.drawable.ic_swim), contentDescription = null, tint = Pool, modifier = Modifier.size(22.dp))
                        Column {
                            Text(d.name, fontWeight = FontWeight.Bold)
                            Text(listOfNotNull(d.focus, d.reps).joinToString(" · "), color = Muted, style = MaterialTheme.typography.labelMedium)
                        }
                    }
                }
            }
        }
        an.warnings?.takeIf { it.isNotEmpty() }?.let { w -> SectionCard("Notes") { w.forEach { Text(it, color = Muted, style = MaterialTheme.typography.bodySmall) } } }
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
        try { sessions = app.api.swimSessions(); devices = app.api.devices(); error = null } catch (e: Exception) { error = app.errorText(e) }
    }
    LazyColumn(Modifier.fillMaxSize().background(Surface).statusBarsPadding(), contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { DeckTitle("Watch") }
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
                    style = MaterialTheme.typography.bodySmall, color = Muted)
                message?.let { Text("✓ $it", color = Good) }
                error?.let { ErrorText(it) }
            }
        }
        if (devices.isNotEmpty()) item {
            SectionCard("Linked devices") {
                devices.forEach { d ->
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        val wear = d.platform == "wear_os"
                        Box(Modifier.size(40.dp).background(if (wear) Good.copy(alpha = 0.12f) else Tonal, RoundedCornerShape(12.dp)), contentAlignment = Alignment.Center) {
                            Icon(painterResource(R.drawable.ic_watch), contentDescription = null, tint = if (wear) Good else Pool, modifier = Modifier.size(20.dp))
                        }
                        Column(Modifier.weight(1f)) {
                            Text(d.name ?: "Watch", fontWeight = FontWeight.Bold)
                            Text("Last seen ${Fmt.date(d.lastSeen ?: d.linkedAt)}", style = MaterialTheme.typography.labelSmall, color = Muted)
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
        if (sessions.isEmpty()) item { Text("No watch swims yet. Start a pool swim in SwimSensei on your watch.", color = Muted) }
        items(sessions, key = { it.serverId ?: it.clientId.hashCode() }) { s ->
            SectionCard {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(Fmt.date(s.startedAt), fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                    (s.strokeStyle ?: s.motionStyle)?.let { StrokeChip(it) }
                    Text(if (s.source == "wear_os") "  Wear OS" else "  Apple Watch", style = MaterialTheme.typography.labelSmall, color = Muted)
                }
                Row {
                    Metric("Distance", Fmt.distance(s.distanceM), Modifier.weight(1f))
                    Metric("Time", Fmt.duration(s.durationS), Modifier.weight(1f))
                    Metric("Pace", Fmt.pace(s.pacePer100mS), Modifier.weight(1.3f))   // "12:07 /100m" on one line
                }
                Row {
                    Metric("Laps", s.laps?.toString() ?: "–", Modifier.weight(1f))
                    Metric("Strokes/lap", s.strokesPerLap?.let { "%.0f".format(it) } ?: "–", Modifier.weight(1f))
                    Metric("Avg HR", s.avgHr?.let { "${Math.round(it)} bpm" } ?: "–", Modifier.weight(1.3f))
                }
                // second-by-second strokes and stroke rate from the watch's accelerometer + gyroscope
                s.motion?.let { m ->
                    m.segments?.takeIf { it.isNotEmpty() }?.let { StrokeTimeline(it, m.timeS) }
                    m.strokeRate?.let { Text("Stroke rate ${Math.round(it)}/min · from wrist motion", style = MaterialTheme.typography.bodySmall, color = Muted) }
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
    Column(Modifier.fillMaxSize().background(Surface).statusBarsPadding().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        DeckTitle("Settings")
        SectionCard("Account") {
            Text(Session.user?.name ?: "")
            Text(Session.user?.email ?: "", color = Muted)
            OutlinedButton({ app.settings.token = null; Session.user = null }) { Text("Log out", color = Bad) }
        }
        SectionCard("Server") {
            OutlinedTextField(server, { server = it }, singleLine = true, modifier = Modifier.fillMaxWidth())
            Button({
                app.settings.serverUrl = server
                scope.launch { status = runCatching { app.api.me(); "Connected" }.getOrElse { it.message } }
            }) { Text("Save and test") }
            status?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = Muted) }
            Text("Run the SwimSensei backend on your computer (./run_local.sh) and use its Wi-Fi address, e.g. http://192.168.1.20:5001.",
                style = MaterialTheme.typography.bodySmall, color = Muted)
        }
        Text("Feedback supplements, never replaces, a qualified coach.", style = MaterialTheme.typography.bodySmall, color = Muted)
    }
}

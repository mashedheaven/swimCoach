package com.swimsensei.wear

import android.Manifest
import android.app.Application
import android.content.Context
import android.os.Build
import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.items
import androidx.wear.compose.material.Button
import androidx.wear.compose.material.ButtonDefaults
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.CircularProgressIndicator
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import androidx.wear.compose.material.TimeText
import com.swimsensei.shared.AppSettings
import com.swimsensei.shared.ApiException
import com.swimsensei.shared.Fmt
import com.swimsensei.shared.MotionPayload
import com.swimsensei.shared.SwimSenseiApi
import com.swimsensei.shared.SwimSession
import com.swimsensei.shared.WatchSummary
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import kotlinx.serialization.builtins.ListSerializer

class WearApp : Application() {
    /** Outlives any screen: starting a swim swaps the home screen for the live screen mid-call. */
    val appScope = kotlinx.coroutines.CoroutineScope(kotlinx.coroutines.SupervisorJob() + kotlinx.coroutines.Dispatchers.Main)
    val settings by lazy { AppSettings(this) }
    val api by lazy { SwimSenseiApi(settings) }

    /** Swims are queued and uploaded when the server is reachable, so a swim recorded offline isn't lost. */
    private val prefs by lazy { getSharedPreferences("pending", Context.MODE_PRIVATE) }
    private val listSer = ListSerializer(SwimSession.serializer())
    private var queue: List<SwimSession>
        get() = prefs.getString("swims", null)?.let { runCatching { api.json.decodeFromString(listSer, it) }.getOrNull() } ?: emptyList()
        set(v) = prefs.edit().putString("swims", api.json.encodeToString(listSer, v)).apply()

    // Wrist motion is a few MB per hour, too big for SharedPreferences: one file per queued swim.
    private val motionDir by lazy { java.io.File(filesDir, "motion").apply { mkdirs() } }
    private fun motionFile(clientId: String?) = clientId?.let { java.io.File(motionDir, "$it.json") }
    fun saveMotion(clientId: String, m: MotionPayload) {
        motionFile(clientId)?.writeText(api.json.encodeToString(MotionPayload.serializer(), m))
    }
    private fun loadMotion(clientId: String?): MotionPayload? = motionFile(clientId)?.takeIf { it.exists() }
        ?.let { f -> runCatching { api.json.decodeFromString(MotionPayload.serializer(), f.readText()) }.getOrNull() }

    /** The server's view of each uploaded swim (stroke + stroke rate read from the wrist motion), by client id. */
    val uploaded = MutableStateFlow<Map<String, SwimSession>>(emptyMap())

    suspend fun addSwim(s: SwimSession): Int { queue = queue + s; return flush() }
    suspend fun flush(): Int {
        // Keep a swim only if the failure is temporary (offline, server down); drop ones the server rejects.
        val left = queue.filter { s ->
            val r = runCatching { api.uploadSwim(s, loadMotion(s.clientId)) }
            val server = r.getOrNull()
            val id = s.clientId
            if (server != null && id != null) uploaded.value = uploaded.value + (id to server)
            val e = r.exceptionOrNull()
            val keep = e != null && (e !is ApiException || e.retryable)
            if (!keep) motionFile(s.clientId)?.delete()
            keep
        }
        queue = left
        return left.size
    }
}

// SwimSensei on the wrist: true black, cyan for the app, lane yellow for the clock.
private val Cyan = Color(0xFF5BD3F5)
private val OnCyan = Color(0xFF002330)
private val Slate = Color(0xFF1E3A47)
private val CardBg = Color(0xFF13232B)
private val Grey = Color(0xFFA3AFB4)

/** Same stroke colours as the phone app, so a stroke looks the same on the wrist and the phone. */
private fun strokeColor(s: String?) = when (s) {
    "freestyle" -> Color(0xFF2A78D6)
    "breaststroke" -> Color(0xFFEB6834)
    "butterfly" -> Color(0xFF1BAF7A)
    "backstroke" -> Color(0xFFB5179E)
    else -> Color(0xFFC3CFD4)   // rest
}

@Composable
private fun cyanChip() = ChipDefaults.chipColors(backgroundColor = Cyan, contentColor = OnCyan, secondaryContentColor = OnCyan)

@Composable
private fun slateChip() = ChipDefaults.chipColors(backgroundColor = Slate, contentColor = Color.White)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val app = application as WearApp
        setContent { MaterialTheme { WearRoot(app) { on -> setKeepOn(on) } } }
    }

    private fun setKeepOn(on: Boolean) {
        if (on) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    }
}

@Composable
fun WearRoot(app: WearApp, keepScreenOn: (Boolean) -> Unit) {
    var paired by remember { mutableStateOf(app.settings.token != null) }
    val live by SwimTracker.state.collectAsState()
    Box(Modifier.fillMaxSize()) {
        when {
            !paired -> PairingScreen(app) { paired = true }
            live.phase != LiveSwim.Phase.IDLE -> LiveScreen(app, live, keepScreenOn)
            else -> HomeScreen(app) { app.settings.token = null; paired = false }
        }
        TimeText()
    }
}

/** TV-style pairing: show a code; the swimmer types it into the phone or web app; the watch collects its token. */
@Composable
fun PairingScreen(app: WearApp, onPaired: () -> Unit) {
    var code by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var attempt by remember { mutableStateOf(0) }
    LaunchedEffect(attempt) {
        error = null; code = null
        try {
            val c = app.api.requestDeviceCode("wear_os", "${Build.MANUFACTURER} ${Build.MODEL}".trim())
            code = c.code
            val deadline = System.currentTimeMillis() + c.expiresIn * 1000L
            while (System.currentTimeMillis() < deadline) {
                delay((c.interval ?: 3) * 1000L)
                val r = app.api.pollDeviceToken(c)
                if (r.status == "linked" && r.token != null) { app.settings.token = r.token; onPaired(); return@LaunchedEffect }
            }
            error = "The code expired."
        } catch (e: Exception) { error = e.message }
    }
    Column(Modifier.fillMaxSize().padding(horizontal = 18.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
        when {
            code != null -> {
                Text("Enter this code in the SwimSensei app", textAlign = TextAlign.Center, fontSize = 12.sp)
                Text(code!!, fontFamily = FontFamily.Monospace, fontWeight = FontWeight.SemiBold, fontSize = 28.sp, color = Cyan,
                    modifier = Modifier.padding(vertical = 6.dp))
                Text("Watch tab → Link a watch", fontSize = 10.sp, color = Grey)
            }
            error != null -> {
                Text(error!!, color = Color(0xFFFF8A80), textAlign = TextAlign.Center, fontSize = 12.sp)
                Text("Server: ${app.settings.serverUrl}", fontSize = 9.sp, color = Grey, textAlign = TextAlign.Center)
                Button({ attempt++ }, Modifier.padding(top = 6.dp), colors = ButtonDefaults.buttonColors(backgroundColor = Slate)) { Text("Retry") }
            }
            else -> CircularProgressIndicator()
        }
    }
}

@Composable
fun HomeScreen(app: WearApp, unpair: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var summary by remember { mutableStateOf<WatchSummary?>(null) }
    var pending by remember { mutableStateOf(0) }
    var error by remember { mutableStateOf<String?>(null) }
    var choosingPool by remember { mutableStateOf(false) }
    val permissions = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { }

    LaunchedEffect(Unit) {
        val perms = buildList {
            add(Manifest.permission.ACTIVITY_RECOGNITION)
            if (Build.VERSION.SDK_INT >= 36) add("android.permission.health.READ_HEART_RATE") else add(Manifest.permission.BODY_SENSORS)
            if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.POST_NOTIFICATIONS)
        }
        permissions.launch(perms.toTypedArray())
        try { summary = app.api.watchSummary() } catch (e: ApiException) { if (e.unauthorized) unpair() else error = e.message }
        pending = app.flush()
    }

    ScalingLazyColumn(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally) {
        item { Text("SwimSensei", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = Cyan) }
        if (choosingPool) {
            item { Text("Pool length", fontSize = 12.sp, color = Grey) }
            items(listOf(25.0 to "25 m", 50.0 to "50 m", 22.86 to "25 yd", 33.33 to "33⅓ m")) { (len, label) ->
                Chip(
                    onClick = { choosingPool = false; app.appScope.launch { SwimTracker.start(context.applicationContext, len) } },
                    label = { Text(label, fontWeight = FontWeight.Bold) }, modifier = Modifier.fillMaxWidth(),
                    colors = if (len == 25.0) cyanChip() else slateChip(),
                )
            }
            item { Chip(onClick = { choosingPool = false }, label = { Text("Cancel") }, colors = ChipDefaults.chipColors(backgroundColor = Color(0xFF2A2F33))) }
        } else {
            item {
                Chip(onClick = { choosingPool = true }, label = { Text("Pool swim", fontWeight = FontWeight.Bold) }, secondaryLabel = { Text("Laps · strokes · HR") },
                    modifier = Modifier.fillMaxWidth(), colors = cyanChip())
            }
            SwimTracker.state.value.error?.let { e -> item { Text(e, color = Color(0xFFFF8A80), fontSize = 11.sp, textAlign = TextAlign.Center) } }
            summary?.latestAnalysis?.let { a ->
                item {
                    Column(Modifier.fillMaxWidth().background(CardBg, RoundedCornerShape(28.dp)).padding(horizontal = 14.dp, vertical = 10.dp),
                        verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text("Last video analysis", fontSize = 11.sp, color = Grey)
                        Text("${a.score?.let { Math.round(it) } ?: "–"}  ${a.stroke?.replaceFirstChar { it.uppercase() } ?: ""}", fontSize = 18.sp, fontWeight = FontWeight.Bold)
                        a.topCue?.let { Text(it, fontSize = 12.sp) }
                        a.drill?.let { Text("Drill: ${it.name}${it.reps?.let { r -> " · $r" } ?: ""}", fontSize = 11.sp, color = Cyan, fontWeight = FontWeight.Bold) }
                    }
                }
            }
            summary?.week?.let { w ->
                item { Text("This week · ${Fmt.count(w.sessions, "swim")} · ${Fmt.distance(w.distanceM)} · ${Fmt.duration(w.durationS)}",
                    fontSize = 11.sp, color = Grey, textAlign = TextAlign.Center) }
            }
            if (pending > 0) item { Text("${Fmt.count(pending, "swim")} waiting to upload", fontSize = 11.sp, color = Color(0xFFFFB74D)) }
            error?.let { item { Text(it, fontSize = 11.sp, color = Color(0xFFFF8A80), textAlign = TextAlign.Center) } }
            // Revoke the link on the server too (so the phone stops listing this watch), then sign out locally.
            item { Chip(onClick = { app.appScope.launch { runCatching { app.api.unlinkThisDevice() }; unpair() } },
                label = { Text("Unlink watch", color = Color(0xFFFF5252)) }, colors = ChipDefaults.chipColors(backgroundColor = Color(0x2EFF5252))) }
        }
    }
}

@Composable
fun LiveScreen(app: WearApp, live: LiveSwim, keepScreenOn: (Boolean) -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var now by remember { mutableStateOf(System.currentTimeMillis()) }
    var pendingAfter by remember { mutableStateOf<Int?>(null) }
    LaunchedEffect(live.phase) {
        keepScreenOn(live.phase == LiveSwim.Phase.ACTIVE || live.phase == LiveSwim.Phase.PAUSED)
        while (live.phase == LiveSwim.Phase.ACTIVE) { delay(1000); now = System.currentTimeMillis() }
    }

    if (live.phase == LiveSwim.Phase.ENDED && live.result != null) {
        val r = live.result
        LaunchedEffect(r.clientId) { pendingAfter = kotlinx.coroutines.withContext(app.appScope.coroutineContext) { app.addSwim(r) } }
        val uploaded by app.uploaded.collectAsState()
        val motion = uploaded[r.clientId]?.motion   // stroke read from the wrist motion on the server
        ScalingLazyColumn(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally) {
            item { Text("Swim saved", fontWeight = FontWeight.Bold, fontSize = 18.sp, color = Cyan) }
            item { Text("${Fmt.distance(r.distanceM)} · ${Fmt.duration(r.durationS)}", fontSize = 18.sp, fontWeight = FontWeight.SemiBold, fontFamily = FontFamily.Monospace) }
            r.distanceM?.takeIf { it > 0 }?.let { d -> item { Text("Pace ${Fmt.pace(r.durationS / d * 100)}", fontSize = 12.sp) } }
            item { Text("${Fmt.count(r.laps ?: 0, "lap")} · ${Fmt.count(r.strokes ?: 0, "stroke")}", fontSize = 12.sp) }
            r.avgHr?.let { item { Text("Avg HR ${Math.round(it)} bpm", fontSize = 12.sp) } }
            // Second-by-second strokes from the wrist motion; grey = resting at the wall.
            motion?.segments?.takeIf { it.isNotEmpty() }?.let { segs ->
                item {
                    androidx.compose.foundation.layout.Row(Modifier.fillMaxWidth(0.8f).height(10.dp).clip(RoundedCornerShape(50)),
                        horizontalArrangement = Arrangement.spacedBy(2.dp)) {
                        segs.forEach { g ->
                            Box(Modifier.weight((g.end - g.start).coerceAtLeast(0.5).toFloat()).fillMaxHeight()
                                .background(strokeColor(if (g.style == "rest") null else g.style)))
                        }
                    }
                }
            }
            motion?.style?.let { style ->
                item {
                    Text("Stroke: ${style.replaceFirstChar { it.uppercase() }}" +
                        (motion.strokeRate?.let { " · ${Math.round(it)}/min" } ?: ""), fontSize = 12.sp, color = Grey)
                }
            }
            item {
                Text(when (pendingAfter) { null -> "Uploading…"; 0 -> "Synced to SwimSensei"; else -> "Will upload when online" },
                    fontSize = 11.sp, color = Grey)
            }
            item { Chip(onClick = { SwimTracker.reset() }, label = { Text("Done", fontWeight = FontWeight.ExtraBold) }, colors = cyanChip()) }
        }
        return
    }

    Column(Modifier.fillMaxSize().padding(horizontal = 20.dp), verticalArrangement = Arrangement.Center, horizontalAlignment = Alignment.CenterHorizontally) {
        if (live.phase == LiveSwim.Phase.STARTING || live.phase == LiveSwim.Phase.ENDING) {
            CircularProgressIndicator()
            return@Column
        }
        Text(Fmt.duration(live.elapsed().toMillis() / 1000.0).also { now }, fontSize = 34.sp, fontWeight = FontWeight.SemiBold,
            fontFamily = FontFamily.Monospace, color = Color(0xFFFFEB3B))
        Text(Fmt.distance(live.distanceM), fontSize = 20.sp, fontWeight = FontWeight.SemiBold, fontFamily = FontFamily.Monospace)
        Text("${Fmt.count(live.laps, "lap")} · ${Fmt.count(live.strokes, "stroke")}", fontSize = 12.sp)
        Text(if (live.heartRate > 0) "♥ ${Math.round(live.heartRate)} bpm" else "♥ – bpm", fontSize = 13.sp, color = Color(0xFFFF5252), fontFamily = FontFamily.Monospace)
        if (live.phase == LiveSwim.Phase.PAUSED) Text("Paused", fontSize = 11.sp, color = Color(0xFFFFB74D))
        androidx.compose.foundation.layout.Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(top = 6.dp)) {
            Button(
                onClick = { app.appScope.launch { if (live.phase == LiveSwim.Phase.PAUSED) SwimTracker.resume(context) else SwimTracker.pause(context) } },
                colors = ButtonDefaults.buttonColors(backgroundColor = Color(0xFF2A2F33)),
                modifier = Modifier.size(ButtonDefaults.DefaultButtonSize).semantics { contentDescription = if (live.phase == LiveSwim.Phase.PAUSED) "Resume" else "Pause" },
            ) { Text(if (live.phase == LiveSwim.Phase.PAUSED) "▶" else "❚❚") }
            Button(onClick = { app.appScope.launch { SwimTracker.end(context.applicationContext) } }, colors = ButtonDefaults.buttonColors(backgroundColor = Color(0xFFD32F2F)),
                modifier = Modifier.size(ButtonDefaults.DefaultButtonSize).semantics { contentDescription = "End swim" }) { Text("■") }
        }
    }
}

package com.swimsensei.app

import android.app.Application
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Settings
import androidx.compose.ui.graphics.vector.rememberVectorPainter
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.swimsensei.shared.AppSettings
import com.swimsensei.shared.SwimSenseiApi
import com.swimsensei.shared.User

class SwimSenseiApp : Application() {
    val settings by lazy { AppSettings(this) }
    val api by lazy { SwimSenseiApi(settings) }
}

/** Signed-in user, shared by every screen. */
object Session {
    var user by mutableStateOf<User?>(null)
    var restoring by mutableStateOf(true)
}

// Pool deck palette. Text tones pass AA on the surface, the tonal tiles and white cards.
val Ink = Color(0xFF08202B)
val Deep = Color(0xFF0A3A52)
val Pool = Color(0xFF0B6BA3)
val PoolLight = Color(0xFFDCEBF0)
val Lane = Color(0xFFFFD23F)
val Muted = Color(0xFF456270)
val Surface = Color(0xFFF3FAFC)
val Tonal = Color(0xFFD7ECF5)
val Hairline = Color(0xFFDDEBF0)
val Good = Color(0xFF10774F)
val Warn = Color(0xFF9A5800)
val Bad = Color(0xFFBB3328)

/** Score bands: ring, list scores and chips share them. */
fun scoreColor(v: Double?) = when {
    v == null -> Muted
    v >= 80 -> Good
    v >= 60 -> Pool
    else -> Color(0xFFE3622B)
}

fun strokeColor(s: String?) = when (s) {
    "freestyle" -> Color(0xFF2A78D6)
    "breaststroke" -> Color(0xFFEB6834)
    "butterfly" -> Color(0xFF1BAF7A)
    "backstroke" -> Color(0xFFB5179E)   // magenta, not purple: purple sits too close to the blue for colour-blind eyes
    "rest" -> Color(0xFFC3CFD4)
    else -> Color.Gray
}

/** Fixed order, so a stroke keeps its place and colour everywhere. */
val STROKE_ORDER = listOf("freestyle", "breaststroke", "backstroke", "butterfly")

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // The palette is light only, so the clock and battery stay dark even when the phone is in dark mode.
        val bars = SystemBarStyle.light(android.graphics.Color.TRANSPARENT, android.graphics.Color.TRANSPARENT)
        enableEdgeToEdge(statusBarStyle = bars, navigationBarStyle = bars)
        val app = application as SwimSenseiApp
        setContent {
            // The navigation bar's active pill is secondaryContainer: lane-rope yellow, as in the design.
            MaterialTheme(colorScheme = lightColorScheme(
                primary = Pool, onPrimary = Color.White, secondary = Deep,
                secondaryContainer = Lane, onSecondaryContainer = Ink,
                background = Surface, onBackground = Ink, surface = Surface, onSurface = Ink, onSurfaceVariant = Muted,
                surfaceContainer = Color(0xFFE3F0F4), surfaceContainerHighest = Tonal, outline = Color(0xFF9CC0CE), outlineVariant = Hairline,
                error = Bad,
            )) {
                AppRoot(app)
            }
        }
    }
}

@Composable
fun AppRoot(app: SwimSenseiApp) {
    androidx.compose.runtime.LaunchedEffect(Unit) {
        if (app.settings.token != null) {
            Session.user = runCatching { app.api.me() }.getOrNull()
            if (Session.user == null) app.settings.token = null
        }
        Session.restoring = false
    }
    when {
        Session.restoring -> Unit
        Session.user == null -> LoginScreen(app)
        else -> MainScaffold(app)
    }
}

private data class Tab(val route: String, val label: String, val icon: @Composable () -> androidx.compose.ui.graphics.painter.Painter)

@Composable
fun MainScaffold(app: SwimSenseiApp) {
    val nav = rememberNavController()
    val tabs = listOf(
        Tab("home", "Home") { rememberVectorPainter(Icons.Filled.Home) },
        Tab("analyze", "Analyze") { rememberVectorPainter(Icons.Filled.Add) },
        Tab("watch", "Watch") { painterResource(R.drawable.ic_watch) },
        Tab("settings", "Settings") { rememberVectorPainter(Icons.Filled.Settings) },
    )
    val entry by nav.currentBackStackEntryAsState()
    Scaffold(bottomBar = {
        NavigationBar {
            tabs.forEach { t ->
                NavigationBarItem(
                    selected = entry?.destination?.route == t.route,
                    onClick = { nav.navigate(t.route) { popUpTo("home"); launchSingleTop = true } },
                    icon = { Icon(t.icon(), contentDescription = null) },
                    label = { Text(t.label, fontWeight = if (entry?.destination?.route == t.route) FontWeight.ExtraBold else FontWeight.SemiBold) },
                )
            }
        }
    }) { pad ->
        // consume: the pages add the status bar's height themselves, so without it they'd leave the gap twice
        NavHost(nav, startDestination = "home", modifier = Modifier.padding(pad).consumeWindowInsets(pad)) {
            composable("home") { DashboardScreen(app, analyze = { nav.navigate("analyze") { popUpTo("home"); launchSingleTop = true } }) { id -> nav.navigate("analysis/$id") } }
            composable("analyze") { AnalyzeScreen(app) { id -> nav.navigate("analysis/$id") { popUpTo("home") } } }
            composable("watch") { WatchScreen(app) }
            composable("settings") { SettingsScreen(app) }
            composable("analysis/{id}", arguments = listOf(navArgument("id") { type = NavType.IntType })) {
                AnalysisScreen(app, it.arguments?.getInt("id") ?: 0) { nav.popBackStack() }
            }
        }
    }
}

/** Shared handling: a 401 signs the user out. */
fun SwimSenseiApp.errorText(e: Throwable): String {
    if (e is com.swimsensei.shared.ApiException && e.unauthorized) { settings.token = null; Session.user = null }
    return e.message ?: "Something went wrong"
}

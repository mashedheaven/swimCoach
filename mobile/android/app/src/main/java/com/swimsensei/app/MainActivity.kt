package com.swimsensei.app

import android.app.Application
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Favorite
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

val Pool = Color(0xFF0D6BA3)
val PoolLight = Color(0xFFE1F2FC)
val Good = Color(0xFF1C9E66)
val Warn = Color(0xFFD98C1A)
val Bad = Color(0xFFCC4038)

fun strokeColor(s: String?) = when (s) {
    "freestyle" -> Color(0xFF2A78D6)
    "breaststroke" -> Color(0xFFEB6834)
    "butterfly" -> Color(0xFF1BAF7A)
    "backstroke" -> Color(0xFFB5179E)   // magenta, not purple: purple sits too close to the blue for colour-blind eyes
    "rest" -> Color(0xFFD0D5DD)
    else -> Color.Gray
}

/** Fixed order, so a stroke keeps its place and colour everywhere. */
val STROKE_ORDER = listOf("freestyle", "breaststroke", "backstroke", "butterfly")

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val app = application as SwimSenseiApp
        setContent {
            MaterialTheme(colorScheme = lightColorScheme(primary = Pool, secondary = Pool, secondaryContainer = PoolLight, onSecondaryContainer = Pool, surfaceContainer = Color.White)) {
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

private data class Tab(val route: String, val label: String, val icon: androidx.compose.ui.graphics.vector.ImageVector)

@Composable
fun MainScaffold(app: SwimSenseiApp) {
    val nav = rememberNavController()
    val tabs = listOf(
        Tab("home", "Home", Icons.Filled.Home),
        Tab("analyze", "Analyze", Icons.Filled.Add),
        Tab("watch", "Watch", Icons.Filled.Favorite),
        Tab("settings", "Settings", Icons.Filled.Settings),
    )
    val entry by nav.currentBackStackEntryAsState()
    Scaffold(bottomBar = {
        NavigationBar {
            tabs.forEach { t ->
                NavigationBarItem(
                    selected = entry?.destination?.route == t.route,
                    onClick = { nav.navigate(t.route) { popUpTo("home"); launchSingleTop = true } },
                    icon = { Icon(t.icon, contentDescription = null) },
                    label = { Text(t.label) },
                )
            }
        }
    }) { pad ->
        NavHost(nav, startDestination = "home", modifier = Modifier.padding(pad)) {
            composable("home") { DashboardScreen(app) { id -> nav.navigate("analysis/$id") } }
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

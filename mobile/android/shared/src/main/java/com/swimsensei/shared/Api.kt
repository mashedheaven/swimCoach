package com.swimsensei.shared

import android.content.Context
import android.content.SharedPreferences
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.File
import java.io.IOException
import java.time.Duration

class ApiException(message: String, val unauthorized: Boolean = false, val code: Int = 0) : Exception(message) {
    /** True for network failures and server-side (5xx) errors: worth retrying later. */
    val retryable: Boolean get() = code == 0 || code >= 500 || unauthorized
}

/** Server address and auth token. The Android emulator reaches the Mac's localhost at 10.0.2.2. */
class AppSettings(context: Context) {
    private val prefs: SharedPreferences = context.getSharedPreferences("swimsensei", Context.MODE_PRIVATE)

    var serverUrl: String
        get() = prefs.getString("serverUrl", DEFAULT_SERVER) ?: DEFAULT_SERVER
        set(v) = prefs.edit().putString("serverUrl", v.trim().trimEnd('/')).apply()

    var token: String?
        get() = prefs.getString("token", null)
        set(v) = prefs.edit().apply { if (v == null) remove("token") else putString("token", v) }.apply()

    companion object { const val DEFAULT_SERVER = "http://10.0.2.2:5001" }
}

class SwimSenseiApi(private val settings: AppSettings) {
    val json = Json { ignoreUnknownKeys = true; explicitNulls = false; coerceInputValues = true }
    private val client = OkHttpClient.Builder()
        .connectTimeout(Duration.ofSeconds(15))
        .readTimeout(Duration.ofSeconds(60))
        .writeTimeout(Duration.ofMinutes(15))
        .build()
    private val jsonType = "application/json".toMediaType()

    fun mediaUrl(path: String): String {
        if (path.startsWith("http")) return path
        val base = settings.serverUrl + path
        val t = settings.token ?: return base
        return base.toHttpUrlOrNull()?.newBuilder()?.addQueryParameter("token", t)?.build()?.toString() ?: base
    }

    private suspend fun call(path: String, method: String = "GET", body: RequestBody? = null, auth: Boolean = true,
                             accept: Set<Int> = emptySet()): String = withContext(Dispatchers.IO) {
        val url = (settings.serverUrl + path).toHttpUrlOrNull() ?: throw ApiException("The server address in Settings isn't a valid URL.")
        val req = Request.Builder().url(url).method(method, body ?: if (method == "POST") ByteArray(0).toRequestBody() else null)
        if (auth) settings.token?.let { req.header("Authorization", "Bearer $it") }
        val resp = try { client.newCall(req.build()).execute() } catch (e: IOException) {
            throw ApiException("Can't reach the SwimSensei server (${e.message}). Check the server address in Settings.")
        }
        resp.use {
            val text = it.body?.string().orEmpty()
            if (!it.isSuccessful && it.code !in accept) {
                val msg = runCatching { json.parseToJsonElement(text).jsonObject["error"]?.jsonPrimitive?.content }.getOrNull()
                    ?: "Server error ${it.code}"
                throw ApiException(msg, unauthorized = it.code == 401, code = it.code)
            }
            text
        }
    }

    private fun obj(vararg pairs: Pair<String, String>) =
        JsonObject(pairs.associate { it.first to JsonPrimitive(it.second) }).toString().toRequestBody(jsonType)

    private suspend inline fun <reified T> get(path: String): T = json.decodeFromString(call(path))

    suspend fun login(email: String, password: String): AuthResponse =
        json.decodeFromString(call("/api/login", "POST", obj("email" to email, "password" to password), auth = false))

    suspend fun signup(name: String, email: String, password: String) {
        call("/api/signup", "POST", obj("name" to name, "email" to email, "password" to password), auth = false)
    }

    suspend fun me(): User = get<MeResponse>("/api/me").user
    suspend fun history(): List<HistoryRow> = get<HistoryResponse>("/api/videos").videos
    suspend fun analysis(id: Int): Analysis = get("/api/analysis/$id")
    suspend fun job(id: String): JobStatus = get("/api/jobs/$id")
    suspend fun deleteVideo(id: Int) { call("/api/videos/$id", "DELETE") }
    suspend fun setStroke(id: Int, stroke: String): StrokeConfirm =
        json.decodeFromString(call("/api/analysis/$id/stroke", "POST", obj("stroke" to stroke), accept = setOf(202)))

    suspend fun swimSessions(): List<SwimSession> = get<SwimSessionsResponse>("/api/swim_sessions").sessions
    suspend fun watchSummary(): WatchSummary = get("/api/watch/summary")
    suspend fun devices(): List<LinkedDevice> = get<DevicesResponse>("/api/devices").devices
    suspend fun unlinkDevice(id: Int) { call("/api/devices/$id", "DELETE") }
    suspend fun deleteSwim(id: Int) { call("/api/swim_sessions/$id", "DELETE") }
    /** Called by a watch with its own device token: revokes that watch's link. */
    suspend fun unlinkThisDevice() { call("/api/device", "DELETE") }
    suspend fun linkDevice(code: String) { call("/api/device/link", "POST", obj("code" to code)) }

    suspend fun requestDeviceCode(platform: String, name: String): DeviceCode =
        json.decodeFromString(call("/api/device/code", "POST", obj("platform" to platform, "device_name" to name), auth = false))

    suspend fun pollDeviceToken(c: DeviceCode): DeviceToken =
        json.decodeFromString(call("/api/device/token", "POST", obj("device_id" to c.deviceId, "poll_secret" to c.pollSecret),
            auth = false, accept = setOf(202)))

    /** Uploads a swim, with the wrist's motion if recorded, and returns the server's view of it
     *  (which includes the stroke and stroke rate read from the motion). */
    suspend fun uploadSwim(s: SwimSession, motion: MotionPayload? = null): SwimSession? {
        var body = json.encodeToJsonElement(SwimSession.serializer(), s).jsonObject
        if (motion != null) body = JsonObject(body + ("motion" to json.encodeToJsonElement(MotionPayload.serializer(), motion)))
        val r = call("/api/swim_sessions", "POST", body.toString().toRequestBody(jsonType))
        return runCatching { json.decodeFromString<SwimUploadResponse>(r).session }.getOrNull()
    }

    /** Multipart upload streamed from disk. */
    /** recordedAt (ISO-8601, when filming started) lets the server find a watch swim recorded at the same time. */
    suspend fun uploadVideo(file: File, strokeHint: String?, recordedAt: String? = null): JobStart {
        val body = MultipartBody.Builder().setType(MultipartBody.FORM).apply {
            if (!strokeHint.isNullOrBlank()) addFormDataPart("stroke", strokeHint)
            if (recordedAt != null) addFormDataPart("recorded_at", recordedAt)
            addFormDataPart("file", file.name, file.asRequestBody("video/mp4".toMediaType()))
        }.build()
        return json.decodeFromString(call("/api/analyze", "POST", body))
    }
}

object Fmt {
    /** "1 lap", "3 laps" */
    fun count(n: Number, noun: String): String = "$n $noun" + if (n.toLong() == 1L) "" else "s"
    fun duration(s: Double): String {
        val t = Math.round(s).toInt()
        return if (t >= 3600) "%d:%02d:%02d".format(t / 3600, t % 3600 / 60, t % 60) else "%d:%02d".format(t / 60, t % 60)
    }
    fun pace(secPer100: Double?): String = if (secPer100 == null || secPer100 <= 0) "–" else duration(secPer100) + " /100m"
    fun distance(m: Double?): String = when {
        m == null -> "–"
        m >= 1000 -> "%.2f km".format(m / 1000)
        else -> "${m.toInt()} m"
    }
    fun date(iso: String?): String {
        if (iso == null) return ""
        return runCatching {
            val i = java.time.Instant.parse(if (iso.endsWith("Z") || iso.contains('+')) iso else iso + "Z")
            java.time.format.DateTimeFormatter.ofPattern("d MMM yyyy, HH:mm").withZone(java.time.ZoneId.systemDefault()).format(i)
        }.getOrDefault(iso.take(10))
    }
}

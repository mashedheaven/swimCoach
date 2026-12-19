package com.swimsensei.shared

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// JSON shapes of the SwimSensei API (backend/api/endpoints.py, backend/api/devices.py).
// Fields the backend may omit are nullable, so a newer server never breaks an older app.

@Serializable data class User(val id: Int, val name: String? = null, val email: String? = null)
@Serializable data class AuthResponse(val token: String, val user: User)
@Serializable data class MeResponse(val user: User)
@Serializable data class HistoryResponse(val videos: List<HistoryRow> = emptyList())

@Serializable
data class HistoryRow(
    @SerialName("video_id") val videoId: Int,
    val filename: String? = null,
    val stroke: String? = null,
    @SerialName("upload_time") val uploadTime: String? = null,
    val score: Double? = null,
    @SerialName("skill_level") val skillLevel: String? = null,
    val confidence: Double? = null,
    @SerialName("confirmed_stroke") val confirmedStroke: String? = null,
)

@Serializable
data class Scores(
    val overall: Double? = null,
    val technique: Double? = null,
    val consistency: Double? = null,
    val efficiency: Double? = null,
    val confidence: Double? = null,
    @SerialName("anomaly_free") val anomalyFree: Double? = null,
)

@Serializable data class Metrics(val strokeRate: Double? = null, val referenceStrokeRate: Double? = null, val anomalyRate: Double? = null,
                                 val strokeRateSource: String? = null /* "watch" | "video" */)

/** What a SwimSensei watch felt while the video was filmed (backend/services/watch_motion.evidence). */
@Serializable
data class WatchEvidence(
    val probabilities: Map<String, Double>? = null,
    val style: String? = null,
    val confidence: Double? = null,
    @SerialName("swimming_fraction") val swimmingFraction: Double? = null,
    @SerialName("stroke_rate") val strokeRate: Double? = null,
    val source: String? = null,          // apple_watch | wear_os
    val aligned: Boolean? = null,
    val fused: FusedStroke? = null,
    val suggests: String? = null,        // the watch synced later and disagrees: offer to re-analyse as this
)

@Serializable data class FusedStroke(val stroke: String, val confidence: Double, val note: String? = null)

@Serializable
data class Cue(
    val feature: String? = null,
    val label: String? = null,
    val severity: String? = null,
    val message: String? = null,
)

@Serializable data class FeedbackBlock(val message: String? = null, val suggestions: List<String>? = null, val cues: List<Cue>? = null)
@Serializable data class Classification(val stroke: String, val confidence: Double, val source: String? = null)
@Serializable data class Frame(val url: String, val time: Double, val anomaly: Boolean? = null, val notes: List<String>? = null)
@Serializable data class Drill(val name: String, val description: String? = null, val reps: String? = null, val focus: String? = null)

@Serializable
data class Analysis(
    @SerialName("video_id") val videoId: Int? = null,
    val filename: String? = null,
    val stroke: String,
    val scores: Scores = Scores(),
    val metrics: Metrics? = null,
    val feedback: FeedbackBlock? = null,
    val skillLevel: String? = null,
    val classification: Classification,
    val frames: List<Frame>? = null,
    val drills: List<Drill>? = null,
    val warnings: List<String>? = null,
    @SerialName("confirmed_stroke") val confirmedStroke: String? = null,
    val watch: WatchEvidence? = null,
)

@Serializable data class JobStart(@SerialName("job_id") val jobId: String)

@Serializable
data class JobStatus(
    val status: String,
    val stage: String? = null,
    @SerialName("stage_progress") val stageProgress: Double? = null,
    val error: String? = null,
    val tips: List<String>? = null,
    val result: Analysis? = null,
)

@Serializable data class StrokeConfirm(val status: String, val stroke: String, @SerialName("job_id") val jobId: String? = null)

@Serializable data class LapDetail(val t: Double, val duration: Double, val strokes: Int? = null, val style: String? = null)

@Serializable
data class SwimSession(
    @SerialName("id") val serverId: Int? = null,
    @SerialName("client_id") val clientId: String? = null,
    val source: String,
    @SerialName("started_at") val startedAt: String,
    @SerialName("duration_s") val durationS: Double,
    @SerialName("distance_m") val distanceM: Double? = null,
    @SerialName("pool_length_m") val poolLengthM: Double? = null,
    val laps: Int? = null,
    val strokes: Int? = null,
    @SerialName("avg_hr") val avgHr: Double? = null,
    @SerialName("max_hr") val maxHr: Double? = null,
    val calories: Double? = null,
    @SerialName("stroke_style") val strokeStyle: String? = null,
    @SerialName("laps_detail") val lapsDetail: List<LapDetail>? = null,
    @SerialName("pace_per_100m_s") val pacePer100mS: Double? = null,
    @SerialName("strokes_per_lap") val strokesPerLap: Double? = null,
    /** What the server read from the wrist's accelerometer and gyroscope (null until uploaded with motion). */
    val motion: MotionSummary? = null,
    @SerialName("motion_style") val motionStyle: String? = null,
)

/** One stretch of the swim in a single style, from the wrist motion (sensing/wrist_motion.py). */
@Serializable
data class MotionSegment(
    val start: Double,
    val end: Double,
    val style: String,
    val confidence: Double? = null,
    @SerialName("stroke_rate") val strokeRate: Double? = null,
)

@Serializable
data class MotionSummary(
    val style: String? = null,
    val probabilities: Map<String, Double>? = null,
    @SerialName("time_s") val timeS: Map<String, Double>? = null,
    @SerialName("swim_time_s") val swimTimeS: Double? = null,
    @SerialName("stroke_rate") val strokeRate: Double? = null,
    val segments: List<MotionSegment>? = null,
)

/** The wrist's accelerometer + gyroscope as uploaded with a swim. Format: sensing/wrist_motion.decode_payload.
 *  No default values: the JSON encoder skips defaults, and the server must see every field. */
@Serializable
data class MotionPayload(
    val t0: String,                                   // wall-clock time of the first sample, ISO-8601
    val encoding: String,                             // "deflate-raw"
    val t: String,                                    // base64 int32 LE: ms since t0
    val v: String,                                    // base64 int16 LE: n × [ax, ay, az, gx, gy, gz]
    @SerialName("acc_scale") val accScale: Double,    // m/s² per count
    @SerialName("gyro_scale") val gyroScale: Double,  // rad/s per count
)

@Serializable
data class SwimUploadResponse(
    val status: String? = null,
    val session: SwimSession? = null,
    @SerialName("motion_error") val motionError: String? = null,
)

@Serializable data class SwimSessionsResponse(val sessions: List<SwimSession> = emptyList())

@Serializable
data class LatestAnalysis(
    @SerialName("video_id") val videoId: Int? = null,
    val stroke: String? = null,
    val score: Double? = null,
    @SerialName("skill_level") val skillLevel: String? = null,
    @SerialName("top_cue") val topCue: String? = null,
    val drill: Drill? = null,
)

@Serializable data class WeekTotals(val sessions: Int = 0, @SerialName("distance_m") val distanceM: Double = 0.0, @SerialName("duration_s") val durationS: Double = 0.0)
@Serializable data class Who(val name: String? = null)

@Serializable
data class WatchSummary(
    val user: Who = Who(),
    @SerialName("latest_analysis") val latestAnalysis: LatestAnalysis? = null,
    val week: WeekTotals = WeekTotals(),
    @SerialName("last_swim") val lastSwim: SwimSession? = null,
)

@Serializable
data class DeviceCode(
    @SerialName("device_id") val deviceId: String,
    @SerialName("poll_secret") val pollSecret: String,
    val code: String,
    @SerialName("expires_in") val expiresIn: Int,
    val interval: Int? = null,
)

@Serializable data class DeviceToken(val status: String, val token: String? = null, val user: User? = null, val error: String? = null)

@Serializable
data class LinkedDevice(
    val id: Int,
    val name: String? = null,
    val platform: String? = null,
    @SerialName("linked_at") val linkedAt: String? = null,
    @SerialName("last_seen") val lastSeen: String? = null,
)

@Serializable data class DevicesResponse(val devices: List<LinkedDevice> = emptyList())
@Serializable data class StatusResponse(val status: String? = null)

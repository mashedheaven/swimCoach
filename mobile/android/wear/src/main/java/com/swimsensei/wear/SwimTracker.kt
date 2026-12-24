package com.swimsensei.wear

import android.content.Context
import android.content.Intent
import androidx.concurrent.futures.await
import androidx.health.services.client.ExerciseUpdateCallback
import androidx.health.services.client.HealthServices
import androidx.health.services.client.data.Availability
import androidx.health.services.client.data.DataType
import androidx.health.services.client.data.ExerciseConfig
import androidx.health.services.client.data.ExerciseLapSummary
import androidx.health.services.client.data.ExerciseType
import androidx.health.services.client.data.ExerciseUpdate
import com.swimsensei.shared.SwimSession
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import java.time.Duration
import java.time.Instant
import java.util.UUID

data class LiveSwim(
    val phase: Phase = Phase.IDLE,
    val activeDuration: Duration = Duration.ZERO,
    val durationCheckpointAt: Instant? = null,
    val distanceM: Double = 0.0,
    val laps: Long = 0,
    val strokes: Long = 0,
    val heartRate: Double = 0.0,
    val avgHr: Double = 0.0,
    val maxHr: Double = 0.0,
    val calories: Double = 0.0,
    val error: String? = null,
    val result: SwimSession? = null,
) {
    enum class Phase { IDLE, STARTING, ACTIVE, PAUSED, ENDING, ENDED }

    /** Elapsed active time right now, extrapolated from the last checkpoint Health Services sent. */
    fun elapsed(now: Instant = Instant.now()): Duration =
        if (phase == Phase.ACTIVE && durationCheckpointAt != null) activeDuration + Duration.between(durationCheckpointAt, now) else activeDuration
}

/**
 * Records a pool swim with Wear OS Health Services (ExerciseType.SWIMMING_POOL). The watch's own swim
 * algorithms count laps, strokes and distance from the configured pool length; we add heart rate and calories,
 * and MotionRecorder keeps the raw wrist motion, which the server turns into the stroke and stroke rate.
 */
object SwimTracker {
    private val _state = MutableStateFlow(LiveSwim())
    val state: StateFlow<LiveSwim> = _state
    private var motion: MotionRecorder? = null
    private var startedAt: Instant = Instant.now()
    private var poolLength = 25.0
    private var hrSum = 0.0
    private var hrCount = 0

    private val callback = object : ExerciseUpdateCallback {
        override fun onExerciseUpdateReceived(update: ExerciseUpdate) {
            var s = _state.value
            // Health Services can deliver a last update or two after end() is done. The swim is saved by then; letting them
            // through turned the summary back into the "ending" spinner, for good. (Idle with an error is different: start()
            // failed halfway, but the swim is running, and its next update brings it back on screen.)
            if (s.phase == LiveSwim.Phase.ENDED || (s.phase == LiveSwim.Phase.IDLE && s.error == null)) return
            val m = update.latestMetrics
            m.getData(DataType.DISTANCE_TOTAL)?.let { s = s.copy(distanceM = it.total) }
            m.getData(DataType.CALORIES_TOTAL)?.let { s = s.copy(calories = it.total) }
            val strokes = m.getData(DataType.SWIMMING_STROKES).sumOf { it.value }
            val laps = m.getData(DataType.SWIMMING_LAP_COUNT).sumOf { it.value.toLong() }
            s = s.copy(strokes = s.strokes + strokes, laps = s.laps + laps)
            m.getData(DataType.HEART_RATE_BPM).forEach { p ->
                hrSum += p.value; hrCount++
                s = s.copy(heartRate = p.value, maxHr = maxOf(s.maxHr, p.value))
            }
            if (hrCount > 0) s = s.copy(avgHr = hrSum / hrCount)
            update.activeDurationCheckpoint?.let { s = s.copy(activeDuration = it.activeDuration, durationCheckpointAt = it.time) }
            val st = update.exerciseStateInfo.state
            s = s.copy(phase = when {
                st.isEnded || s.phase == LiveSwim.Phase.ENDING -> LiveSwim.Phase.ENDING   // end() moves it on to ENDED
                st.isPaused -> LiveSwim.Phase.PAUSED
                else -> LiveSwim.Phase.ACTIVE
            })
            _state.value = s
        }
        override fun onLapSummaryReceived(lapSummary: ExerciseLapSummary) {}
        override fun onRegistered() {}
        override fun onRegistrationFailed(throwable: Throwable) { _state.value = _state.value.copy(error = throwable.message) }
        override fun onAvailabilityChanged(dataType: DataType<*, *>, availability: Availability) {}
    }

    suspend fun start(context: Context, poolLengthM: Double) {
        _state.value = LiveSwim(phase = LiveSwim.Phase.STARTING)
        hrSum = 0.0; hrCount = 0
        try {
            val client = HealthServices.getClient(context).exerciseClient
            val caps = client.getCapabilitiesAsync().await()
            if (ExerciseType.SWIMMING_POOL !in caps.supportedExerciseTypes) {
                _state.value = LiveSwim(error = "This watch doesn't support pool swim tracking"); return
            }
            val wanted = setOf<DataType<*, *>>(DataType.DISTANCE_TOTAL, DataType.SWIMMING_STROKES, DataType.SWIMMING_LAP_COUNT,
                DataType.HEART_RATE_BPM, DataType.CALORIES_TOTAL)
            val supported = caps.getExerciseTypeCapabilities(ExerciseType.SWIMMING_POOL).supportedDataTypes
            val config = ExerciseConfig.builder(ExerciseType.SWIMMING_POOL)
                .setDataTypes(wanted.intersect(supported))
                .setSwimmingPoolLengthMeters(poolLengthM.toFloat())
                .setIsAutoPauseAndResumeEnabled(false)
                .setIsGpsEnabled(false)
                .build()
            poolLength = poolLengthM
            startedAt = Instant.now()
            client.setUpdateCallback(callback)
            client.startExerciseAsync(config).await()
            context.startForegroundService(Intent(context, ExerciseService::class.java))
            motion = MotionRecorder(context.applicationContext).also { it.start() }
            _state.value = _state.value.copy(phase = LiveSwim.Phase.ACTIVE, durationCheckpointAt = Instant.now())
        } catch (e: Exception) {
            _state.value = LiveSwim(error = e.message ?: "Couldn't start the swim")
        }
    }

    suspend fun pause(context: Context) = runCatching { HealthServices.getClient(context).exerciseClient.pauseExerciseAsync().await() }
    suspend fun resume(context: Context) = runCatching { HealthServices.getClient(context).exerciseClient.resumeExerciseAsync().await() }

    suspend fun end(context: Context): SwimSession {
        // Read the active time before leaving ACTIVE (elapsed() only extrapolates while active);
        // fall back to wall-clock time if Health Services never sent a duration checkpoint.
        val active = _state.value.elapsed().takeIf { !it.isZero } ?: Duration.between(startedAt, Instant.now())
        _state.value = _state.value.copy(phase = LiveSwim.Phase.ENDING)
        val recording = motion?.stop()
        motion = null
        val client = HealthServices.getClient(context).exerciseClient
        runCatching { client.endExerciseAsync().await() }
        runCatching { client.clearUpdateCallbackAsync(callback).await() }
        context.stopService(Intent(context, ExerciseService::class.java))
        val s = _state.value
        val result = SwimSession(
            clientId = UUID.randomUUID().toString(), source = "wear_os", startedAt = startedAt.toString(),
            durationS = active.toMillis() / 1000.0, distanceM = s.distanceM, poolLengthM = poolLength,
            laps = if (s.laps > 0) s.laps.toInt() else (s.distanceM / poolLength).toInt(),
            strokes = s.strokes.toInt(), avgHr = s.avgHr.takeIf { it > 0 }, maxHr = s.maxHr.takeIf { it > 0 },
            calories = s.calories.takeIf { it > 0 },
        )
        // on disk next to the upload queue, so a swim recorded offline keeps its motion until it's sent
        if (recording != null) (context.applicationContext as? WearApp)?.saveMotion(result.clientId!!, recording)
        _state.value = s.copy(phase = LiveSwim.Phase.ENDED, result = result)
        return result
    }

    fun reset() { _state.value = LiveSwim() }
}

package com.swimsensei.wear

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.Handler
import android.os.HandlerThread
import android.os.PowerManager
import android.os.SystemClock
import com.swimsensei.shared.MotionPayload
import java.io.ByteArrayOutputStream
import java.time.Instant
import java.util.Base64
import java.util.zip.Deflater

/**
 * Records the wrist's accelerometer and gyroscope during a swim, about 30 times a second, so the server can
 * tell the stroke every second and measure the stroke rate (sensing/wrist_motion.py). Health Services counts
 * laps and strokes but never says *which* stroke; this is how a Wear OS watch gets one. No permission needed.
 */
class MotionRecorder(context: Context) : SensorEventListener {
    private val sensors = context.getSystemService(SensorManager::class.java)
    private val power = context.getSystemService(PowerManager::class.java)
    private val accel: Sensor? = sensors?.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)
    private val gyro: Sensor? = sensors?.getDefaultSensor(Sensor.TYPE_GYROSCOPE)
    private var thread: HandlerThread? = null
    private var wakeLock: PowerManager.WakeLock? = null

    private val lock = Any()
    private val times = ByteArrayOutputStream()    // int32 LE: ms since the first sample
    private val values = ByteArrayOutputStream()   // int16 LE: ax, ay, az (0.01 m/s²), gx, gy, gz (0.001 rad/s)
    private var firstNanos = -1L
    private var t0Millis = 0L
    private var samples = 0
    private val lastGyro = FloatArray(3)

    val isAvailable: Boolean get() = accel != null && gyro != null

    fun start() {
        if (!isAvailable || thread != null) return
        synchronized(lock) { times.reset(); values.reset(); firstNanos = -1L; samples = 0; lastGyro.fill(0f) }
        // keep the CPU awake for sensor events while the screen is off (released in stop(), 4 h at most)
        wakeLock = power?.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "swimsensei:motion")?.apply { acquire(4 * 3600_000L) }
        val t = HandlerThread("swim-motion").apply { start() }
        thread = t
        val handler = Handler(t.looper)
        val periodUs = 33_333          // 30 Hz, the rate the stroke model was trained on
        val batchUs = 1_000_000        // let the sensor hub batch a second at a time to save power
        sensors?.registerListener(this, gyro, periodUs, batchUs, handler)
        sensors?.registerListener(this, accel, periodUs, batchUs, handler)
    }

    override fun onSensorChanged(e: SensorEvent) {
        if (e.sensor.type == Sensor.TYPE_GYROSCOPE) { System.arraycopy(e.values, 0, lastGyro, 0, 3); return }
        synchronized(lock) {
            if (firstNanos < 0) {
                firstNanos = e.timestamp
                // event times count from boot; pin the first one to the wall clock (videos are matched by time)
                t0Millis = System.currentTimeMillis() - (SystemClock.elapsedRealtimeNanos() - e.timestamp) / 1_000_000
            }
            writeInt(times, ((e.timestamp - firstNanos) / 1_000_000).toInt())
            for (i in 0..2) writeShort(values, e.values[i] / 0.01f)       // m/s² with gravity: the training data's convention
            for (i in 0..2) writeShort(values, lastGyro[i] / 0.001f)     // rad/s
            samples++
        }
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {}

    /** Stops recording and packs the samples for upload (null if there are under 5 seconds of them). */
    fun stop(): MotionPayload? {
        sensors?.unregisterListener(this)
        thread?.quitSafely(); thread = null
        wakeLock?.let { if (it.isHeld) it.release() }; wakeLock = null
        synchronized(lock) {
            if (samples < 5 * 30) return null
            return MotionPayload(t0 = Instant.ofEpochMilli(t0Millis).toString(), encoding = "deflate-raw",
                t = b64(deflate(times.toByteArray())), v = b64(deflate(values.toByteArray())),
                accScale = 0.01, gyroScale = 0.001)
        }
    }

    private fun writeInt(out: ByteArrayOutputStream, v: Int) {
        out.write(v and 0xff); out.write((v shr 8) and 0xff); out.write((v shr 16) and 0xff); out.write((v shr 24) and 0xff)
    }

    private fun writeShort(out: ByteArrayOutputStream, f: Float) {
        val v = if (f.isFinite()) Math.round(f).coerceIn(-32768, 32767) else 0
        out.write(v and 0xff); out.write((v shr 8) and 0xff)
    }

    private fun deflate(b: ByteArray): ByteArray {   // raw DEFLATE, no zlib header (what the server expects)
        val d = Deflater(6, true)
        d.setInput(b); d.finish()
        val out = ByteArrayOutputStream(b.size / 2 + 64)
        val buf = ByteArray(64 * 1024)
        while (!d.finished()) out.write(buf, 0, d.deflate(buf))
        d.end()
        return out.toByteArray()
    }

    private fun b64(b: ByteArray): String = Base64.getEncoder().encodeToString(b)
}

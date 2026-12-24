package com.swimsensei.app

import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.getValue
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.withStyle
import com.swimsensei.shared.Fmt
import com.swimsensei.shared.MotionSegment

/** Which stroke was swum when, read from the watch's motion: one bar split into stretches, plus a legend
 *  that names each stroke and its time (so the chart never depends on colour alone). */
@Composable
fun StrokeTimeline(segments: List<MotionSegment>, timeByStyle: Map<String, Double>?) {
    if (segments.isEmpty()) return
    val legend = (STROKE_ORDER + "rest").mapNotNull { s -> timeByStyle?.get(s)?.takeIf { it >= 1 }?.let { s to it } }
    val description = legend.joinToString(", ") { (s, t) -> "${s.replaceFirstChar { it.uppercase() }} ${Fmt.duration(t)}" }
    Column(Modifier.semantics { contentDescription = "Strokes from wrist motion: $description" },
        verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row(Modifier.fillMaxWidth().height(14.dp).clip(RoundedCornerShape(50)), horizontalArrangement = Arrangement.spacedBy(2.dp)) {
            segments.forEach { s ->
                Box(Modifier.weight((s.end - s.start).coerceAtLeast(0.5).toFloat()).height(14.dp)
                    .background(strokeColor(s.style)))
            }
        }
        Text(buildAnnotatedString {
            legend.forEachIndexed { i, (s, t) ->
                if (i > 0) append("   ")
                withStyle(SpanStyle(color = strokeColor(s))) { append("●\u00A0") }   // no-break: the dot stays with its label
                append("${s.replaceFirstChar { it.uppercase() }}\u00A0${Fmt.duration(t)}")
            }
        }, style = MaterialTheme.typography.bodySmall, color = Muted)
    }
}

/** Horizontal bars for per-stroke probabilities, in the fixed stroke order. */
@Composable
fun ProbabilityBars(probabilities: Map<String, Double>) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        STROKE_ORDER.filter { it in probabilities }.forEach { s ->
            val p = (probabilities[s] ?: 0.0).toFloat().coerceIn(0f, 1f)
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(s.replaceFirstChar { it.uppercase() }, style = MaterialTheme.typography.bodySmall, modifier = Modifier.width(92.dp))
                Box(Modifier.weight(1f).height(8.dp).clip(RoundedCornerShape(50)).background(Color(0xFFE3EEF2))) {
                    Box(Modifier.fillMaxWidth(p.coerceAtLeast(0.01f)).height(8.dp).clip(RoundedCornerShape(50)).background(strokeColor(s)))
                }
                Text("${Math.round(p * 100)}%", style = MaterialTheme.typography.bodySmall, modifier = Modifier.width(38.dp))
            }
        }
    }
}

/** Red / white / blue / white floats: a divider between sections. */
@Composable
fun LaneRope(floats: Int = 12, modifier: Modifier = Modifier) {
    Row(modifier.height(5.dp).clearAndSetSemantics {}, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        repeat(floats) { i ->
            val c = listOf(Bad, Color.White, Pool, Color.White)[i % 4]
            Box(Modifier.weight(1f).fillMaxHeight().clip(RoundedCornerShape(50)).background(c)
                .then(if (c == Color.White) Modifier.border(1.dp, Color(0xFFC9DFE6), RoundedCornerShape(50)) else Modifier))
        }
    }
}

/** Shown where a frame or thumbnail would load (no stock photos). */
@Composable
fun Skeleton(modifier: Modifier = Modifier) {
    val t = rememberInfiniteTransition(label = "skeleton")
    val a by t.animateFloat(0.55f, 1f, infiniteRepeatable(tween(900), RepeatMode.Reverse), label = "alpha")
    Box(modifier.clearAndSetSemantics {}.alpha(a).background(Color(0xFFE3EEF2)))
}

@Composable
fun ScoreRing(value: Double?, size: Dp = 110.dp, track: Color = PoolLight, ink: Color = Ink, ring: Color? = null) {
    Box(
        Modifier.size(size).semantics { contentDescription = value?.let { "Score ${pct(it)} out of 100" } ?: "No technique score" },
        contentAlignment = Alignment.Center,
    ) {
        Canvas(Modifier.size(size)) {
            val w = this.size.minDimension * 0.09f
            drawArc(track, 0f, 360f, false, style = Stroke(w))
            if (value != null) drawArc(ring ?: scoreColor(value), -90f, (value / 100 * 360).toFloat().coerceIn(0f, 360f), false, style = Stroke(w, cap = StrokeCap.Round))
        }
        if (value != null) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Text(pct(value), fontSize = (size.value * 0.3).sp, fontWeight = FontWeight.SemiBold, fontFamily = FontFamily.Monospace, color = ink)
                Text("out of 100", style = MaterialTheme.typography.labelSmall, color = ink.copy(alpha = 0.7f))
            }
        } else Text("No score", style = MaterialTheme.typography.labelSmall, color = ink.copy(alpha = 0.7f))
    }
}

/** Side-by-side tiles, all as tall as the tallest: on a narrow phone some labels take two lines. */
@Composable
fun StatRow(tiles: @Composable RowScope.() -> Unit) {
    Row(Modifier.height(IntrinsicSize.Min), horizontalArrangement = Arrangement.spacedBy(10.dp), content = tiles)
}

@Composable
fun RowScope.StatTile(title: String, value: String, hint: String? = null) {
    Column(
        Modifier.weight(1f).fillMaxHeight().background(Tonal, RoundedCornerShape(20.dp)).padding(horizontal = 12.dp, vertical = 14.dp),
    ) {
        Text(value, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.SemiBold, fontFamily = FontFamily.Monospace, color = Ink, maxLines = 1)
        Text(title, style = MaterialTheme.typography.labelMedium, color = Color(0xFF22404C))
        if (hint != null) Text(hint, style = MaterialTheme.typography.labelSmall, color = Muted)
    }
}

@Composable
fun StrokeChip(stroke: String?) {
    val c = strokeColor(stroke)
    Row(
        Modifier.background(c.copy(alpha = 0.12f), RoundedCornerShape(50)).padding(horizontal = 10.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Box(Modifier.size(8.dp).background(c, CircleShape))
        Text((stroke ?: "unknown").replaceFirstChar { it.uppercase() }, color = Ink, style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Bold)
    }
}

@Composable
fun LevelChip(level: String) {
    val c = when (level) { "Expert" -> Good; "Beginner" -> Color(0xFFC24E1C); else -> Pool }
    Text(level, color = c, style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Bold,
        modifier = Modifier.background(c.copy(alpha = 0.12f), RoundedCornerShape(50)).padding(horizontal = 10.dp, vertical = 4.dp))
}

@Composable
fun SeverityChip(severity: String?) {
    val (c, t) = when (severity) { "fix" -> Bad to "Fix first"; "watch" -> Warn to "Watch"; else -> Good to "On target" }
    Text(t, color = c, style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Bold, maxLines = 1, softWrap = false,
        modifier = Modifier.background(c.copy(alpha = 0.12f), RoundedCornerShape(50)).padding(horizontal = 10.dp, vertical = 4.dp))
}

@Composable
fun SectionCard(title: String? = null, content: @Composable () -> Unit) {
    Card(
        Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(28.dp),
        colors = CardDefaults.cardColors(containerColor = Color.White, contentColor = Ink),
        border = BorderStroke(1.dp, Hairline),
        elevation = CardDefaults.cardElevation(0.dp),
    ) {
        Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (title != null) Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.ExtraBold, color = Deep)
            content()
        }
    }
}

@Composable
fun ErrorText(msg: String) {
    Text(msg, color = Bad, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold,
        modifier = Modifier.fillMaxWidth().background(Color(0xFFFBE9E7), RoundedCornerShape(14.dp)).padding(12.dp))
}

@Composable
fun Metric(label: String, value: String, modifier: Modifier = Modifier) {
    Column(modifier) {
        Text(label, style = MaterialTheme.typography.labelSmall, color = Muted)
        Text(value, style = MaterialTheme.typography.bodyLarge, fontFamily = FontFamily.Monospace, fontWeight = FontWeight.SemiBold)
    }
}

fun pct(v: Double?) = v?.let { "${Math.round(it)}" } ?: "–"

/** Pool tiles drawn as a grout grid (deep end by default), behind hero cards. */
@Composable
fun PoolTiles(modifier: Modifier = Modifier, deep: Boolean = true) {
    Canvas(modifier.clearAndSetSemantics {}) {
        drawRect(if (deep) Color(0xFF06283A) else Color(0xFFE4F2F6))
        val line = if (deep) Color(0x128CD2F0) else Color(0x130B6BA3)
        val step = 28.dp.toPx()
        var x = 0f
        while (x < size.width) { drawRect(line, androidx.compose.ui.geometry.Offset(x, 0f), androidx.compose.ui.geometry.Size(1.dp.toPx(), size.height)); x += step }
        var y = 0f
        while (y < size.height) { drawRect(line, androidx.compose.ui.geometry.Offset(0f, y), androidx.compose.ui.geometry.Size(size.width, 1.dp.toPx())); y += step }
    }
}

/** Large display title at the top of a tab, with an optional trailing control. */
@Composable
fun DeckTitle(title: String, trailing: @Composable () -> Unit = {}) {
    Row(Modifier.fillMaxWidth().padding(start = 4.dp, top = 12.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(title, style = MaterialTheme.typography.headlineLarge, fontWeight = FontWeight.ExtraBold, color = Ink, modifier = Modifier.weight(1f))
        trailing()
    }
}

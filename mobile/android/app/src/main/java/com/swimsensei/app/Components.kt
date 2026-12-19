package com.swimsensei.app

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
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
        Row(Modifier.fillMaxWidth().height(10.dp).clip(RoundedCornerShape(4.dp)), horizontalArrangement = Arrangement.spacedBy(2.dp)) {
            segments.forEach { s ->
                Box(Modifier.weight((s.end - s.start).coerceAtLeast(0.5).toFloat()).height(10.dp)
                    .background(strokeColor(s.style), RoundedCornerShape(2.dp)))
            }
        }
        Text(buildAnnotatedString {
            legend.forEachIndexed { i, (s, t) ->
                if (i > 0) append("   ")
                withStyle(SpanStyle(color = strokeColor(s))) { append("● ") }
                append("${s.replaceFirstChar { it.uppercase() }} ${Fmt.duration(t)}")
            }
        }, style = MaterialTheme.typography.bodySmall, color = Color.Gray)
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
                Box(Modifier.weight(1f).height(8.dp).clip(RoundedCornerShape(50)).background(Color(0xFFE5E8EE))) {
                    Box(Modifier.fillMaxWidth(p.coerceAtLeast(0.01f)).height(8.dp).clip(RoundedCornerShape(50)).background(strokeColor(s)))
                }
                Text("${Math.round(p * 100)}%", style = MaterialTheme.typography.bodySmall, modifier = Modifier.width(38.dp))
            }
        }
    }
}

@Composable
fun ScoreRing(value: Double?, size: Dp = 110.dp) {
    Box(
        Modifier.size(size).semantics { contentDescription = value?.let { "Score ${it.toInt()} out of 100" } ?: "No technique score" },
        contentAlignment = Alignment.Center,
    ) {
        Canvas(Modifier.size(size)) {
            val w = this.size.minDimension * 0.09f
            drawArc(PoolLight, 0f, 360f, false, style = Stroke(w))
            if (value != null) drawArc(Pool, -90f, (value / 100 * 360).toFloat().coerceIn(0f, 360f), false, style = Stroke(w, cap = StrokeCap.Round))
        }
        if (value != null) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Text("${value.toInt()}", fontSize = (size.value * 0.28).sp, fontWeight = FontWeight.Bold)
                Text("/ 100", style = MaterialTheme.typography.labelSmall, color = Color.Gray)
            }
        } else Text("No score", style = MaterialTheme.typography.labelSmall, color = Color.Gray)
    }
}

@Composable
fun RowScope.StatTile(title: String, value: String, hint: String? = null) {
    Column(
        Modifier.weight(1f).background(Color(0xFFF2F4F7), RoundedCornerShape(12.dp)).padding(12.dp),
    ) {
        Text(title, style = MaterialTheme.typography.labelMedium, color = Color.Gray)
        Text(value, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.SemiBold)
        if (hint != null) Text(hint, style = MaterialTheme.typography.labelSmall, color = Color.Gray)
    }
}

@Composable
fun StrokeChip(stroke: String?) {
    val c = strokeColor(stroke)
    Text(
        (stroke ?: "unknown").replaceFirstChar { it.uppercase() },
        color = c, style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold,
        modifier = Modifier.background(c.copy(alpha = 0.14f), RoundedCornerShape(50)).padding(horizontal = 10.dp, vertical = 3.dp),
    )
}

@Composable
fun SectionCard(title: String? = null, content: @Composable () -> Unit) {
    Card(
        Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = Color.White),
        elevation = CardDefaults.cardElevation(1.dp),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (title != null) Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            content()
        }
    }
}

@Composable
fun ErrorText(msg: String) {
    Text(msg, color = Bad, style = MaterialTheme.typography.bodyMedium,
        modifier = Modifier.fillMaxWidth().background(Bad.copy(alpha = 0.08f), RoundedCornerShape(10.dp)).padding(12.dp))
}

@Composable
fun Metric(label: String, value: String, modifier: Modifier = Modifier) {
    Column(modifier) {
        Text(label, style = MaterialTheme.typography.labelSmall, color = Color.Gray)
        Text(value, style = MaterialTheme.typography.bodyLarge)
    }
}

fun pct(v: Double?) = v?.let { "${Math.round(it)}" } ?: "–"

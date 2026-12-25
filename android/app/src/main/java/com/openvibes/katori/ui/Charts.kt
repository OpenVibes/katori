package com.openvibes.katori.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.RangeDay
import com.openvibes.katori.data.Weight
import com.openvibes.katori.logic.Times
import com.openvibes.katori.logic.Words
import java.time.LocalDate

/** A bar a day with today's target as a dashed line. A day without meals has no bar; one with estimates a dashed top. */
@Composable
fun BarChart(days: List<RangeDay>, key: String, target: Double?, color: Color, picked: LocalDate?, onPick: (RangeDay) -> Unit) {
    if (days.isEmpty()) return
    val top = maxOf(target ?: 0.0, days.maxOf { it.value(key) ?: 0.0 }, 10.0) * 1.12
    val measure = rememberTextMeasurer()
    val line = Skin.line
    val quiet = Skin.quiet
    val ground = Skin.panel
    val few = days.size <= 10
    // Bars of a month are thin: a finger can slide along them, too.
    val slide = Modifier.pointerInput(days) {
        detectHorizontalDragGestures { change, _ -> days.getOrNull((change.position.x / size.width * days.size).toInt())?.let(onPick) }
    }
    Box(Modifier.fillMaxWidth().height(180.dp).then(slide)) {
        Canvas(Modifier.fillMaxSize()) {
            val style = Type.small.copy(color = quiet)
            val foot = measure.measure("Mon", style).size.height + 6.dp.toPx()
            val h = size.height - foot
            val slot = size.width / days.size
            val bar = minOf(slot * 0.62f, 40.dp.toPx())
            var free = 0f
            days.forEachIndexed { i, d ->
                val date = LocalDate.parse(d.day)
                val mid = slot * i + slot / 2
                val v = d.value(key)
                if (v != null && v > 0) {
                    val tall = maxOf(3.dp.toPx(), (v / top * h).toFloat())
                    drawRoundRect(color, Offset(mid - bar / 2, h - tall), Size(bar, tall), CornerRadius(3.dp.toPx()), alpha = if (picked == null || picked == date) 1f else 0.5f)
                    val dash = minOf(3.dp.toPx(), bar / 3)
                    if (d.estimates > 0) drawLine(
                        ground, Offset(mid - bar / 2, h - tall + 1.dp.toPx()), Offset(mid + bar / 2, h - tall + 1.dp.toPx()), 3.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(dash, dash)),
                    )
                }
                // Names under the bars, as many as there is room for.
                val name = measure.measure(if (few) Times.weekday(date) else Times.shortDate(date), style)
                val x = (mid - name.size.width / 2).coerceIn(0f, size.width - name.size.width)
                if (x >= free) {
                    drawText(name, topLeft = Offset(x, size.height - name.size.height))
                    free = x + name.size.width + (if (few) 2 else 22).dp.toPx()
                }
            }
            drawLine(line, Offset(0f, h), Offset(size.width, h), 1.dp.toPx())
            if (target != null) (h - target / top * h).toFloat().let { y ->
                drawLine(color, Offset(0f, y), Offset(size.width, y), 1.5.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(5.dp.toPx(), 5.dp.toPx())))
            }
        }
        Row(Modifier.fillMaxSize()) {
            days.forEach { d ->
                val said = Times.shortDate(LocalDate.parse(d.day)) + ": " + if (d.logged) Words.amount(key, d.value(key)) else "nothing logged"
                Box(Modifier.weight(1f).fillMaxHeight().clickable(remember { MutableInteractionSource() }, null) { onPick(d) }.semantics { contentDescription = said })
            }
        }
    }
}

/** A dot for each weighing, a line for the 7-day average. */
@Composable
fun WeightChart(weights: List<Weight>) {
    val all = weights.mapNotNull { w -> Times.instant(w.at)?.let { it.epochSecond to w } }.sortedBy { it.first }
    if (all.isEmpty()) return
    val values = all.flatMap { (_, w) -> listOfNotNull(w.kg, w.average) }
    val low = Math.floor(values.min() - 0.3)
    val high = Math.ceil(values.max() + 0.3)
    val measure = rememberTextMeasurer()
    val line = Skin.line
    val quiet = Skin.quiet
    val text = Skin.text
    val beet = Skin.beet
    Canvas(Modifier.fillMaxWidth().height(130.dp).semantics { contentDescription = "Weight from ${Words.kilos(all.first().second.kg)} to ${Words.kilos(all.last().second.kg)}" }) {
        val style = Type.small.copy(color = quiet)
        val names = listOf(low, (low + high) / 2, high).map { it to measure.measure(Words.num(it), style) }
        val left = names.maxOf { it.second.size.width } + 8.dp.toPx()
        val edge = 9.dp.toPx()
        fun y(kg: Double) = (edge + (high - kg) / (high - low) * (size.height - 2 * edge)).toFloat()
        val first = all.first().first
        val span = (all.last().first - first).coerceAtLeast(1)
        fun x(t: Long) = if (all.size == 1) (left + size.width) / 2 else left + edge + (size.width - left - 2 * edge) * (t - first) / span
        names.forEach { (kg, name) ->
            drawLine(line, Offset(left, y(kg)), Offset(size.width, y(kg)), 1.dp.toPx())
            drawText(name, topLeft = Offset(left - 8.dp.toPx() - name.size.width, y(kg) - name.size.height / 2))
        }
        val path = Path()
        all.forEachIndexed { i, (t, w) -> (w.average ?: w.kg).let { if (i == 0) path.moveTo(x(t), y(it)) else path.lineTo(x(t), y(it)) } }
        drawPath(path, beet, style = Stroke(2.5.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
        all.forEach { (t, w) -> drawCircle(text, 3.5.dp.toPx(), Offset(x(t), y(w.kg))) }
    }
}

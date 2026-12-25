package com.openvibes.katori.ui

import android.graphics.Bitmap
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.Meal
import com.openvibes.katori.logic.Words

/** A bowl from above. It fills once when a result arrives. */
@Composable
fun Ring(value: Double?, target: Double?, color: Color, size: Dp) {
    val part = if (value == null || target == null || target <= 0) 0f else (value / target).toFloat().coerceIn(0f, 1f)
    val still = LocalStill.current
    val shown = remember { Animatable(part) }
    LaunchedEffect(part) { if (still) shown.snapTo(part) else shown.animateTo(part, tween(400, easing = FastOutSlowInEasing)) }
    val track = Skin.line
    Canvas(Modifier.size(size)) {
        val w = this.size.width * 0.105f
        val box = Size(this.size.width - w, this.size.height - w)
        val at = Offset(w / 2, w / 2)
        drawArc(track, 0f, 360f, false, at, box, style = Stroke(w))
        if (shown.value > 0f) drawArc(color, -90f, 360f * shown.value, false, at, box, style = Stroke(w, cap = StrokeCap.Round))
    }
}

/** How sure the analyser was, by fill: full, half, outline. */
@Composable
fun SureDot(confidence: String?) {
    val word = Words.sure(confidence)
    val ink = Skin.text
    Canvas(Modifier.size(10.dp).then(if (word != null) Modifier.semantics { contentDescription = word } else Modifier)) {
        if (word == null) return@Canvas
        val w = 1.5.dp.toPx()
        val r = (size.minDimension - w) / 2
        if (confidence == "high") drawCircle(ink) else drawCircle(ink, r, style = Stroke(w))
        if (confidence == "medium") drawArc(ink, 90f, 180f, true)
    }
}

/** Estimate is dashed, confirmed has a tick, failed is red: a shape and a word each time. */
@Composable
fun StatusTag(m: Meal) {
    val ink = when { m.waiting != null -> Skin.warn; m.status == "confirmed" -> Skin.ok; m.failed -> Skin.bad; else -> Skin.quiet }
    val edge = when { m.estimate -> Skin.strong; m.failed || m.waiting != null -> ink; else -> Skin.line }
    val round = RoundedCornerShape(50)
    Row(
        (if (m.estimate) Modifier.dashed(edge) else Modifier.border(1.dp, edge, round)).padding(horizontal = 10.dp, vertical = 3.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (m.status == "confirmed") Icon(Icons.Check, null, Modifier.padding(end = 4.dp).size(13.dp), tint = ink)
        Text(if (m.note.isNotEmpty() && m.waiting != null) "Not accepted" else Words.status(m), style = Type.small, color = ink, maxLines = 1)
    }
}

fun Modifier.dashed(color: Color, corner: Dp = 50.dp): Modifier = drawBehind {
    val r = minOf(corner.toPx(), size.minDimension / 2)
    drawRoundRect(color, cornerRadius = CornerRadius(r), style = Stroke(1.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(4.dp.toPx(), 3.dp.toPx()))))
}

/** A photo by its number, from the phone if it is there. A grey field until it has come, or when it can't. */
@Composable
fun Photo(model: Model, id: Long, size: String, about: String?, modifier: Modifier, fit: ContentScale = ContentScale.Crop) {
    var picture by remember(id, size) { mutableStateOf(model.app.album.ready(id, size) ?: model.app.album.ready(id, "card")) }
    LaunchedEffect(id, size) { model.app.album.load(id, size)?.let { picture = it } }
    Shown(picture, about, modifier, fit)
}

@Composable
fun Shown(picture: Bitmap?, about: String?, modifier: Modifier, fit: ContentScale = ContentScale.Crop) {
    if (picture == null) Box(modifier.background(Skin.line))
    else Image(remember(picture) { picture.asImageBitmap() }, about, modifier, contentScale = fit)
}

/** The app's own mark: ring and beet arc on dark steel. */
@Composable
fun Mark(size: Dp) = Canvas(Modifier.size(size).clip(RoundedCornerShape(size * 0.22f)).background(Color(0xFF1F2627))) {
    val s = this.size.width
    fun ring(r: Float, w: Float, color: Color, sweep: Float) {
        val box = Size(2 * r * s, 2 * r * s)
        drawArc(color, -90f, sweep, false, Offset(s / 2 - r * s, s / 2 - r * s), box, style = Stroke(w * s, cap = if (sweep < 360f) StrokeCap.Round else StrokeCap.Butt))
    }
    ring(0.33f, 0.074f, Color(0xFFDDE3E2), 360f)
    ring(0.229f, 0.07f, Color(0xFFE8588A), 270f)
}

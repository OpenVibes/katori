package com.openvibes.katori.widget

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.ColorFilter
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.Image
import androidx.glance.ImageProvider
import androidx.glance.LocalContext
import androidx.glance.LocalSize
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.SizeMode
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.provideContent
import androidx.glance.background
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.Column
import androidx.glance.layout.Row
import androidx.glance.layout.Spacer
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.padding
import androidx.glance.layout.size
import androidx.glance.layout.width
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.openvibes.katori.KatoriApp
import com.openvibes.katori.MainActivity
import com.openvibes.katori.R
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.Day
import com.openvibes.katori.logic.Hero
import com.openvibes.katori.logic.Times
import com.openvibes.katori.logic.Words

/** What is left today, and the camera, on the home screen. Reads only the phone's own copy. Always dark, like the camera. */
class LeftWidget : GlanceAppWidget() {
    override val sizeMode = SizeMode.Responsive(setOf(SMALL, WIDE))

    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val app = context.applicationContext as KatoriApp
        app.book.load()
        provideContent {
            val b by app.book.view.collectAsState()
            val me by app.store.user.collectAsState()
            Left(b, app.signedIn, Times.today(app.now(), Times.zone(b.settings.tz)).toString(), me.may("see"), me.may("log"))
        }
    }

    companion object {
        val SMALL = DpSize(110.dp, 100.dp)
        val WIDE = DpSize(240.dp, 100.dp)
    }
}

class LeftWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget = LeftWidget()
}

private val text = ColorProvider(Color(0xFFEEF2F1))
private val quiet = ColorProvider(Color(0xFF9CA8A7))
private const val BEET = 0xFFE8588A.toInt()
private const val STEEL = 0xFFEEF2F1.toInt()
private const val TRACK = 0xFF2E3637.toInt()

private fun open(context: Context, where: String) = actionStartActivity(MainActivity.intent(context, where))

@Composable
fun Left(b: Bundle, signedIn: Boolean, today: String, sees: Boolean = true, writes: Boolean = true) {
    val context = LocalContext.current
    val wide = LocalSize.current.width >= LeftWidget.WIDE.width
    val d = b.day(today).takeIf { sees }
    // A copy from yesterday knows nothing about today.
    val old = Times.wall(b.now, Times.zone(b.settings.tz))?.toLocalDate()?.toString() != today
    val hero = d?.let(Hero::of)
    Column(GlanceModifier.fillMaxSize().background(ImageProvider(R.drawable.widget_ground)).padding(12.dp).clickable(open(context, if (signedIn) "today" else "camera")), verticalAlignment = Alignment.CenterVertically) {
        Row(GlanceModifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Column(GlanceModifier.defaultWeight()) {
                when {
                    !signedIn -> Say("Sign in")
                    !sees -> Say("Not switched on")
                    old || d == null -> Say("Open to update")
                    hero == null -> Say(Words.protein(d.totals["protein_g"], d.unknown["protein_g"] ?: 0, rounded = true))
                    else -> {
                        val left = d.left["protein_g"]
                        Say(if (wide || left == null || left <= 0) hero.big else "${Words.whole(left)} g left", if (wide) 20 else 18)
                        if (hero.small.isNotEmpty()) Text(hero.small, maxLines = 1, style = TextStyle(color = quiet, fontSize = 13.sp))
                    }
                }
            }
            if (wide && sees && writes) CameraButton(context)
        }
        Spacer(GlanceModifier.size(8.dp))
        val shown = d?.takeIf { signedIn && !old && hero != null }
        if (wide) Row(GlanceModifier.fillMaxWidth()) {
            Words.main.forEach { n ->
                Column(GlanceModifier.defaultWeight(), horizontalAlignment = Alignment.CenterHorizontally) {
                    Bowl(shown, n.key, 36)
                    Text(n.label, maxLines = 1, style = TextStyle(color = quiet, fontSize = 12.sp))
                }
            }
        } else Row(GlanceModifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Bowl(shown, "protein_g", 44)
            Spacer(GlanceModifier.defaultWeight())
            if (sees && writes) CameraButton(context)
        }
    }
}

@Composable
private fun Say(words: String, size: Int = 17) = Text(words, maxLines = 2, style = TextStyle(color = text, fontSize = size.sp, fontWeight = FontWeight.Bold))

@Composable
private fun CameraButton(context: Context) = Box(GlanceModifier.size(48.dp).background(ImageProvider(R.drawable.widget_button)).clickable(open(context, "camera")), contentAlignment = Alignment.Center) {
    Image(ImageProvider(R.drawable.ic_camera), "Take a photo", GlanceModifier.size(24.dp), colorFilter = ColorFilter.tint(ColorProvider(Color(0xFF1A0A11))))
}

@Composable
private fun Bowl(d: Day?, key: String, size: Int) {
    val total = d?.totals?.get(key)
    val target = d?.target(key)?.value
    val part = if (total == null || target == null || target <= 0) 0f else (total / target).toFloat().coerceIn(0f, 1f)
    Image(ImageProvider(ring(part, if (key == "protein_g") BEET else STEEL)), d?.let { "${Words.nutrient(key).label}: ${Hero.ring(it, key).first}" }, GlanceModifier.size(size.dp))
}

/** Widgets can't draw, so the ring is a small picture. */
private fun ring(part: Float, color: Int): Bitmap {
    val side = 132
    val bitmap = Bitmap.createBitmap(side, side, Bitmap.Config.ARGB_8888)
    val w = side * 0.11f
    val box = RectF(w / 2, w / 2, side - w / 2, side - w / 2)
    val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeWidth = w; this.color = TRACK }
    Canvas(bitmap).run {
        drawArc(box, 0f, 360f, false, pen)
        pen.color = color
        pen.strokeCap = Paint.Cap.ROUND
        if (part > 0f) drawArc(box, -90f, 360f * part, false, pen)
    }
    return bitmap
}

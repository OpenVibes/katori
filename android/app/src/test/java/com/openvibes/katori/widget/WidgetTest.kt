package com.openvibes.katori.widget

import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.View
import android.widget.FrameLayout
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp
import androidx.glance.appwidget.compose
import androidx.test.core.app.ApplicationProvider
import com.openvibes.katori.Demo
import com.openvibes.katori.TestApp
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], application = TestApp::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class WidgetTest {
    private val app: TestApp get() = ApplicationProvider.getApplicationContext()

    private fun words(v: View): String = when (v) {
        is android.widget.TextView -> v.text.toString()
        is android.view.ViewGroup -> (0 until v.childCount).joinToString("|") { words(v.getChildAt(it)) }
        else -> v.contentDescription?.toString().orEmpty()
    }

    private fun draw(name: String, w: Int, h: Int): String {
        val views = runBlocking { LeftWidget().compose(app, size = DpSize(w.dp, h.dp)) }
        val dp = app.resources.displayMetrics.density
        val home = FrameLayout(app)
        val v = views.apply(app, home)
        home.addView(v)
        home.measure(View.MeasureSpec.makeMeasureSpec((w * dp).toInt(), View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec((h * dp).toInt(), View.MeasureSpec.EXACTLY))
        home.layout(0, 0, home.measuredWidth, home.measuredHeight)
        val picture = Bitmap.createBitmap(home.width, home.height, Bitmap.Config.ARGB_8888)
        home.draw(Canvas(picture))
        File(System.getProperty("katori.shots")!!, "$name.png").apply { parentFile!!.mkdirs() }.outputStream().use { picture.compress(Bitmap.CompressFormat.PNG, 100, it) }
        return words(home)
    }

    @Test fun `what is left, or why it can't be said`() {
        RuntimeEnvironment.setQualifiers("xhdpi")
        assertTrue(draw("widget-signed-out", 300, 130).contains("Sign in"))
        app.signIn()
        assertTrue(draw("widget-no-copy", 300, 130).contains("Open to update"))
        app.book.replace(Demo.bundle(), "", emptySet())
        draw("widget-wide", 300, 130).let { assertTrue(it, it.contains("41 g protein left") && it.contains("597 kcal left")) }
        draw("widget-small", 150, 130).let { assertTrue(it, it.contains("41 g left")) }
    }
}

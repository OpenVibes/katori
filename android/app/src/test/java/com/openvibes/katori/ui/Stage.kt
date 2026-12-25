package com.openvibes.katori.ui

import android.Manifest
import android.annotation.SuppressLint
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsNode
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onLast
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTextReplacement
import androidx.test.core.app.ActivityScenario
import androidx.test.core.app.ApplicationProvider
import com.openvibes.katori.Demo
import com.openvibes.katori.MainActivity
import com.openvibes.katori.TestApp
import androidx.test.espresso.IdlingPolicies
import org.junit.After
import org.junit.Before
import org.junit.Rule
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.shadows.ShadowLooper
import java.io.File
import java.util.concurrent.TimeUnit

/** Runs the real activity on the demo's answers and draws what is on it, sheets and dialogs included. */
abstract class Stage {
    @get:Rule val rule = createEmptyComposeRule()
    protected val app: TestApp get() = ApplicationProvider.getApplicationContext()
    protected var scene: ActivityScenario<MainActivity>? = null
    protected lateinit var model: Model

    protected val plate: File by lazy { File(app.cacheDir, "plate.jpg").apply { writeBytes(Demo.bytes("photo-6.jpg")) } }

    @Before fun hurry() = IdlingPolicies.setMasterPolicyTimeout(8, TimeUnit.SECONDS)

    @After fun end() { scene?.close() }

    /** [where] as in a notification; with [camera] the finder shows a plate instead of a real camera. */
    protected fun open(where: String? = null, camera: Boolean = true) {
        scene?.close()
        if (camera) shadowOf(app).grantPermissions(Manifest.permission.CAMERA) else shadowOf(app).denyPermissions(Manifest.permission.CAMERA)
        shadowOf(app).grantPermissions(Manifest.permission.POST_NOTIFICATIONS)
        val intent = Intent(app, MainActivity::class.java)
        if (camera) intent.putExtra("photo", plate.path)
        if (where != null) intent.putExtra("open", where)
        scene = ActivityScenario.launch<MainActivity>(intent).onActivity { a -> model = androidx.lifecycle.ViewModelProvider(a)[Model::class.java] }
        settle()
    }

    /** Until nothing is asked, read or moving any more. */
    protected fun settle() {
        var quiet = 0
        var rounds = 0
        while (quiet < 4 && rounds++ < 100) {
            rule.mainClock.advanceTimeBy(60)
            shadowOf(Looper.getMainLooper()).idleFor(60, TimeUnit.MILLISECONDS)
            rule.waitForIdle()
            Thread.sleep(15)
            quiet = if (app.busy.get() == 0) quiet + 1 else 0
        }
        ShadowLooper.idleMainLooper()
        rule.waitForIdle()
    }

    protected fun tap(text: String, last: Boolean = false) {
        val all = rule.onAllNodes(hasText(text) or hasContentDescription(text))
        val one = if (last) all.onLast() else all.onFirst()
        one.performClick()
        settle()
    }

    protected fun scroll(text: String) {
        rule.onAllNodes(androidx.compose.ui.test.hasScrollToNodeAction()).onFirst().performScrollToNode(hasText(text, substring = true))
        settle()
    }

    protected fun type(label: String, text: String) {
        rule.onAllNodes(hasSetTextAction() and (hasText(label) or hasContentDescription(label))).onFirst().performTextReplacement(text)
        settle()
    }

    protected fun sees(text: String) = rule.onAllNodes(hasText(text, substring = true) or hasContentDescription(text, substring = true)).fetchSemanticsNodes().isNotEmpty()

    // ---- drawing

    @SuppressLint("PrivateApi")
    private fun windows(): List<View> {
        val global = Class.forName("android.view.WindowManagerGlobal")
        val one = global.getMethod("getInstance").invoke(null)
        @Suppress("UNCHECKED_CAST")
        return (global.getDeclaredField("mViews").apply { isAccessible = true }.get(one) as List<View>).filter { it.isShown && it.width > 0 }
    }

    protected fun draw(): Bitmap {
        val screen = app.resources.displayMetrics
        val picture = Bitmap.createBitmap(screen.widthPixels, screen.heightPixels, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(picture)
        rule.runOnUiThread {
            for (v in windows()) {
                val p = v.layoutParams as? WindowManager.LayoutParams
                if (p != null && p.flags and WindowManager.LayoutParams.FLAG_DIM_BEHIND != 0) canvas.drawColor(Color.argb((p.dimAmount * 255).toInt(), 0, 0, 0))
                val x = if (v.width < screen.widthPixels) (screen.widthPixels - v.width) / 2f else 0f
                val y = if (v.height >= screen.heightPixels) 0f else if (p?.gravity?.and(Gravity.VERTICAL_GRAVITY_MASK) == Gravity.BOTTOM) (screen.heightPixels - v.height).toFloat() else (screen.heightPixels - v.height) / 2f
                canvas.save()
                canvas.translate(x, y)
                v.draw(canvas)
                canvas.restore()
            }
        }
        return picture
    }

    // ---- what fingers and TalkBack need

    /** Everything that can be tapped and is smaller than 48 dp, or has nothing to read out. */
    protected fun troubles(): List<String> {
        val dp = app.resources.displayMetrics.density
        val out = mutableListOf<String>()
        fun words(n: SemanticsNode): String = (n.config.getOrNull(SemanticsProperties.ContentDescription).orEmpty() + n.config.getOrNull(SemanticsProperties.Text).orEmpty().map { it.text } + listOfNotNull(n.config.getOrNull(SemanticsProperties.EditableText)?.text)).filter { it.isNotBlank() }.joinToString(" ")
        rule.onAllNodes(isRoot()).fetchSemanticsNodes().forEach { root ->
            fun walk(n: SemanticsNode) {
                val tappable = n.config.contains(SemanticsActions.OnClick) && !n.config.contains(SemanticsProperties.Disabled)
                if (tappable) {
                    val w = n.size.width / dp
                    val h = n.size.height / dp
                    if (words(n).isEmpty() && n.config.getOrNull(SemanticsProperties.EditableText) == null) out += "no words: ${n.boundsInRoot}"
                    // The bars of the chart stand close together; a finger can also slide along them.
                    val bar = h > 170 && w > 8
                    if (!bar && (w < 47.5f || h < 47.5f)) out += "small: '${words(n).take(40)}' ${w.toInt()}×${h.toInt()}"
                }
                n.children.forEach(::walk)
            }
            walk(root)
        }
        return out.distinct()
    }

    companion object {
        fun phone(w: Int, h: Int, night: Boolean, font: Float = 1f) {
            RuntimeEnvironment.setQualifiers("w${w}dp-h${h}dp-${if (night) "night" else "notnight"}-xhdpi")
            RuntimeEnvironment.setFontScale(font)
        }
    }
}

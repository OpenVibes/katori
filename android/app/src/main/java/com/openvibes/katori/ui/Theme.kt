@file:OptIn(ExperimentalTextApi::class)

package com.openvibes.katori.ui

import android.provider.Settings
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.ExperimentalTextApi
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import com.openvibes.katori.R

/** Steel and beet (docs/BRAND.md). Beet marks what can be pressed, and protein. */
class Palette(
    val dark: Boolean, val ground: Color, val panel: Color, val raised: Color, val line: Color, val strong: Color, val text: Color, val quiet: Color,
    val beet: Color, val onBeet: Color, val ok: Color, val warn: Color, val bad: Color,
)

val Dark = Palette(
    true, Color(0xFF131718), Color(0xFF1B2021), Color(0xFF252B2C), Color(0xFF2E3637), Color(0xFF5A6665), Color(0xFFEEF2F1), Color(0xFF9CA8A7),
    Color(0xFFE8588A), Color(0xFF1A0A11), Color(0xFF6CC08B), Color(0xFFE5A93D), Color(0xFFF0705A),
)
val Light = Palette(
    false, Color(0xFFEEF1F0), Color(0xFFFFFFFF), Color(0xFFFFFFFF), Color(0xFFD5DBDA), Color(0xFF8A9695), Color(0xFF171C1D), Color(0xFF586463),
    Color(0xFFB3245C), Color(0xFFFFFFFF), Color(0xFF25764A), Color(0xFF8A5A00), Color(0xFFB3341F),
)

private val LocalPalette = staticCompositionLocalOf { Dark }

val Skin: Palette
    @Composable @ReadOnlyComposable get() = LocalPalette.current

/** Android's "Remove animations" (or an animation speed of 0): nothing moves. */
val LocalStill = staticCompositionLocalOf { false }

private fun anek(width: Float) = FontFamily(listOf(400, 500, 600, 700).map { w ->
    Font(R.font.anek_latin, FontWeight(w), variationSettings = FontVariation.Settings(FontVariation.weight(w), FontVariation.width(width)))
})
private val Anek = anek(100f)
private val AnekNarrow = anek(85f)

object Type {
    private const val NUMBERS = "tnum"
    val body = TextStyle(fontFamily = Anek, fontWeight = FontWeight.W400, fontSize = 15.sp, lineHeight = 21.5.sp, letterSpacing = 0.em, fontFeatureSettings = NUMBERS)
    val strong = body.copy(fontWeight = FontWeight.W600)
    val small = body.copy(fontSize = 13.sp, lineHeight = 18.5.sp)
    val label = small.copy(fontWeight = FontWeight.W500, fontSize = 14.sp)
    val title = body.copy(fontWeight = FontWeight.W600, fontSize = 24.sp, lineHeight = 29.sp, letterSpacing = (-0.015).em)
    val heading = body.copy(fontWeight = FontWeight.W600, fontSize = 18.sp, lineHeight = 23.sp)
    val number = heading.copy(fontSize = 20.sp, lineHeight = 25.sp)
    val hero = body.copy(fontFamily = AnekNarrow, fontWeight = FontWeight.W600, fontSize = 34.sp, lineHeight = 36.sp, letterSpacing = (-0.02).em)
    val narrow = small.copy(fontFamily = AnekNarrow)
}

@Composable
fun KatoriTheme(dark: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) {
    val p = if (dark) Dark else Light
    val base = if (dark) darkColorScheme() else lightColorScheme()
    val colors = base.copy(
        primary = p.beet, onPrimary = p.onBeet, primaryContainer = p.beet, onPrimaryContainer = p.onBeet, secondary = p.text, onSecondary = p.ground,
        secondaryContainer = p.raised, onSecondaryContainer = p.text, tertiary = p.beet, onTertiary = p.onBeet, tertiaryContainer = p.raised, onTertiaryContainer = p.text,
        background = p.ground, onBackground = p.text, surface = p.ground, onSurface = p.text, onSurfaceVariant = p.quiet, surfaceVariant = p.raised,
        surfaceContainerLowest = p.ground, surfaceContainerLow = p.panel, surfaceContainer = p.raised, surfaceContainerHigh = p.raised, surfaceContainerHighest = p.raised,
        outline = p.strong, outlineVariant = p.line, error = p.bad, onError = p.onBeet, inverseSurface = p.text, inverseOnSurface = p.ground, inversePrimary = p.beet, surfaceTint = p.panel,
    )
    val type = Typography(
        bodyLarge = Type.body, bodyMedium = Type.body, bodySmall = Type.small, labelLarge = Type.strong, labelMedium = Type.label, labelSmall = Type.small,
        titleLarge = Type.heading, titleMedium = Type.strong, titleSmall = Type.strong, headlineSmall = Type.heading, displayLarge = Type.hero.copy(fontSize = 52.sp, lineHeight = 60.sp), displayMedium = Type.hero.copy(fontSize = 44.sp, lineHeight = 52.sp),
    )
    val context = LocalContext.current
    val still = remember(context) { Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f }
    MaterialTheme(colorScheme = colors, typography = type) {
        CompositionLocalProvider(LocalPalette provides p, LocalStill provides still, LocalContentColor provides p.text, content = content)
    }
}

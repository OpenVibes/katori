package com.openvibes.katori.ui

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.unit.dp

/** Lucide (ISC, assets/licenses); the bowl is Katori's own. */
object Icons {
    val Bowl by icon("M12 4a8 8 0 1 0 0 16a8 8 0 1 0 0 -16Z M12 7.6A4.4 4.4 0 1 1 7.6 12")
    val Bars by icon("M4 20V10 M10 20V4 M16 20v-7 M22 20H2")
    val Food by icon("M4 4h16a1.500 1.500 0 0 1 1.500 1.500v13a1.500 1.500 0 0 1 -1.500 1.500h-16a1.500 1.500 0 0 1 -1.500 -1.500v-13a1.500 1.500 0 0 1 1.500 -1.500Z M7 9h10 M7 13h10 M7 17h5")
    val Person by icon("M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2 M8 7a4 4 0 1 0 8 0a4 4 0 1 0 -8 0Z")
    val Camera by icon("M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.500-3Z M9 13a3 3 0 1 0 6 0a3 3 0 1 0-6 0Z")
    val Gallery by icon("M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z M7 9a2 2 0 1 0 4 0a2 2 0 1 0-4 0Z M21 15l-3.086-3.086a2 2 0 0 0-2.828 0L6 21")
    val Keyboard by icon("M4 5h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Z M6.500 9h.01 M10 9h.01 M14 9h.01 M17.500 9h.01 M8 15h8 M6.500 12h.01 M12 12h.01 M17.500 12h.01")
    val Barcode by icon("M3 5v14 M8 5v14 M12 5v14 M17 5v14 M21 5v14")
    val Add by icon("M5 12h14 M12 5v14")
    val Minus by icon("M5 12h14")
    val Check by icon("M20 6 9 17l-5-5")
    val Left by icon("M15 18l-6-6 6-6")
    val Right by icon("M9 18l6-6-6-6")
    val Down by icon("M6 9l6 6 6-6")
    val Calendar by icon("M8 2v4 M16 2v4 M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z M3 10h18")
    val More by icon("M12 12h.01 M19 12h.01 M5 12h.01")
    val Water by icon("M12 22a7 7 0 0 0 7-7c0-2-1-3.900-3-5.500s-3.500-4-4-6.500c-.5 2.500-2 4.900-4 6.500C6 11.100 5 13 5 15a7 7 0 0 0 7 7Z")
    val Swap by icon("M8 3 4 7l4 4 M4 7h16 M16 21l4-4-4-4 M20 17H4")
    val Trash by icon("M3 6h18 M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6 M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2")
    val Star by icon("M12 2.500l2.900 6 6.600.9-4.800 4.600 1.200 6.500L12 17.400 6.100 20.500l1.200-6.500L2.500 9.400l6.600-.9Z")
    val Search by icon("M21 21l-4.340-4.340 M3 11a8 8 0 1 0 16 0a8 8 0 1 0-16 0Z")
    val Close by icon("M18 6 6 18 M6 6l12 12")
    val Offline by icon("M2 2l20 20 M5.782 5.782A7 7 0 0 0 9 19h8.500a4.500 4.500 0 0 0 1.307-.193 M21.532 16.500A4.500 4.500 0 0 0 17.500 10h-1.790A7.008 7.008 0 0 0 10 5.070")
    val History by icon("M3 12a9 9 0 1 0 9-9 9.750 9.750 0 0 0-6.740 2.740L3 8 M3 3v5h5 M12 7v5l4 2")
    val Settings by icon("M4 21v-7 M4 10V3 M12 21v-9 M12 8V3 M20 21v-5 M20 12V3 M2 14h4 M10 8h4 M18 16h4")
    val Target by icon("M2 12a10 10 0 1 0 20 0a10 10 0 1 0-20 0Z M6 12a6 6 0 1 0 12 0a6 6 0 1 0-12 0Z M10 12a2 2 0 1 0 4 0a2 2 0 1 0-4 0Z")
    val SignOut by icon("M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4 M16 17L21 12L16 7 M21 12L9 12")
    val Send by icon("M5 12h14 M12 5l7 7-7 7")
    val Key by icon("M7 15.500a5.500 5.500 0 1 0 0 .01Z M11.500 11.500L21 2 M16 7l3 3")

    private fun icon(d: String) = lazy(LazyThreadSafetyMode.NONE) {
        ImageVector.Builder(defaultWidth = 24.dp, defaultHeight = 24.dp, viewportWidth = 24f, viewportHeight = 24f)
            .addPath(pathData = PathParser().parsePathString(d).toNodes(), stroke = SolidColor(Color.Black), strokeLineWidth = 2f, strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round)
            .build()
    }
}

package com.openvibes.katori.logic

import com.google.zxing.BarcodeFormat
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.MultiFormatReader
import com.google.zxing.NotFoundException
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.oned.UPCEReader

/** Reads the barcode of a packet from one camera frame, on the phone itself. */
object Codes {
    private val hints = mapOf(
        DecodeHintType.POSSIBLE_FORMATS to listOf(BarcodeFormat.EAN_13, BarcodeFormat.EAN_8, BarcodeFormat.UPC_A, BarcodeFormat.UPC_E),
        DecodeHintType.TRY_HARDER to true,
    )

    /** [light] is the frame's brightness, [stride] bytes a row. Tries it as it is, then turned a quarter: the sensor lies on its side. */
    fun read(light: ByteArray, stride: Int, width: Int, height: Int): String? =
        one(light, stride, width, height) ?: one(turned(light, stride, width, height), height, height, width)

    private fun one(light: ByteArray, stride: Int, width: Int, height: Int): String? {
        // The last row of a frame may be shorter than the stride.
        val rows = if (light.size >= stride * height) height else light.size / stride
        if (rows <= 0) return null
        return try {
            val got = MultiFormatReader().decode(BinaryBitmap(HybridBinarizer(PlanarYUVLuminanceSource(light, stride, rows, 0, 0, width, rows, false))), hints)
            if (got.barcodeFormat == BarcodeFormat.UPC_E) UPCEReader.convertUPCEtoUPCA(got.text) else got.text
        } catch (_: NotFoundException) {
            null
        }
    }

    private fun turned(light: ByteArray, stride: Int, width: Int, height: Int): ByteArray {
        val out = ByteArray(width * height)
        for (y in 0 until height) for (x in 0 until width) {
            val from = y * stride + x
            if (from < light.size) out[x * height + (height - 1 - y)] = light[from]
        }
        return out
    }

    /** What was typed as digits, when it can be a packet's. */
    fun typed(text: String): String? = text.filterNot { it.isWhitespace() }.takeIf { it.length in 8..14 && it.all(Char::isDigit) }
}

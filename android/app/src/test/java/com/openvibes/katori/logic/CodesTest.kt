package com.openvibes.katori.logic

import com.google.zxing.BarcodeFormat
import com.google.zxing.MultiFormatWriter
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import kotlin.random.Random

class CodesTest {
    /** A camera frame with the code in the middle, some noise, and bytes at the end of each row that aren't picture. */
    private fun frame(digits: String, format: BarcodeFormat, turned: Boolean = false, stride: Int = 1312): ByteArray {
        val code = MultiFormatWriter().encode(digits, format, 480, 200)
        val dust = Random(1)
        val out = ByteArray(stride * 720) { (150 + dust.nextInt(20)).toByte() }
        for (y in 0 until code.height) for (x in 0 until code.width) {
            val v = (if (code[x, y]) 35 + dust.nextInt(20) else 205 + dust.nextInt(20)).toByte()
            if (turned) out[(100 + x) * stride + 500 + y] = v else out[(240 + y) * stride + 400 + x] = v
        }
        return out
    }

    @Test fun `reads a packet, upright and lying on its side`() {
        assertEquals("8901262010016", Codes.read(frame("8901262010016", BarcodeFormat.EAN_13), 1312, 1280, 720))
        assertEquals("8901262010016", Codes.read(frame("8901262010016", BarcodeFormat.EAN_13, turned = true), 1312, 1280, 720))
        assertEquals("96385074", Codes.read(frame("96385074", BarcodeFormat.EAN_8), 1312, 1280, 720))
    }

    @Test fun `the last row of a frame may be short`() = assertEquals("8901262010016", frame("8901262010016", BarcodeFormat.EAN_13).let { Codes.read(it.copyOf(it.size - 32), 1312, 1280, 720) })

    @Test fun `a table without a packet is nothing`() {
        assertNull(Codes.read(ByteArray(1280 * 720) { Random(it).nextInt(256).toByte() }, 1280, 1280, 720))
        assertNull(Codes.read(ByteArray(0), 1280, 1280, 720))
    }

    @Test fun `typed digits`() {
        assertEquals("8901262010016", Codes.typed("890 1262 010016"))
        assertNull(Codes.typed("1234567"))
        assertNull(Codes.typed("89012620100ab"))
    }
}

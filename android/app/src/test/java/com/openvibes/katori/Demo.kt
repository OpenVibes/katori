package com.openvibes.katori

import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.KatoriJson
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

/** The demo server's own answers, recorded by tools/record-demo.sh. */
object Demo {
    fun text(name: String): String = Demo::class.java.getResource("/demo/$name")!!.readText()
    fun bytes(name: String): ByteArray = Demo::class.java.getResource("/demo/$name")!!.readBytes()
    fun bundle(): Bundle = KatoriJson.decodeFromString(text("bundle.json"))
    val zone: ZoneId = ZoneId.of("Asia/Kolkata")
    val now: Instant = Instant.parse("2026-12-25T09:02:00Z")          // 14:32 in the demo's kitchen
    val today: LocalDate = LocalDate.of(2026, 12, 25)
}

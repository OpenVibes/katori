package com.openvibes.katori.logic

import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale

/** Days and clocks are the server's (its `tz`), wherever the phone is, so a meal is on the same day everywhere. */
object Times {
    private fun f(pattern: String) = DateTimeFormatter.ofPattern(pattern, Locale.ENGLISH)
    private val clock = f("HH:mm")
    private val dayMonth = f("EEE d MMM")
    private val short = f("d MMM")
    private val weekday = f("EEE")
    private val exact = f("yyyy-MM-dd'T'HH:mm:ssXXX")

    fun zone(tz: String): ZoneId = if (tz.isEmpty()) ZoneId.systemDefault() else runCatching { ZoneId.of(tz) }.getOrDefault(ZoneId.systemDefault())
    fun instant(text: String?): Instant? = text?.let { runCatching { OffsetDateTime.parse(it).toInstant() }.getOrNull() }
    fun wall(text: String?, zone: ZoneId): LocalDateTime? = instant(text)?.let { LocalDateTime.ofInstant(it, zone) }
    fun stamp(at: Instant, zone: ZoneId = ZoneOffset.UTC): String = at.truncatedTo(ChronoUnit.SECONDS).atZone(zone).format(exact)

    fun today(now: Instant, zone: ZoneId): LocalDate = now.atZone(zone).toLocalDate()          // LocalDate.ofInstant needs Android 14
    fun date(text: String): LocalDate? = runCatching { LocalDate.parse(text) }.getOrNull()
    fun time(text: String): LocalTime? = runCatching { LocalTime.parse(text) }.getOrNull()

    /** "13:05" */
    fun clock(text: String?, zone: ZoneId): String = wall(text, zone)?.format(clock).orEmpty()
    fun clock(time: LocalTime): String = time.format(clock)

    /** "Today", "Yesterday", "Thu 24 Dec" */
    fun dayName(day: LocalDate, today: LocalDate): String = when (day) {
        today -> "Today"
        today.minusDays(1) -> "Yesterday"
        else -> day.format(dayMonth)
    }
    fun shortDate(day: LocalDate): String = day.format(short)
    fun weekday(day: LocalDate): String = day.format(weekday)

    /** The server's own rule (section 5), used for the preset and for meals that wait. */
    fun slot(time: LocalTime): String = when (time.hour) { in 4..10 -> "breakfast"; in 11..15 -> "lunch"; in 16..18 -> "snack"; else -> "dinner" }

    /** When a photo counts as eaten: its own time if that is within the last 7 days and not in the future, else now. */
    fun photoTime(taken: Instant?, now: Instant): Instant =
        if (taken != null && !taken.isAfter(now) && Duration.between(taken, now) <= Duration.ofDays(7)) taken else now
}

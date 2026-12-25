package com.openvibes.katori.logic

import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.Day
import com.openvibes.katori.data.Meal
import com.openvibes.katori.data.Nudges
import com.openvibes.katori.data.Op
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.ZonedDateTime

/** What the phone says by itself: one line per meal it sent, and the two reminders of the day. */
object Notices {
    data class Notice(val title: String, val text: String)

    /** Null while it is still being looked at, or when there is nothing to say. */
    fun meal(m: Meal, day: Day?): Notice? {
        val slot = Words.slot(m.slot)
        return when {
            m.failed -> Notice("$slot: couldn't analyse " + if (m.photo != null) "the photo" else "what you ate", Words.reason(m.analysis.reason))
            !m.estimate -> null
            m.items.isEmpty() -> null
            else -> Notice("$slot: ${Words.energy(m.totals, m.unknown, rounded = true).replace(" · ", ", ")}. Looks right?", listOfNotNull(Words.plate(m), day?.let { Hero.of(it)?.big?.plus(" today") }).joinToString("\n"))
        }
    }

    enum class Kind { Lunch, Evening }

    /** The next time a reminder is due after [now], or null when it is off. */
    fun next(kind: Kind, nudges: Nudges, now: ZonedDateTime): ZonedDateTime? {
        val n = if (kind == Kind.Lunch) nudges.lunch else nudges.evening
        val time = Times.time(n.at)?.takeIf { n.on } ?: return null
        val today = now.toLocalDate().atTime(time).atZone(now.zone)
        return if (today.isAfter(now)) today else now.toLocalDate().plusDays(1).atTime(time).atZone(now.zone)
    }

    /** Whether a reminder that rings [now] still makes sense: a phone that was off all afternoon says nothing about lunch at night. */
    fun fresh(kind: Kind, nudges: Nudges, now: ZonedDateTime): Boolean {
        val n = if (kind == Kind.Lunch) nudges.lunch else nudges.evening
        val time = Times.time(n.at)?.takeIf { n.on } ?: return false
        val due = now.toLocalDate().atTime(time).atZone(now.zone)
        return !now.isBefore(due.minusMinutes(1)) && Duration.between(due, now) <= Duration.ofHours(2)
    }

    /** "No lunch logged yet", unless one is in the bundle or waits in the outbox. */
    fun lunch(view: Bundle, today: LocalDate): Notice? {
        val meals = view.day(today.toString())?.meals.orEmpty()
        return if (meals.any { it.slot == "lunch" }) null else Notice("No lunch logged yet", "Take a photo of your plate, or type it.")
    }

    /** The day's numbers as last known, and the sentence an agent left for today. [base] is the server's own copy, without cards that wait. */
    fun evening(base: Bundle, ops: List<Op>, today: LocalDate): Notice {
        val d = base.day(today.toString())
        val waiting = ops.count { it.kind == Op.MEAL && !it.cancelled && Overlay.dayOf(it, base) == today.toString() }
        val more = listOfNotNull(
            if (waiting > 0) Words.waitingMeals(waiting) else null,
            d?.suggestions?.lastOrNull()?.let { "${it.by}: ${it.text}" },
        ).joinToString("\n")
        if (d == null || d.meals.none { it.items.isNotEmpty() }) return Notice(if (waiting > 0) "Today: no numbers yet" else "Nothing logged today", more)
        val t = d.target("protein_g")
        val missing = d.unknown["protein_g"] ?: 0
        val protein = when {
            d.totals["protein_g"] == null || t == null -> Words.protein(d.totals["protein_g"], missing, rounded = true)
            else -> (if (missing > 0) "at least " else "") + "${Words.whole(d.totals["protein_g"]!!)} of ${Words.whole(t.value)} g protein"
        }
        return Notice("Today: ${Words.kcal(d.totals["kcal"], d.unknown["kcal"] ?: 0)}, $protein", more)
    }

    /** Which of the [watched] meals have news now. A meal that is gone from the server's copy isn't watched any more. */
    fun news(watched: Set<Long>, base: Bundle): Pair<List<Meal>, Set<Long>> {
        val found = watched.mapNotNull(base::meal)
        return found.filterNot { it.analysing } to found.filter { it.analysing }.map { it.id }.toSet()
    }

    /** How long after [since] a meal is worth asking about again by a waiting worker. */
    fun worthWaiting(since: Instant, now: Instant): Boolean = Duration.between(since, now) < Duration.ofMinutes(9)
}

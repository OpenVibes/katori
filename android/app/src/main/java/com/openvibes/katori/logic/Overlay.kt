package com.openvibes.katori.logic

import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.Day
import com.openvibes.katori.data.Meal
import com.openvibes.katori.data.Op
import com.openvibes.katori.data.Target
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.intOrNull
import java.time.Instant

/**
 * The server's copy with this phone's own changes on it. Meals that wait are shown as cards, but never counted:
 * only the server works out nutrients. Water is a plain sum of drinks, so it does count at once.
 */
object Overlay {
    fun apply(base: Bundle, ops: List<Op>, now: Instant): Bundle {
        if (base.now.isEmpty()) return base
        val zone = Times.zone(base.settings.tz)
        val today = Times.today(now, zone).toString()
        val days = if (base.day(today) == null && today > (base.days.firstOrNull()?.day ?: "")) listOf(empty(today, base.targets)) + base.days else base.days
        val live = ops.filterNot { it.held }
        return base.copy(days = days.map { d -> on(d, live.filter { it.kind == Op.CONFIRM || dayOf(it, base) == d.day }) })
    }

    /** A day nobody ate on yet: everything is left. */
    fun empty(day: String, targets: List<Target>) = Day(
        day = day, totals = Words.nutrients.associate { it.key to 0.0 }, targets = targets, left = targets.associate { it.nutrient to it.value },
    )

    fun dayOf(op: Op, base: Bundle): String {
        val zone = Times.zone(base.settings.tz)
        return Times.today(Times.instant(op.at) ?: Instant.EPOCH, zone).toString()
    }

    private fun on(d: Day, ops: List<Op>): Day {
        if (ops.isEmpty()) return d
        val there = d.meals.mapNotNull { it.clientId }.toSet()
        val gone = ops.filter { it.cancelled }.map { it.id }.toSet()
        val confirms = ops.filter { it.kind == Op.CONFIRM }
        val waiting = ops.filter { it.kind == Op.MEAL && !it.cancelled && it.id !in there }.map(::card)
        val meals = d.meals.filterNot { it.clientId in gone }.map { m ->
            if (m.estimate && confirms.any { it.meal == m.id && it.seen == m.updatedAt }) m.copy(status = "confirmed") else m
        }
        val drinks = d.water.entries.mapNotNull { it.clientId }.toSet()
        val poured = ops.filter { it.kind == Op.WATER && !it.cancelled && it.refused == null && it.id !in drinks }.sumOf { it.int("ml") }
        val spilled = d.water.entries.filter { it.clientId in gone }.sumOf { it.ml }
        return d.copy(
            meals = if (waiting.isEmpty()) meals else (meals + waiting).sortedByDescending { Times.instant(it.eatenAt) ?: Instant.EPOCH },
            water = d.water.copy(drunk = d.water.drunk + poured - spilled),
        )
    }

    /** A meal in the outbox as a card. Its number is below zero, so it is never mistaken for one of the server's. */
    fun card(op: Op): Meal = Meal(
        id = -1L - (op.id.hashCode().toLong() and 0x7fffffff), clientId = op.id, title = if (op.photo == null) op.title else "", slot = op.text("slot").ifEmpty { "snack" },
        eatenAt = op.at, words = op.text("words"), status = "waiting", waiting = op.id, note = op.refused.orEmpty(), barcode = op.text("barcode").ifEmpty { null },
    )

    private fun Op.int(key: String) = (body[key] as? JsonPrimitive)?.intOrNull ?: 0
}

fun Op.text(key: String): String = body.text(key)
fun JsonObject.text(key: String): String = (this[key] as? JsonPrimitive)?.contentOrNull.orEmpty()

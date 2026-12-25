package com.openvibes.katori.logic

import com.openvibes.katori.data.Op
import com.openvibes.katori.data.Usual
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonObjectBuilder
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.addJsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray
import java.time.Instant
import java.time.LocalDateTime
import java.time.ZoneId
import java.util.UUID

/** Makes what goes in the outbox. The time is always the moment it was made, never when it was sent. */
object Plates {
    fun newId(): String = UUID.randomUUID().toString()

    fun photo(id: String, at: Instant, zone: ZoneId, held: Boolean = false): Op = meal(id, at, zone, "Photo") {}.copy(photo = "$id.jpg", held = held)

    fun words(words: String, at: Instant, zone: ZoneId, slot: String) = meal(newId(), at, zone, words, slot) { put("words", words) }
    fun packet(digits: String, name: String, grams: Double?, at: Instant, zone: ZoneId, slot: String) =
        meal(newId(), at, zone, name, slot) { put("barcode", digits); if (grams != null) put("grams", grams) }
    fun copy(meal: Long, title: String, at: Instant, zone: ZoneId, slot: String) = meal(newId(), at, zone, title, slot) { put("copy_of", meal) }
    fun favourite(id: Long, name: String, at: Instant, zone: ZoneId, slot: String) = meal(newId(), at, zone, name, slot) { put("favourite_id", id) }
    fun food(id: String, name: String, u: Usual, at: Instant, zone: ZoneId, slot: String) = meal(newId(), at, zone, name, slot) {
        putJsonArray("items") {
            addJsonObject {
                put("food", id)
                if (u.count != null && u.unit != null && u.unit != "g") { put("count", u.count); put("unit", u.unit) } else put("grams", u.grams)
            }
        }
    }

    private fun meal(id: String, at: Instant, zone: ZoneId, title: String, slot: String = "", more: JsonObjectBuilder.() -> Unit) = Op(
        id = id, kind = Op.MEAL, at = Times.stamp(at, zone), title = title,
        body = buildJsonObject {
            put("client_id", id)
            put("eaten_at", Times.stamp(at, zone))
            put("slot", slot.ifEmpty { Times.slot(LocalDateTime.ofInstant(at, zone).toLocalTime()) })
            more()
        },
    )

    fun water(ml: Int, at: Instant, zone: ZoneId): Op = plain(Op.WATER, at, zone, "$ml ml water") { put("ml", ml) }
    fun weight(kg: Double, at: Instant, zone: ZoneId): Op = plain(Op.WEIGHT, at, zone, "${Words.num(kg)} kg") { put("kg", kg) }

    private fun plain(kind: String, at: Instant, zone: ZoneId, title: String, more: JsonObjectBuilder.() -> Unit): Op {
        val id = newId()
        return Op(id, kind, buildJsonObject { put("client_id", id); put("at", Times.stamp(at, zone)); more() }, Times.stamp(at, zone), title)
    }

    /** What the sheet changed before the photo went out. */
    fun edit(op: Op, words: String = op.text("words"), at: Instant? = null, slot: String = op.text("slot"), zone: ZoneId): Op {
        val stamp = if (at == null) op.at else Times.stamp(at, zone)
        val body = op.body + mapOf("slot" to JsonPrimitive(slot), "eaten_at" to JsonPrimitive(stamp))
        return op.copy(at = stamp, body = JsonObject(if (words.isBlank()) body - "words" else body + ("words" to JsonPrimitive(words.trim()))))
    }
}

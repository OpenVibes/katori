package com.openvibes.katori.ui

import androidx.compose.runtime.mutableStateMapOf
import androidx.lifecycle.viewModelScope
import com.openvibes.katori.data.ApiError
import com.openvibes.katori.data.Item
import com.openvibes.katori.data.Learned
import com.openvibes.katori.data.Meal
import com.openvibes.katori.logic.Words
import kotlinx.coroutines.Job
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.IOException

/** What the person set on a food and the server hasn't answered yet. */
data class Draft(val count: Double?, val grams: Double)

/** Taps on − and + are one change: it goes out 0.4 s after the last one, also when the page was left meanwhile. */
class Corrections(private val model: Model) {
    val drafts = mutableStateMapOf<Long, Draft>()
    private class Waiting(var body: Map<String, JsonPrimitive>, var job: Job? = null, var going: Boolean = false)
    private val waiting = mutableMapOf<Long, Waiting>()
    private val one = Mutex()

    fun count(meal: Meal, item: Item, count: Double, show: (Meal) -> Unit) =
        send(meal, item, Draft(count, item.unitGrams?.let { count * it } ?: item.grams), "count" to JsonPrimitive(count), show)

    fun grams(meal: Meal, item: Item, grams: Double, show: (Meal) -> Unit) =
        send(meal, item, Draft(drafts[item.id]?.count ?: item.count, grams), "grams" to JsonPrimitive(grams), show)

    private fun send(meal: Meal, item: Item, draft: Draft, change: Pair<String, JsonPrimitive>, show: (Meal) -> Unit) {
        drafts[item.id] = draft
        val before = waiting[item.id]?.takeIf { !it.going }
        before?.job?.cancel()
        val now = Waiting((before?.body ?: emptyMap()) + change)
        waiting[item.id] = now
        now.job = model.viewModelScope.launch {
            delay(400)
            now.going = true
            withContext(NonCancellable) { one.withLock { go(meal, item, now, show) } }
        }
    }

    private suspend fun go(meal: Meal, item: Item, now: Waiting, show: (Meal) -> Unit) {
        try {
            val done = (model.app.api() ?: return).correct(meal.id, item.id, JsonObject(now.body))
            show(done.value.meal)
            model.app.book.put(done.value.meal)
            learned(done.value.learned, done.change)
            model.viewModelScope.launch { model.refresh() }
        } catch (e: IOException) {
            // The server's own sentence when it has one; the old number comes back below.
            if (e is ApiError && e.status in 400..499 && !e.signedOut) model.say(e.message.orEmpty()) else {
                model.failed(e)
                model.say("Couldn't save that. Try again.")
            }
        } finally {
            if (waiting[item.id] === now) {
                waiting.remove(item.id)
                drafts.remove(item.id)
            }
        }
    }

    private fun learned(l: Learned?, change: Long?) {
        if (l == null) return model.say("Changed.", *model.undo(change).toTypedArray())
        val name = l.portion.name.lowercase()
        val text = if (l.was == null) "From now on your $name is ${Words.num(l.portion.grams)} g." else "Your $name is now ${Words.num(l.portion.grams)} g, was ${Words.num(l.was)} g."
        val once = if (l.changeId == null) emptyList() else listOf("Just this time" to { model.direct { it.undo(l.changeId) } })
        model.say(text, *(once + model.undo(change)).toTypedArray())
    }
}

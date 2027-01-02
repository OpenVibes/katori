package com.openvibes.katori.data

import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.json.put
import java.io.File
import java.io.IOException

/** Sends what waits, oldest first, then fetches a new copy. */
class Sync(
    private val book: Book, private val api: () -> Api?, private val shrink: (File) -> Unit, private val after: suspend () -> Unit,
    /** Whether this account may write. Without it, what waits stays on the phone until it may again. */
    private val writes: () -> Boolean = { true },
) {
    private val one = Mutex()

    @Throws(IOException::class)
    suspend fun run() = one.withLock {
        val api = api() ?: return@withLock
        book.load()
        val watch = mutableSetOf<Long>()
        try {
            if (writes()) for (op in book.ops.filter { !it.held && it.refused == null && (!it.sent || it.cancelled) }) send(api, op.id, watch)
        } finally {
            if (watch.isNotEmpty()) book.watch(book.watched + watch)
        }
        val included = book.ops.filter { it.sent }.map { it.id }.toSet()
        val got = api.bundle(book.tag)
        when {
            got == null -> { book.fresh(); included.forEach(book::drop) }
            // Another database answers at this address: what is kept here isn't its, and the other way round.
            book.base.instance.isNotEmpty() && got.first.instance != book.base.instance -> throw ApiError(401, "This is another server now. Sign in again.")
            else -> book.replace(got.first, got.second, included)
        }
        after()
    }

    private suspend fun send(api: Api, id: String, watch: MutableSet<Long>) {
        // Read again: it may have been undone while the one before was on its way.
        var op = book.find(id) ?: return
        try {
            if (op.kind == Op.CONFIRM) return confirm(api, op)
            if (op.cancelled && !op.tried) return book.drop(id)
            if (!op.sent) {
                val photo = book.photo(op)
                if (photo != null) {
                    if (!photo.exists()) return book.update(id) { it.copy(refused = "The photo is gone from this phone.") }
                    if (!op.tried) shrink(photo)
                }
                book.update(id) { it.copy(tried = true) }
                val sent = api.send(op, photo)
                book.update(id) { it.copy(sent = true, meal = sent.id) }
                sent.meal?.photo?.let { book.adopt(op, it.id) }
                op = book.find(id) ?: return
                if (!op.cancelled && sent.meal?.let { it.analysing || it.failed } == true) watch += sent.id
            }
            if (op.cancelled) {
                api.remove(op.kind, op.meal)
                book.drop(id)
            }
        } catch (e: ApiError) {
            when {
                // 403 is about the account, not about this one: it is kept, not marked as refused.
                e.offline || e.signedOut || e.status == 429 || e.status == 403 -> {
                    if ((e.offline && !e.reached || e.status == 403) && !op.tried) book.update(id) { it.copy(tried = false) }
                    throw e
                }
                // The server is unwell with this one; the others may still get through.
                e.passing -> Unit
                op.cancelled || op.kind == Op.CONFIRM || e.code == "deleted" -> book.drop(id)
                else -> book.update(id) { it.copy(refused = e.message) }
            }
        }
    }

    /** "Looks right" was for the numbers the person saw. If they changed since, it doesn't count for the new ones. */
    private suspend fun confirm(api: Api, op: Op) {
        val now = api.meal(op.meal)
        if (now.estimate && now.updatedAt == op.seen && now.items.isNotEmpty()) api.setMeal(op.meal) { put("confirmed", true) }
        book.update(op.id) { it.copy(sent = true) }
    }
}

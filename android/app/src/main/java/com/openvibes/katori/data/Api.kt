package com.openvibes.katori.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonObjectBuilder
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.put
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.File
import java.io.IOException
import java.net.URLEncoder
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.coroutines.resume

/** [status] 0 means no answer; then [reached] says whether the request may have arrived all the same. */
class ApiError(val status: Int, message: String, val code: String? = null, val reached: Boolean = true) : IOException(message) {
    val signedOut get() = status == 401
    val offline get() = status == 0

    /** Worth trying again later: no answer, signed out, too busy, or the server is unwell. */
    val passing get() = status in setOf(-1, 0, 401, 408, 429) || status >= 500
}

const val UNREACHABLE = "Can't reach your server. Is Tailscale on?"

/** What a change answered, and the number that undoes it. */
class Done<T>(val value: T, val change: Long?)

/** Katori's REST API (`/api/v1`). Every call uses the network on Dispatchers.IO. */
class Api(val base: String, private val token: String?, client: OkHttpClient = shared) {
    private val plain = client
    private val slow = client.newBuilder().writeTimeout(60, TimeUnit.SECONDS).readTimeout(90, TimeUnit.SECONDS).callTimeout(180, TimeUnit.SECONDS).build()

    /** The server sends a line every 25 s; silence for longer means the connection is gone. */
    private val stream = client.newBuilder().readTimeout(60, TimeUnit.SECONDS).callTimeout(0, TimeUnit.SECONDS).build()

    // ---- account
    suspend fun health(): Health = get("/health")
    suspend fun authState(): AuthState = get("/auth/state")
    suspend fun login(email: String, password: String, device: String): Session =
        post<Session>("/auth/login") { put("email", email); put("password", password); put("client", "phone"); put("device", device) }.value
    suspend fun register(name: String, email: String, password: String, device: String): Session =
        post<Session>("/auth/register") { put("name", name); put("email", email); put("password", password); put("client", "phone"); put("device", device) }.value
    /** The session after single sign-on in the browser (see [Sso]). */
    suspend fun finish(code: String, verifier: String, device: String): Session =
        post<Session>("/auth/sso/finish") { put("code", code); put("verifier", verifier); put("device", device) }.value
    suspend fun me(): Me = get("/auth/me")
    suspend fun logout() { post<JsonObject>("/auth/logout") }
    suspend fun logoutAll() { post<JsonObject>("/auth/logout-all") }
    suspend fun rename(name: String) { patch<JsonObject>("/auth/me") { put("name", name) } }
    suspend fun password(current: String, new: String): String =
        (post<JsonObject>("/auth/password") { put("current", current); put("new", new) }.value["token"] as? JsonPrimitive)?.contentOrNull.orEmpty()

    // ---- the phone's copy
    /** Null when nothing changed since [tag]. */
    suspend fun bundle(tag: String?): Pair<Bundle, String>? {
        val a = fetch(request("GET", "/bundle", null).newBuilder().apply { if (!tag.isNullOrEmpty()) header("If-None-Match", tag) }.build(), plain)
        return if (a.code == 304) null else parse<Bundle>(a.text) to a.tag
    }

    /** Sends one thing made on the phone. Sending it twice does no harm: `client_id` is in the body. */
    suspend fun send(op: Op, photo: File?): Sent = when (op.kind) {
        Op.WATER -> Sent(send<Drink>("POST", "/water", json(op.body)).value.id)
        Op.WEIGHT -> Sent(send<Weight>("POST", "/weights", json(op.body)).value.id)
        else -> {
            val body = if (photo == null) json(op.body) else MultipartBody.Builder().setType(MultipartBody.FORM).apply {
                op.body.forEach { (k, v) -> addFormDataPart(k, (v as? JsonPrimitive)?.content ?: v.toString()) }
                addFormDataPart("photo", "plate.jpg", photo.asRequestBody(JPEG))
            }.build()
            val m = send<Meal>("POST", "/meals", body, slow).value
            Sent(m.id, m)
        }
    }

    suspend fun remove(kind: String, id: Long) {
        delete<JsonObject>(when (kind) { Op.WATER -> "/water/$id"; Op.WEIGHT -> "/weights/$id"; else -> "/meals/$id" })
    }

    // ---- meals
    suspend fun meal(id: Long, wait: Int = 0): Meal = parse(fetch(request("GET", "/meals/$id" + if (wait > 0) "?wait=$wait" else "", null), slow).text)
    suspend fun setMeal(id: Long, body: JsonObjectBuilder.() -> Unit): Done<Meal> = patch("/meals/$id", body)
    suspend fun deleteMeal(id: Long): Done<JsonObject> = delete("/meals/$id")
    suspend fun deleteForever(id: Long) { delete<JsonObject>("/meals/$id?forever=1") }
    suspend fun restore(id: Long): Done<Meal> = post("/meals/$id/restore")
    suspend fun analyse(id: Long, path: String?): Done<Meal> = post("/meals/$id/analyse") { if (path != null) put("path", path) }
    suspend fun addItem(meal: Long, food: String, u: Usual): Done<Meal> = post("/meals/$meal/items") { amount(food, u) }
    suspend fun correct(meal: Long, item: Long, body: JsonObject): Done<Corrected> = send("PATCH", "/meals/$meal/items/$item", json(body))
    suspend fun deleteItem(meal: Long, item: Long): Done<Meal> = delete("/meals/$meal/items/$item")
    suspend fun undo(change: Long) { post<JsonObject>("/changes/$change/undo") }
    suspend fun dismiss(suggestion: Long): Done<JsonObject> = delete("/suggestions/$suggestion")

    // ---- days and foods
    suspend fun day(date: String): Day = get("/day?date=$date")
    suspend fun range(from: String, to: String): String = text("/range?from=$from&to=$to")
    suspend fun foods(q: String, limit: Int = 12): List<Food> = get<Foods>("/foods?limit=$limit&q=${enc(q)}").foods
    suspend fun myFoods(): String = text("/foods?kind=mine&limit=50")
    suspend fun portions(): String = text("/portions")
    suspend fun food(id: String): Food = get("/foods/${enc(id)}")
    suspend fun barcode(digits: String): Food = get("/barcode/$digits")
    suspend fun addFood(body: JsonObject, dry: Boolean = false): Done<Food> = send("POST", "/foods" + if (dry) "?dry=1" else "", json(body))
    suspend fun deleteFood(id: String): Done<JsonObject> = delete("/foods/${enc(id)}")
    suspend fun setPortion(food: String, unit: String, grams: Double): Done<Portion> =
        send("PUT", "/portions", json(buildJsonObject { put("food", food); put("unit", unit); put("grams", grams) }))
    suspend fun forgetPortion(id: Long): Done<JsonObject> = delete("/portions/$id")
    suspend fun addFavourite(meal: Long, name: String): Done<Favourite> = post("/favourites") { put("meal_id", meal); put("name", name) }
    suspend fun deleteFavourite(id: Long): Done<JsonObject> = delete("/favourites/$id")

    // ---- profile, settings, history
    suspend fun profile(): String = text("/profile")
    suspend fun setProfile(body: JsonObject, dry: Boolean = false): ProfileAnswer = send<ProfileAnswer>("PATCH", "/profile" + if (dry) "?dry=1" else "", json(body)).value
    suspend fun settings(): Settings = get("/settings")
    suspend fun setSettings(body: JsonObjectBuilder.() -> Unit): Settings = patch<Settings>("/settings", body).value
    suspend fun keys(): List<Key> = get<Keys>("/keys").keys
    suspend fun addKey(name: String, scope: String): NewKey = post<NewKey>("/keys") { put("name", name); put("scope", scope) }.value
    suspend fun revoke(id: Long) { delete<JsonObject>("/keys/$id") }
    suspend fun changes(kinds: String, cursor: String?): Changes =
        get("/changes?limit=30" + (if (kinds.isEmpty()) "" else "&kinds=${enc(kinds)}") + (cursor?.let { "&cursor=${enc(it)}" } ?: ""))
    suspend fun trash(): List<Meal> = get<Meals>("/meals?deleted=1&limit=50").meals

    /** Saves a photo's bytes in [to], in one step, so a broken download never looks like a picture. */
    suspend fun photo(id: Long, size: String, to: File) = withContext(Dispatchers.IO) {
        val part = File(to.path + ".part")
        try {
            plain.newCall(request("GET", "/photos/$id/$size", null)).execute().use { r ->
                if (!r.isSuccessful) throw ApiError(r.code, "The photo can't be loaded.")
                part.outputStream().use { out -> r.body!!.byteStream().copyTo(out) }
            }
            if (!part.renameTo(to)) throw IOException("Couldn't save the photo.")
        } finally {
            part.delete()
        }
    }

    /** Reads `/stream` until the connection ends or the caller is cancelled. [onEvent] gets the type: hello, meal, day, foods, profile or settings. */
    suspend fun events(onEvent: (String) -> Unit) = withContext(Dispatchers.IO) {
        val call = stream.newCall(request("GET", "/stream", null))
        // A blocked read only ends when the call is cancelled, so cancellation has to reach the call.
        val watch = launch(Dispatchers.Default) {
            try {
                awaitCancellation()
            } finally {
                call.cancel()
            }
        }
        try {
            call.execute().use { response ->
                if (!response.isSuccessful) throw ApiError(response.code, "No live updates.")
                val source = response.body?.source() ?: return@use
                while (true) {
                    val line = source.readUtf8Line() ?: break
                    if (!line.startsWith("data:")) continue
                    val type = runCatching { KatoriJson.decodeFromString<JsonObject>(line.removePrefix("data:"))["type"] as? JsonPrimitive }.getOrNull()
                    type?.contentOrNull?.let(onEvent)
                }
            }
        } catch (e: IOException) {
            ensureActive()
            throw e
        } finally {
            watch.cancel()
        }
    }

    // ---- plumbing
    private class Answer(val code: Int, val text: String, val change: Long?, val tag: String)

    private suspend fun text(path: String): String = fetch(request("GET", path, null), plain).text
    private suspend inline fun <reified T> get(path: String): T = parse(text(path))
    private suspend inline fun <reified T> post(path: String, noinline body: JsonObjectBuilder.() -> Unit = {}): Done<T> = send("POST", path, json(buildJsonObject(body)))
    private suspend inline fun <reified T> patch(path: String, noinline body: JsonObjectBuilder.() -> Unit): Done<T> = send("PATCH", path, json(buildJsonObject(body)))
    private suspend inline fun <reified T> delete(path: String): Done<T> = send("DELETE", path, null)

    private suspend inline fun <reified T> send(method: String, path: String, body: RequestBody?, client: OkHttpClient = plain): Done<T> {
        val a = fetch(request(method, path, body), client)
        return Done(parse<T>(a.text), a.change)
    }

    private inline fun <reified T> parse(text: String): T = try {
        KatoriJson.decodeFromString<T>(text)
    } catch (e: SerializationException) {
        throw ApiError(-1, "That server answered with something this app can't read.")
    }

    private fun json(body: JsonObject): RequestBody = body.toString().toRequestBody(JSON)

    private fun request(method: String, path: String, body: RequestBody?): Request {
        val url = "$base/api/v1$path".toHttpUrlOrNull() ?: throw ApiError(0, "That isn't a server address.", reached = false)
        return Request.Builder().url(url).method(method, body).tag(Reached::class.java, Reached())
            .apply { if (token != null) header("Authorization", "Bearer $token") }
            .build()
    }

    private suspend fun fetch(request: Request, client: OkHttpClient): Answer = withContext(Dispatchers.IO) {
        val call = client.newCall(request)
        val answer: Result<Answer> = suspendCancellableCoroutine { waiting ->
            waiting.invokeOnCancellation { call.cancel() }
            waiting.resume(runCatching {
                call.execute().use { Answer(it.code, it.body?.string().orEmpty(), it.header("X-Change-Id")?.toLongOrNull(), it.header("ETag").orEmpty()) }
            })
        }
        val a = answer.getOrElse { throw ApiError(0, UNREACHABLE, reached = request.tag(Reached::class.java)?.yes?.get() ?: true) }
        if (a.code !in 200..299 && a.code != 304) throw problem(a.code, a.text)
        a
    }

    /** Whether a connection to the server was there, so the request may have arrived. */
    private class Reached { val yes = AtomicBoolean(false) }

    companion object {
        private val JSON = "application/json".toMediaType()
        private val JPEG = "image/jpeg".toMediaType()

        val shared: OkHttpClient = OkHttpClient.Builder()
            .connectTimeout(6, TimeUnit.SECONDS).readTimeout(30, TimeUnit.SECONDS).callTimeout(40, TimeUnit.SECONDS)
            .addNetworkInterceptor { chain ->
                chain.request().tag(Reached::class.java)?.yes?.set(true)
                chain.proceed(chain.request())
            }
            .build()

        private fun enc(text: String): String = URLEncoder.encode(text, "UTF-8").replace("+", "%20")

        /** An amount of a food, the way `items` and `/items` take it. */
        fun JsonObjectBuilder.amount(food: String, u: Usual) {
            put("food", food)
            if (u.count != null && u.unit != null && u.unit != "g") { put("count", u.count); put("unit", u.unit) } else put("grams", u.grams)
        }

        fun problem(code: Int, body: String): ApiError {
            val p = runCatching { KatoriJson.decodeFromString<Problem>(body) }.getOrNull()
            val detail = (p?.detail as? JsonPrimitive)?.contentOrNull
            return ApiError(code, detail ?: if (code == 422) "The server couldn't use that." else "The server answered $code.", p?.code)
        }
    }
}

/** What came of sending something: its number on the server, and the meal when it is one. */
class Sent(val id: Long, val meal: Meal? = null)

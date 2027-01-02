package com.openvibes.katori

import android.util.Log
import androidx.work.Configuration
import androidx.work.testing.WorkManagerTestInitHelper
import com.openvibes.katori.data.Api
import com.openvibes.katori.data.Session
import com.openvibes.katori.data.User
import com.openvibes.katori.data.Vault
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.Response
import okhttp3.ResponseBody
import okhttp3.ResponseBody.Companion.asResponseBody
import okhttp3.ResponseBody.Companion.toResponseBody
import okio.Buffer
import okio.Source
import okio.Timeout
import okio.buffer
import java.io.IOException
import java.time.Instant
import java.util.concurrent.atomic.AtomicInteger

/** The real app with the demo's answers instead of a server, a fixed clock, and no Android Keystore. */
class TestApp : KatoriApp() {
    var bundle = Demo.text("bundle.json")
    var offline = false
    val busy = AtomicInteger()
    val asked = java.util.Collections.synchronizedList(mutableListOf<String>())
    /** Answers for some paths, tried before the recorded ones. */
    var special: (Request, String) -> String? = { _, _ -> null }

    override fun vault() = object : Vault {
        override fun lock(plain: String) = plain.reversed()
        override fun unlock(stored: String) = stored.reversed()
    }

    override fun now(): Instant = Demo.now

    override fun onCreate() {
        // WorkManager's test database is never closed; without this every run ends in pages about it.
        Class.forName("dalvik.system.CloseGuard").getMethod("setEnabled", Boolean::class.javaPrimitiveType).invoke(null, false)
        WorkManagerTestInitHelper.initializeTestWorkManager(this, Configuration.Builder().setMinimumLoggingLevel(Log.ERROR).build())
        super.onCreate()
    }

    fun signIn() {
        val owner = "${Demo.bundle().instance}-1"
        store.saveSession("https://my-server.example.ts.net", Session("secret", User(1, "demo@example.com", "Demo")), owner)
        book.open(owner)
        book.load()
    }

    private val client = OkHttpClient.Builder().addInterceptor(Interceptor { chain ->
        val r = chain.request()
        val path = r.url.encodedPath.removePrefix("/api/v1")
        if (offline) throw IOException("no network")
        if (path == "/stream") return@Interceptor answer(r, 200, Stream { chain.call().isCanceled() }.buffer().asResponseBody())
        busy.incrementAndGet()
        try {
            asked += "${r.method} $path"
            reply(r, path)
        } finally {
            busy.decrementAndGet()
        }
    }).build()

    override fun api(): Api? = if (store.signedIn) Api(store.server, "secret", client) else null
    override fun guest(server: String, token: String?): Api = Api(server, token, client)

    /** Paths the server turns away: the status and its sentence. */
    var refuse: (String) -> Pair<Int, String>? = { null }

    private fun answer(r: Request, code: Int, body: ResponseBody) = Response.Builder().request(r).protocol(Protocol.HTTP_1_1).code(code).message("").body(body).build()
    private fun json(r: Request, text: String) = answer(r, 200, text.toResponseBody("application/json".toMediaType()))

    private fun reply(r: Request, path: String): Response {
        refuse(path)?.let { (code, said) -> return answer(r, code, """{"detail":"$said"}""".toResponseBody("application/json".toMediaType())) }
        special(r, path)?.let { return json(r, it) }
        val q = r.url.queryParameter("q").orEmpty()
        val file = when {
            path == "/bundle" -> return json(r, bundle)
            path.startsWith("/photos/") -> return answer(r, 200, Demo.bytes("photo-${path.split('/')[2].toInt().let { if (it in 5..7) it else it % 3 + 5 }}.jpg").toResponseBody("image/jpeg".toMediaType()))
            path == "/range" -> if (r.url.queryParameter("from")!! > "2026-12-10") "range-week" else "range-month"
            path == "/day" -> "day-old"
            path == "/portions" -> "portions"
            path == "/foods" && r.method == "POST" -> "food-roti"
            path == "/foods" -> when { q.isEmpty() -> "foods-mine"; q.startsWith("d") -> "foods-dal"; else -> "foods-none" }
            path.startsWith("/foods/") -> "food-roti"
            path == "/profile" -> "profile"
            path == "/changes" -> "changes"
            path == "/meals" -> "trash"
            path == "/keys" -> "keys"
            else -> null
        } ?: return answer(r, 404, """{"detail":"Not here."}""".toResponseBody("application/json".toMediaType()))
        return json(r, Demo.text("$file.json"))
    }

    /** Says hello, then nothing until the app hangs up. */
    private class Stream(private val over: () -> Boolean) : Source {
        private var said = false
        override fun read(sink: Buffer, byteCount: Long): Long {
            if (!said) {
                said = true
                val hello = "data: {\"type\":\"hello\"}\n\n"
                sink.writeUtf8(hello)
                return hello.length.toLong()
            }
            while (!over()) Thread.sleep(20)
            throw IOException("closed")
        }
        override fun timeout() = Timeout.NONE
        override fun close() = Unit
    }
}

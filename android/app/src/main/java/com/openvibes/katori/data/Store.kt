package com.openvibes.katori.data

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import androidx.core.content.edit
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Locks and unlocks the session token. */
interface Vault {
    fun lock(plain: String): String
    fun unlock(stored: String): String?
}

/** With a key that never leaves the Android Keystore. */
class KeystoreVault : Vault {
    private fun secretKey(): SecretKey {
        val keys = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (keys.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val make = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        make.init(
            KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build(),
        )
        return make.generateKey()
    }

    override fun lock(plain: String): String {
        val cipher = Cipher.getInstance(TRANSFORM)
        cipher.init(Cipher.ENCRYPT_MODE, secretKey())
        return Base64.encodeToString(cipher.iv + cipher.doFinal(plain.toByteArray()), Base64.NO_WRAP)
    }

    override fun unlock(stored: String): String? = runCatching {
        val raw = Base64.decode(stored, Base64.NO_WRAP)
        val cipher = Cipher.getInstance(TRANSFORM)
        cipher.init(Cipher.DECRYPT_MODE, secretKey(), GCMParameterSpec(128, raw, 0, 12))
        String(cipher.doFinal(raw, 12, raw.size - 12))
    }.getOrNull()

    private companion object {
        const val ALIAS = "katori-session"
        const val TRANSFORM = "AES/GCM/NoPadding"
    }
}

/** What the phone remembers besides the diary itself: the server, the session, and this phone's own switches. */
class Store(context: Context, private val vault: Vault) {
    private val prefs = context.applicationContext.getSharedPreferences("katori", Context.MODE_PRIVATE)

    val server: String get() = prefs.getString("server", "").orEmpty()
    val email: String get() = prefs.getString("email", "").orEmpty()
    val name: String get() = prefs.getString("name", "").orEmpty()

    /** Whose diary is open: the server's `instance_id` and the user's number. */
    val owner: String get() = prefs.getString("owner", "").orEmpty()

    private val heard = MutableStateFlow(prefs.getString("user", null)?.let { runCatching { KatoriJson.decodeFromString<User>(it) }.getOrNull() } ?: User(0))

    /** What this account may use, as last heard. Nothing kept (signed in before the app knew) means everything. */
    val user: StateFlow<User> = heard

    fun saveUser(user: User) {
        prefs.edit { putString("user", KatoriJson.encodeToString(User.serializer(), user)) }
        heard.value = user
    }

    /** The server and the email only, before the browser takes over. */
    fun remember(base: String, who: String) = prefs.edit(commit = true) { putString("server", base); putString("email", who) }

    // Unlocking takes a few milliseconds, and it is asked for often.
    @Volatile private var token: String? = null

    /** The session ended on the server. What the phone keeps stays readable; new meals wait. */
    var expired: Boolean
        get() = prefs.getBoolean("expired", false)
        set(value) = prefs.edit { putBoolean("expired", value) }

    var stayConnected: Boolean
        get() = prefs.getBoolean("stay_connected", false)
        set(value) = prefs.edit { putBoolean("stay_connected", value) }

    var askedNotifications: Boolean
        get() = prefs.getBoolean("asked_notifications", false)
        set(value) = prefs.edit { putBoolean("asked_notifications", value) }

    var askedCamera: Boolean
        get() = prefs.getBoolean("asked_camera", false)
        set(value) = prefs.edit { putBoolean("asked_camera", value) }

    val signedIn: Boolean get() = server.isNotEmpty() && prefs.contains("token")

    fun api(): Api? {
        if (!signedIn) return null
        val secret = token ?: prefs.getString("token", null)?.let(vault::unlock)?.also { token = it }
        return if (secret.isNullOrBlank()) null else Api(server, secret)
    }

    fun saveSession(base: String, session: Session, owner: String) {
        token = session.token
        prefs.edit(commit = true) {
            putString("server", base)
            putString("token", vault.lock(session.token))
            putString("email", session.user.email)
            putString("name", session.user.name)
            putString("owner", owner)
            remove("expired")
        }
        saveUser(session.user)
    }

    /** A new password gives this phone a new session; the old one has ended. */
    fun saveToken(new: String) {
        token = new
        prefs.edit(commit = true) { putString("token", vault.lock(new)) }
    }

    fun saveName(name: String) = prefs.edit { putString("name", name) }

    /** Keeps only the server and the email, to sign in again. */
    fun clearSession() {
        token = null
        prefs.edit(commit = true) {
            remove("token"); remove("owner"); remove("stay_connected"); remove("expired"); remove("user")
        }
        heard.value = User(0)
    }
}

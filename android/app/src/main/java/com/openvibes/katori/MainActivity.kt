package com.openvibes.katori

import android.Manifest
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.core.content.IntentCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import com.openvibes.katori.data.Sso
import com.openvibes.katori.logic.Address
import com.openvibes.katori.ui.KatoriTheme
import com.openvibes.katori.ui.Model
import com.openvibes.katori.ui.Root
import kotlinx.coroutines.launch
import java.io.File
import java.io.IOException

class MainActivity : ComponentActivity() {
    private val model: Model by viewModels()
    private val notifications = registerForActivityResult(ActivityResultContracts.RequestPermission()) { model.look() }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent { KatoriTheme { Root(model, ::allowNotifications) } }
        if (savedInstanceState == null) handle(intent)
        // While the app is open it listens itself; the service does it otherwise, if switched on.
        lifecycleScope.launch { repeatOnLifecycle(Lifecycle.State.STARTED) { model.watch() } }
    }

    override fun onStart() {
        super.onStart()
        model.came()
    }

    override fun onStop() {
        super.onStop()
        if (!isChangingConfigurations) model.went()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handle(intent)
    }

    /** Asked for after the first photo was sent, or from Settings. */
    private fun allowNotifications() {
        val store = model.app.store
        if (Build.VERSION.SDK_INT >= 33 && !store.askedNotifications) notifications.launch(Manifest.permission.POST_NOTIFICATIONS)
        else startActivity(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, packageName))
        store.askedNotifications = true
    }

    private fun handle(intent: Intent) {
        if (Sso.isAnswer(intent)) return model.backFromBrowser(Sso.answer(this, intent))
        val shared = when (intent.action) {
            Intent.ACTION_SEND -> listOfNotNull(IntentCompat.getParcelableExtra(intent, Intent.EXTRA_STREAM, Uri::class.java))
            Intent.ACTION_SEND_MULTIPLE -> IntentCompat.getParcelableArrayListExtra(intent, Intent.EXTRA_STREAM, Uri::class.java).orEmpty()
            else -> emptyList()
        }
        if (shared.isNotEmpty()) return model.bring(shared.take(10))
        if (BuildConfig.DEBUG) debug(intent)
        intent.getStringExtra(OPEN)?.let(model::go)
    }

    /** `adb shell am start -n com.openvibes.katori/.MainActivity --es server … --es email … --es password … --es screen meal:96 --es photo …` */
    private fun debug(intent: Intent) {
        intent.getStringExtra("photo")?.let { model.stand = File(it) }
        val server = intent.getStringExtra("server")?.let(Address::tidy)
        val email = intent.getStringExtra("email")
        val password = intent.getStringExtra("password")
        val screen = intent.getStringExtra("screen")
        lifecycleScope.launch {
            if (server != null && email != null && password != null && !model.signedIn) try {
                model.signIn(server, email, password)
            } catch (e: IOException) {
                model.say(e.message.orEmpty())
            }
            screen?.let(model::go)
        }
    }

    companion object {
        private const val OPEN = "open"

        /** Opens the app at a place; each place has its own address, so one pending intent doesn't replace another. */
        fun intent(context: Context, where: String): Intent = Intent(context, MainActivity::class.java).putExtra(OPEN, where)
            .setData(Uri.parse("katori:open/" + Uri.encode(where))).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_NEW_TASK)
    }
}

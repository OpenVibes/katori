package com.openvibes.katori.ui

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import android.view.HapticFeedbackConstants
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.Op
import com.openvibes.katori.logic.Hero
import com.openvibes.katori.logic.Plates
import com.openvibes.katori.logic.Words

/** The first screen: one big button. Always dark, whatever the rest of the phone looks like. */
@Composable
fun CameraPage(model: Model, b: Bundle, eye: Eye? = null) = KatoriTheme(dark = true) {
    val out by model.app.book.outgoing.collectAsState()
    val held = out.firstOrNull { it.held }
    Box(Modifier.fillMaxSize().background(Color.Black)) {
        if (held != null) SendSheet(model, held, out.count { it.held }) else Finder(model, b, out, eye)
    }
}

@Composable
private fun Finder(model: Model, b: Bundle, out: List<Op>, given: Eye?) {
    val context = LocalContext.current
    val owner = LocalLifecycleOwner.current
    val view = LocalView.current
    val stand = model.stand
    var allowed by remember { mutableStateOf(cameraAllowed(context)) }
    LifecycleResumeEffect(Unit) {
        allowed = cameraAllowed(context)
        onPauseOrDispose {}
    }
    val see = given != null || stand != null || allowed
    val eye = given ?: if (stand != null) rememberEye(stand) { FileEye(stand) } else if (allowed) rememberEye(owner) { CameraEye(context, owner) } else null
    var busy by remember { mutableStateOf(false) }
    val gallery = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri -> if (uri != null) model.bring(listOf(uri)) }

    fun shoot() {
        val e = eye ?: return
        if (busy) return
        busy = true
        view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
        val id = Plates.newId()
        val at = model.app.now()
        val file = model.app.book.newPhoto(id)
        e.shoot(file) { fine ->
            busy = false
            if (fine) model.plate(id, at) else {
                file.delete()
                model.say("The camera didn't answer. Try again.")
            }
        }
    }

    Column(Modifier.fillMaxSize()) {
        Box(Modifier.weight(1f).fillMaxWidth()) {
            if (eye != null) eye.Finder(Modifier.fillMaxSize()) else NoCamera(model)
            Column(Modifier.fillMaxWidth().statusBarsPadding().padding(12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                b.day(model.today().toString())?.let(Hero::line)?.let { Over(it) { model.tab = Tab.Today } }
            }
            val waiting = out.filter { it.kind == Op.MEAL && !it.sent && !it.cancelled }
            if (waiting.isNotEmpty()) Box(Modifier.align(Alignment.BottomCenter).padding(12.dp)) {
                val refused = waiting.count { it.refused != null }
                Over(if (refused > 0) (if (refused == 1) "1 meal wasn't accepted" else "$refused meals weren't accepted") else Words.waitingMeals(waiting.size), Skin.warn) { model.open(Page.Waiting) }
            }
        }
        Column(Modifier.fillMaxWidth().background(Skin.ground)) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
                Side(Icons.Gallery, "Gallery", Modifier.weight(1f)) { gallery.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) }
                Shutter(see && !busy, ::shoot)
                Row(Modifier.weight(1f), horizontalArrangement = Arrangement.SpaceEvenly) {
                    Side(Icons.Keyboard, "Type") { model.type(true) }
                    Side(Icons.Barcode, "Scan") { model.open(Page.Scan) }
                }
            }
            Bar(model)
        }
    }
}

@Composable
private fun Shutter(enabled: Boolean, onClick: () -> Unit) = Box(
    Modifier.size(84.dp).clip(CircleShape).clickable(enabled = enabled, role = Role.Button, onClick = onClick).semantics { contentDescription = "Take a photo" }
        .border(5.dp, if (enabled) Color(0xFFDDE3E2) else Skin.strong, CircleShape).padding(11.dp).background(if (enabled) Skin.beet else Skin.line, CircleShape),
)

@Composable
private fun Side(icon: ImageVector, label: String, modifier: Modifier = Modifier, onClick: () -> Unit) = Column(
    modifier.clip(Corner).clickable(role = Role.Button, onClick = onClick).defaultMinSize(minWidth = 56.dp, minHeight = 56.dp).padding(vertical = 6.dp),
    horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center,
) {
    Icon(icon, null, Modifier.size(24.dp), tint = Skin.text)
    Text(label, style = Type.small, color = Skin.text, maxLines = 1, modifier = Modifier.padding(top = 4.dp))
}

/** A line over the picture, on its own dark ground so it can be read on any plate. */
@Composable
private fun Over(text: String, color: Color = Skin.text, onClick: () -> Unit) = Box(
    Modifier.clip(RoundedCornerShape(24.dp)).clickable(role = Role.Button, onClick = onClick).defaultMinSize(minHeight = 48.dp).padding(vertical = 5.dp), contentAlignment = Alignment.Center,
) { Text(text, style = Type.strong, color = color, textAlign = TextAlign.Center, modifier = Modifier.clip(RoundedCornerShape(19.dp)).background(Color(0xD9131718)).padding(horizontal = 16.dp, vertical = 8.dp)) }

/** Without the permission everything else still works, so there is a way on. */
@Composable
fun NoCamera(model: Model, why: String = "Katori needs the camera to see your plate.") {
    val activity = LocalContext.current as? Activity
    val store = model.app.store
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { store.askedCamera = true }
    Column(Modifier.fillMaxSize().background(Skin.ground).padding(32.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
        Icon(Icons.Camera, null, Modifier.size(36.dp), tint = Skin.quiet)
        Text(why, style = Type.heading, textAlign = TextAlign.Center, modifier = Modifier.padding(top = 16.dp, bottom = 18.dp))
        Btn("Allow camera", { if (activity != null && blocked(activity, store.askedCamera)) settings(activity) else ask.launch(Manifest.permission.CAMERA) }, look = Look.Primary)
        Spacer(Modifier.size(8.dp))
        Btn("Type instead", { model.pages.clear(); model.type(true) })
    }
}

fun cameraAllowed(context: Context) = ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED

/** After two refusals Android doesn't ask any more; then only its settings help. */
private fun blocked(activity: Activity, asked: Boolean) = asked && !activity.shouldShowRequestPermissionRationale(Manifest.permission.CAMERA)
private fun settings(activity: Activity) = activity.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", activity.packageName, null)))

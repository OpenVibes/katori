package com.openvibes.katori.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.openvibes.katori.data.ApiError
import com.openvibes.katori.data.Food
import com.openvibes.katori.logic.Codes
import com.openvibes.katori.logic.Plates
import com.openvibes.katori.logic.Words

/** What is known about the packet in front of the camera. */
private sealed interface Found {
    data object Asking : Found
    data class Packet(val food: Food) : Found
    data object Unknown : Found
    data object NoData : Found
    data object Offline : Found
    data class Trouble(val text: String) : Found
}

/** Reads a packet's barcode on the phone, asks the server what is in it, and adds an amount of it. Offline the digits wait like a photo does. */
@Composable
fun ScanPage(model: Model) = KatoriTheme(dark = true) {
    var code by rememberSaveable { mutableStateOf<String?>(null) }
    var typed by rememberSaveable { mutableStateOf("") }
    var found by remember { mutableStateOf<Found?>(null) }
    var label by rememberSaveable { mutableStateOf(false) }
    val moment = remember { Moment(model) }
    val context = LocalContext.current
    val owner = LocalLifecycleOwner.current
    var allowed by remember { mutableStateOf(cameraAllowed(context)) }
    LifecycleResumeEffect(Unit) {
        allowed = cameraAllowed(context)
        onPauseOrDispose {}
    }
    LaunchedEffect(code) {
        val digits = code
        found = if (digits == null) null else Found.Asking
        if (digits != null) found = try {
            model.app.api()?.barcode(digits)?.let { Found.Packet(it) } ?: Found.Offline
        } catch (e: ApiError) {
            when {
                e.offline || e.signedOut -> Found.Offline
                e.status == 404 -> Found.Unknown
                e.status == 503 -> Found.NoData
                else -> Found.Trouble(e.message.orEmpty())
            }
        }
    }

    Column(Modifier.fillMaxSize().background(Skin.ground).statusBarsPadding().imePadding()) {
        Box(Modifier.padding(horizontal = 8.dp)) { Header("Scan a packet", model::back) }
        Box(Modifier.weight(1f).fillMaxWidth().background(Color.Black), contentAlignment = Alignment.Center) {
            if (allowed) {
                val eye = rememberEye(owner) { CameraEye(context, owner) { if (code == null) code = it } }
                eye.Finder(Modifier.fillMaxSize())
                if (code == null) Box(Modifier.fillMaxWidth(0.8f).height(130.dp).border(2.dp, Color(0xFFDDE3E2), PanelCorner))
            } else NoCamera(model, "Katori needs the camera to read the barcode.")
        }
        Column(Modifier.fillMaxWidth().navigationBarsPadding().padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            val digits = code
            if (digits == null) {
                Field(typed, { typed = it.filter(Char::isDigit).take(14) }, "Or type the digits under the barcode", hint = "8 to 14 digits", keyboard = KeyboardType.Number, action = ImeAction.Search, onDone = { code = Codes.typed(typed) },
                    trailing = { IconBtn(Icons.Send, "Look up", { code = Codes.typed(typed) }, enabled = Codes.typed(typed) != null) })
            } else when (val f = found) {
                null, Found.Asking -> Text("Looking up $digits…", style = Type.body, color = Skin.quiet)
                is Found.Packet -> Packet(model, f.food, digits, moment)
                Found.Unknown -> {
                    Text("This packet isn't in Open Food Facts.", style = Type.strong)
                    Btn("Add it from the label", { label = true }, Modifier.fillMaxWidth(), Look.Primary)
                    Btn("Take a photo instead", model::home, Modifier.fillMaxWidth())
                }
                Found.NoData, Found.Offline -> {
                    Text(if (f == Found.NoData) "Couldn't reach Open Food Facts. Try again later." else "Your server can't be reached. The packet is looked up when it can.", style = Type.strong)
                    Later(model, digits, moment)
                }
                is Found.Trouble -> Text(f.text, style = Type.body, color = Skin.bad)
            }
            if (digits != null) Btn("Scan another", { code = null; typed = "" }, Modifier.fillMaxWidth(), Look.Quiet)
        }
    }
    if (label) FoodForm(model, code = code.orEmpty(), onClose = { label = false }) { food ->
        label = false
        found = Found.Packet(food)
    }
}

@Composable
private fun Packet(model: Model, food: Food, digits: String, moment: Moment) {
    var amount by rememberSaveable(digits) { mutableStateOf(food.servingG?.let(Words::num).orEmpty()) }
    var error by remember { mutableStateOf("") }
    Text(food.name, style = Type.heading)
    Hint("per 100 g: " + Words.kcal(food.per100["kcal"]) + ", " + Words.protein(food.per100["protein_g"]))
    MomentButton(model, moment)
    Field(amount, { amount = it; error = "" }, "How much", unit = "g", keyboard = KeyboardType.Decimal, action = ImeAction.Done)
    if (error.isNotEmpty()) Text(error, style = Type.body, color = Skin.bad)
    Btn("Add", {
        val grams = amount.number()
        if (grams == null || grams !in 1.0..5000.0) error = "How many grams? From 1 to 5000."
        else {
            model.make(Plates.packet(digits, food.name, grams, moment.instant, model.zone, moment.meal))
            model.home()
        }
    }, Modifier.fillMaxWidth(), Look.Primary)
}

@Composable
private fun Later(model: Model, digits: String, moment: Moment) {
    var amount by rememberSaveable(digits) { mutableStateOf("") }
    Field(amount, { amount = it }, "How much, if you know it", unit = "g", keyboard = KeyboardType.Decimal, action = ImeAction.Done)
    Btn("Save for later", {
        model.make(Plates.packet(digits, "Packet $digits", amount.number()?.takeIf { it in 1.0..5000.0 }, moment.instant, model.zone, moment.meal))
        model.home()
    }, Modifier.fillMaxWidth(), Look.Primary)
}

package com.openvibes.katori.ui

import android.graphics.Bitmap
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.Op
import com.openvibes.katori.data.Pictures
import com.openvibes.katori.logic.Plates
import com.openvibes.katori.logic.Times
import com.openvibes.katori.logic.Words
import com.openvibes.katori.logic.text
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

/** The photo just taken. It is saved already; this only adds words, or takes it back. Leaving the app sends it as it is. */
@Composable
fun SendSheet(model: Model, op: Op, inLine: Int) {
    var words by rememberSaveable(op.id) { mutableStateOf(op.text("words")) }
    var picking by rememberSaveable(op.id) { mutableStateOf(false) }
    var picture by remember(op.id) { mutableStateOf<Bitmap?>(null) }
    val zone = model.zone
    val book = model.app.book
    LaunchedEffect(op.id) { picture = withContext(Dispatchers.IO) { book.photo(op)?.let { Pictures.read(it, 1400) } } }
    // Words are in the outbox a moment after they were typed, so they go along if the phone is put away.
    fun keep() {
        if (words != book.find(op.id)?.text("words")) book.update(op.id) { if (it.held) Plates.edit(it, words = words, zone = zone) else it }
    }
    LaunchedEffect(words) {
        delay(250)
        keep()
    }
    LifecycleEventEffect(Lifecycle.Event.ON_PAUSE) { keep() }
    val retake = { book.drop(op.id) }
    BackHandler(onBack = retake)

    fun send() {
        book.update(op.id) { Plates.edit(it, words = words, zone = zone) }
        model.sendPlate(op)
    }

    Column(Modifier.fillMaxSize().imePadding()) {
        Shown(picture, "The photo you took", Modifier.weight(1f).fillMaxWidth())
        Column(
            Modifier.fillMaxWidth().background(Skin.ground).clip(RoundedCornerShape(topStart = 16.dp, topEnd = 16.dp)).navigationBarsPadding().padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Btn("${Words.slot(op.text("slot"))} · ${whenText(model, op)}", { picking = true }, icon = Icons.Down)
                if (inLine > 1) Hint("${inLine - 1} more after this", Modifier.padding(start = 12.dp))
            }
            Field(words, { words = it.take(500) }, "Anything to add?", hint = "2 roti, dal, less oil", action = ImeAction.Send, onDone = ::send)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Btn("Retake", { retake() }, Modifier.weight(1f))
                Btn("Send", ::send, Modifier.weight(2f), Look.Primary)
            }
            Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) { Hint("Or put the phone away: it goes by itself.") }
        }
    }
    if (picking) Times.wall(op.at, zone)?.let { at ->
        WhenSheet(op.text("slot"), at, model.now(), { picking = false }) { slot, new ->
            book.update(op.id) { Plates.edit(it, words = words, at = new.atZone(zone).toInstant(), slot = slot, zone = zone) }
        }
    }
}

private fun whenText(model: Model, op: Op): String {
    val at = Times.wall(op.at, model.zone) ?: return ""
    val clock = Times.clock(at.toLocalTime())
    return if (at.toLocalDate() == model.today()) clock else "${Times.dayName(at.toLocalDate(), model.today())}, $clock"
}

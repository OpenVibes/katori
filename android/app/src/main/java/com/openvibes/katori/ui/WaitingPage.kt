package com.openvibes.katori.ui

import android.graphics.Bitmap
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.Op
import com.openvibes.katori.data.Pictures
import com.openvibes.katori.logic.Times
import com.openvibes.katori.logic.Words
import com.openvibes.katori.logic.text
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/** Everything that hasn't reached the server, and why. */
@Composable
fun WaitingPage(model: Model) {
    val all by model.app.book.outgoing.collectAsState()
    val out = all.filter { !it.held && !it.sent && !it.cancelled && it.kind != Op.CONFIRM }
    var asking by remember { mutableStateOf<Op?>(null) }
    LaunchedEffect(Unit) { model.app.notifier.cancelRefused() }
    PageList {
        item { Header("Waiting to send", model::back) }
        item { StateLine(model) }
        if (out.isEmpty()) item { Panel { Text("Nothing waits. Everything is on your server.", style = Type.body, color = Skin.quiet) } }
        else if (model.writes) item { Btn("Send now", { model.app.send() }, Modifier.fillMaxWidth(), Look.Primary) }
        else item { Panel { Text("Writing in the diary isn't switched on for your account. These stay on the phone.", style = Type.body, color = Skin.quiet) } }
        items(out, key = { it.id }) { op ->
            Panel(gap = 8.dp, inset = 12.dp) {
                Row {
                    if (op.photo != null) OutPhoto(model, op, Modifier.padding(end = 12.dp).size(76.dp).clip(Corner))
                    Column(Modifier.weight(1f)) {
                        val at = Times.wall(op.at, model.zone)
                        val day = at?.let { Times.dayName(it.toLocalDate(), model.today()) + ", " + Times.clock(it.toLocalTime()) }.orEmpty()
                        Text(if (op.kind == Op.MEAL) Words.slot(op.text("slot")) else op.title, style = Type.strong)
                        Hint(day)
                        val words = op.text("words").ifEmpty { if (op.photo == null && op.kind == Op.MEAL) op.title else "" }
                        if (words.isNotEmpty()) Text(words, style = Type.body)
                        if (op.refused != null) Text(op.refused, style = Type.body, color = Skin.bad, modifier = Modifier.padding(top = 4.dp))
                    }
                }
                Buttons {
                    if (op.refused != null && model.writes) Btn("Try again", { model.app.book.update(op.id) { it.copy(refused = null) }; model.app.send() }, look = Look.Primary)
                    Btn("Delete", { asking = op }, look = Look.Danger)
                }
            }
        }
    }
    asking?.let { op ->
        Confirm("Delete this one?", if (op.photo != null) "The photo is only on this phone. It will be gone." else "It was never sent. It will be gone.", "Delete", danger = true, onClose = { asking = null }) { model.take(op.id) }
    }
}

/** A photo that is still in the outbox. */
@Composable
fun OutPhoto(model: Model, op: Op, modifier: Modifier) {
    var picture by remember(op.id) { mutableStateOf<Bitmap?>(null) }
    LaunchedEffect(op.id) { picture = withContext(Dispatchers.IO) { model.app.book.photo(op)?.let { Pictures.read(it, 900) } } }
    Shown(picture, "Your photo", modifier)
}

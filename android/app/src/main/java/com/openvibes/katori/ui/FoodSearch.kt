package com.openvibes.katori.ui

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.ImeAction
import com.openvibes.katori.data.Food
import com.openvibes.katori.logic.Words
import kotlinx.coroutines.delay
import java.io.IOException

/** Asks the server's food tables 0.2 s after the last letter. The first answer comes for no letters at all: what is eaten most. */
class Search {
    var foods by mutableStateOf<List<Food>?>(null)
    var error by mutableStateOf("")
}

@Composable
fun rememberSearch(model: Model, words: String): Search {
    val s = remember { Search() }
    LaunchedEffect(words) {
        if (s.foods != null) delay(200)
        try {
            s.foods = model.app.api()?.foods(words.trim(), 20).orEmpty()
            s.error = ""
        } catch (e: IOException) {
            s.error = e.message.orEmpty()
        }
    }
    return s
}

@Composable
fun FoodSearch(model: Model, title: String, start: String, onClose: () -> Unit, onPick: (Food) -> Unit) {
    var words by rememberSaveable { mutableStateOf(start) }
    var making by remember { mutableStateOf(false) }
    val s = rememberSearch(model, words)
    Sheet(title, onClose) {
        Field(words, { words = it }, "Search foods", hint = "Search foods", showLabel = false, icon = Icons.Search, action = ImeAction.Search)
        if (s.error.isNotEmpty()) Text(s.error, style = Type.body, color = Skin.bad)
        Column {
            s.foods.orEmpty().forEachIndexed { i, f ->
                if (i > 0) Line()
                Entry(f.name, Words.usual(f.tap), value = Words.hint(f, f.tap.grams).replace(" · ", "\n"), onClick = { onPick(f) })
            }
        }
        if (s.foods?.isEmpty() == true) {
            Text("No food called '${words.trim()}'.", style = Type.body, color = Skin.quiet)
            Btn("Make it a food", { making = true }, Modifier.fillMaxWidth())
        }
    }
    if (making) FoodForm(model, name = words.trim(), onClose = { making = false }) { making = false; onPick(it) }
}

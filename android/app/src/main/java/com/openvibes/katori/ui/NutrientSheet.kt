package com.openvibes.katori.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.Meal
import com.openvibes.katori.data.Nutrients
import com.openvibes.katori.data.Target
import com.openvibes.katori.logic.Times
import com.openvibes.katori.logic.Words
import java.time.ZoneId

/** All 12 nutrients: how much, of what target, and from which meals. */
@Composable
fun NutrientSheet(
    title: String, totals: Nutrients, unknown: Map<String, Int>, targets: List<Target> = emptyList(), meals: List<Meal> = emptyList(), zone: ZoneId? = null, onClose: () -> Unit,
) = Sheet(title, onClose) {
    Column {
        Words.nutrients.forEachIndexed { i, n ->
            if (i > 0) Line()
            val v = totals[n.key]
            val missing = unknown[n.key] ?: 0
            val t = targets.firstOrNull { it.nutrient == n.key }
            Column(Modifier.fillMaxWidth().padding(vertical = 10.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Row {
                    Column(Modifier.weight(1f)) {
                        Text(n.label, style = Type.strong)
                        if (t != null) Hint((if (t.limit) "limit " else "target ") + Words.amount(n.key, t.value))
                    }
                    Column(horizontalAlignment = Alignment.End) {
                        Text(Words.known(n.key, v, missing), style = Type.strong, textAlign = TextAlign.End)
                        when {
                            missing > 0 && meals.isNotEmpty() -> Hint("unknown in ${Words.foods(missing)}")
                            t != null && v != null && v > t.value -> Hint(Words.amount(n.key, v - t.value) + if (t.limit) " over the limit" else " over", color = if (t.limit) Skin.warn else Skin.quiet)
                        }
                    }
                }
                if (zone != null) meals.filter { (it.totals[n.key] ?: 0.0) > 0 || (it.unknown[n.key] ?: 0) > 0 }.forEach { m ->
                    Row(Modifier.fillMaxWidth()) {
                        Hint("${Words.slot(m.slot)} · ${Times.clock(m.eatenAt, zone)}  ${m.title}", Modifier.weight(1f))
                        Hint(Words.known(n.key, m.totals[n.key], m.unknown[n.key] ?: 0), Modifier.padding(start = 10.dp))
                    }
                }
            }
        }
    }
}

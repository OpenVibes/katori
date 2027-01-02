@file:OptIn(ExperimentalLayoutApi::class)

package com.openvibes.katori.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

enum class Look { Plain, Primary, Quiet, Danger }

val Corner = RoundedCornerShape(8.dp)
val PanelCorner = RoundedCornerShape(10.dp)
val PhotoCorner = RoundedCornerShape(12.dp)

/** 48 dp to hit, 44 dp to see. */
@OptIn(androidx.compose.foundation.ExperimentalFoundationApi::class)
@Composable
fun Btn(
    text: String, onClick: () -> Unit, modifier: Modifier = Modifier, look: Look = Look.Plain, enabled: Boolean = true, icon: ImageVector? = null,
    onHold: (() -> Unit)? = null, holdLabel: String? = null, edge: Dp = 14.dp,
) {
    val ink = when (look) { Look.Primary -> Skin.onBeet; Look.Danger -> Skin.bad; Look.Quiet -> Skin.quiet; Look.Plain -> Skin.text }
    val tap = if (onHold == null) Modifier.clickable(enabled = enabled, role = Role.Button, onClick = onClick)
    else Modifier.combinedClickable(enabled = enabled, role = Role.Button, onLongClickLabel = holdLabel, onLongClick = onHold, onClick = onClick)
    // The part that takes the tap is as high as the 48 dp around it; only the inside is drawn.
    Box(modifier.alpha(if (enabled) 1f else 0.45f).clip(Corner).then(tap).defaultMinSize(48.dp, 48.dp).padding(vertical = 2.dp), propagateMinConstraints = true) {
        Row(
            Modifier.defaultMinSize(minHeight = 44.dp).clip(Corner)
                .background(if (look == Look.Primary) Skin.beet else Color.Transparent)
                .then(if (look == Look.Plain || look == Look.Danger) Modifier.border(1.dp, Skin.strong, Corner) else Modifier)
                .padding(horizontal = edge, vertical = 8.dp),
            horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically,
        ) {
            // An arrow down says that a choice opens: it stands behind the words.
            val behind = icon == Icons.Down
            if (icon != null && !behind) {
                Icon(icon, null, Modifier.size(18.dp), tint = ink)
                Spacer(Modifier.width(8.dp))
            }
            Text(text, style = Type.strong, color = ink, textAlign = TextAlign.Center, modifier = Modifier.weight(1f, fill = false))
            if (icon != null && behind) {
                Spacer(Modifier.width(6.dp))
                Icon(icon, null, Modifier.size(18.dp), tint = ink)
            }
        }
    }
}

@Composable
fun IconBtn(icon: ImageVector, label: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true, tint: Color = Skin.text, framed: Boolean = false) {
    Box(
        modifier.size(48.dp).alpha(if (enabled) 1f else 0.35f).clip(Corner).clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .semantics { contentDescription = label }.padding(2.dp)
            .then(if (framed) Modifier.border(1.dp, Skin.line, Corner).background(Skin.panel, Corner) else Modifier),
        contentAlignment = Alignment.Center,
    ) { Icon(icon, null, Modifier.size(21.dp), tint = tint) }
}

/** One of a few. They wrap when the letters are large. */
@Composable
fun <T> Choice(options: List<Pair<T, String>>, value: T?, enabled: Boolean = true, onPick: (T) -> Unit) {
    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        options.forEach { (id, label) ->
            val on = id == value
            Box(
                Modifier.alpha(if (enabled) 1f else 0.45f).clip(Corner).selectable(on, enabled = enabled, role = Role.RadioButton) { onPick(id) }.defaultMinSize(48.dp, 48.dp).padding(vertical = 2.dp),
                propagateMinConstraints = true,
            ) {
                Box(
                    Modifier.defaultMinSize(minHeight = 44.dp).clip(Corner).background(if (on) Skin.beet else Color.Transparent)
                        .then(if (on) Modifier else Modifier.border(1.dp, Skin.strong, Corner)).padding(horizontal = 14.dp, vertical = 8.dp),
                    contentAlignment = Alignment.Center,
                ) { Text(label, style = if (on) Type.strong.copy(fontSize = Type.label.fontSize) else Type.label, color = if (on) Skin.onBeet else Skin.quiet) }
            }
        }
    }
}

@Composable
fun Field(
    value: String, onChange: (String) -> Unit, label: String, modifier: Modifier = Modifier, hint: String? = null, password: Boolean = false,
    keyboard: KeyboardType = KeyboardType.Text, showLabel: Boolean = true, action: ImeAction = ImeAction.Default, enabled: Boolean = true, unit: String? = null,
    icon: ImageVector? = null, trailing: (@Composable () -> Unit)? = null, onDone: (() -> Unit)? = null, shown: Boolean = false,
) {
    Column(modifier) {
        if (showLabel) Text(label, style = Type.label, color = Skin.quiet, modifier = Modifier.padding(bottom = 5.dp))
        val quiet = Skin.quiet
        OutlinedTextField(
            value = value, onValueChange = onChange, modifier = Modifier.fillMaxWidth().semantics { contentDescription = label },
            singleLine = true, textStyle = Type.body, shape = Corner, enabled = enabled,
            placeholder = hint?.let { { Text(it, style = Type.body, color = quiet, maxLines = 1, overflow = TextOverflow.Ellipsis) } },
            suffix = unit?.let { { Text(it, style = Type.body, color = quiet) } },
            leadingIcon = icon?.let { { Icon(it, null, Modifier.size(20.dp), tint = quiet) } },
            trailingIcon = trailing,
            visualTransformation = if (password && !shown) PasswordVisualTransformation() else VisualTransformation.None,
            keyboardOptions = KeyboardOptions(
                keyboardType = if (password) KeyboardType.Password else keyboard, imeAction = action,
                capitalization = if (keyboard == KeyboardType.Text && !password) KeyboardCapitalization.Sentences else KeyboardCapitalization.None,
            ),
            keyboardActions = KeyboardActions(onAny = { onDone?.invoke() ?: defaultKeyboardAction(action) }),
            colors = OutlinedTextFieldDefaults.colors(
                unfocusedBorderColor = Skin.strong, focusedBorderColor = Skin.beet, cursorColor = Skin.beet, disabledBorderColor = Skin.line,
                unfocusedContainerColor = Skin.ground, focusedContainerColor = Skin.ground, disabledContainerColor = Skin.ground,
            ),
        )
    }
}

/** What was typed as a number; a comma counts as a point. */
fun String.number(): Double? = trim().replace(',', '.').toDoubleOrNull()

@Composable
fun Panel(modifier: Modifier = Modifier, gap: Dp = 0.dp, inset: Dp = 16.dp, content: @Composable ColumnScope.() -> Unit) = Column(
    modifier.fillMaxWidth().clip(PanelCorner).background(Skin.panel).border(BorderStroke(1.dp, Skin.line), PanelCorner).padding(inset),
    verticalArrangement = Arrangement.spacedBy(gap), content = content,
)

/** The top of a page: its name, and the way back when it was opened from somewhere. */
@Composable
fun Header(title: String, back: (() -> Unit)? = null, trailing: @Composable RowScope.() -> Unit = {}) {
    Row(Modifier.fillMaxWidth().defaultMinSize(minHeight = 56.dp), verticalAlignment = Alignment.CenterVertically) {
        if (back != null) IconBtn(Icons.Left, "Back", back)
        Text(title, style = Type.title, modifier = Modifier.weight(1f).padding(start = if (back != null) 4.dp else 0.dp, end = 8.dp).semantics { heading() })
        trailing()
    }
}

@Composable
fun Title(text: String, modifier: Modifier = Modifier) = Text(text, style = Type.heading, modifier = modifier.semantics { heading() })

@Composable
fun Hint(text: String, modifier: Modifier = Modifier, color: Color = Skin.quiet) = Text(text, style = Type.small, color = color, modifier = modifier)

@Composable
fun Line(modifier: Modifier = Modifier) = Box(modifier.fillMaxWidth().height(1.dp).background(Skin.line))

/** A list in a panel, with a line between its rows. */
@Composable
fun <T> Rows(items: List<T>, row: @Composable (T) -> Unit) = Panel(inset = 0.dp) {
    items.forEachIndexed { i, item ->
        if (i > 0) Line()
        row(item)
    }
}

/** One row: what it is, what is known about it, and perhaps where it leads. */
@Composable
fun Entry(
    title: String, detail: String? = null, icon: ImageVector? = null, tint: Color = Skin.quiet, value: String? = null, enabled: Boolean = true,
    onClick: (() -> Unit)? = null, trailing: @Composable RowScope.() -> Unit = {},
) {
    Row(
        Modifier.fillMaxWidth().then(if (onClick != null) Modifier.clickable(enabled = enabled, onClick = onClick) else Modifier)
            .alpha(if (enabled) 1f else 0.5f).defaultMinSize(minHeight = 56.dp).padding(horizontal = 16.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (icon != null) {
            Icon(icon, null, Modifier.size(21.dp), tint = tint)
            Spacer(Modifier.width(14.dp))
        }
        Column(Modifier.weight(1f)) {
            Text(title, style = Type.strong)
            if (!detail.isNullOrBlank()) Hint(detail)
        }
        if (value != null) Text(value, style = Type.small, color = Skin.quiet, textAlign = TextAlign.End, modifier = Modifier.padding(start = 12.dp))
        trailing()
    }
}

@Composable
fun Toggle(title: String, detail: String?, on: Boolean, enabled: Boolean = true, onChange: (Boolean) -> Unit) {
    Row(
        Modifier.fillMaxWidth().alpha(if (enabled) 1f else 0.5f).toggleable(on, enabled = enabled, role = Role.Switch, onValueChange = onChange).defaultMinSize(minHeight = 56.dp).padding(horizontal = 16.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f).padding(end = 14.dp)) {
            Text(title, style = Type.strong)
            if (detail != null) Hint(detail)
        }
        Switch(on, null, colors = SwitchDefaults.colors(
            checkedTrackColor = Skin.beet, checkedThumbColor = Skin.onBeet, uncheckedTrackColor = Skin.ground, uncheckedThumbColor = Skin.quiet, uncheckedBorderColor = Skin.strong,
        ))
    }
}

/** Something that can be added with one tap. */
@Composable
fun Chip(text: String, enabled: Boolean = true, onClick: () -> Unit) {
    val round = RoundedCornerShape(22.dp)
    Box(Modifier.alpha(if (enabled) 1f else 0.45f).clip(round).clickable(enabled = enabled, role = Role.Button, onClick = onClick).defaultMinSize(minHeight = 48.dp).padding(vertical = 4.dp), propagateMinConstraints = true) {
        Box(Modifier.defaultMinSize(minHeight = 40.dp).clip(round).border(1.dp, Skin.strong, round).padding(horizontal = 14.dp, vertical = 8.dp), contentAlignment = Alignment.Center) {
            Text(text, style = Type.label, maxLines = 2, overflow = TextOverflow.Ellipsis)
        }
    }
}

/** A grey shape where something will be. */
@Composable
fun Blank(modifier: Modifier) = Box(modifier.clip(Corner).background(Skin.line))

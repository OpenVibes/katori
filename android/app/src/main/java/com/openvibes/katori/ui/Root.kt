package com.openvibes.katori.ui

import androidx.compose.ui.platform.LocalContext
import android.app.Activity
import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.view.WindowCompat
import com.openvibes.katori.data.Op
import com.openvibes.katori.logic.Times
import kotlinx.coroutines.delay

@Composable
fun Root(model: Model, allowNotifications: () -> Unit, eye: Eye? = null) {
    val b by model.book.collectAsState()
    val page = model.pages.lastOrNull()
    val sees = model.me.may("see")
    val camera = model.signedIn && sees && (page == Page.Scan || page == null && model.tab == Tab.Camera)
    val dark = Skin.dark
    val window = (LocalContext.current as? Activity)?.window
    // The camera is always dark, so the clock above it is always light.
    LaunchedEffect(camera, dark) {
        if (window != null) WindowCompat.getInsetsController(window, window.decorView).run {
            isAppearanceLightStatusBars = !camera && !dark
            isAppearanceLightNavigationBars = !camera && !dark
        }
    }
    // Which meal, or the list of today, is in front of the person: no notification for that.
    LaunchedEffect(page, model.tab) {
        model.app.looking = when { page is Page.OfMeal -> page.id; page == null && model.tab == Tab.Today -> 0L; else -> null }
    }
    Box(Modifier.fillMaxSize().background(Skin.ground)) {
        when {
            !model.signedIn -> SignIn(model)
            !sees -> NoAccess(model)
            // The first start asks for facts only an admin can call done.
            b.now.isNotEmpty() && !b.settings.noteSeen && !model.aboutDone && model.writes && model.me.manages -> AboutPage(model, b)
            else -> {
                BackHandler(page != null || model.tab != model.first) { model.back() }
                key(page ?: model.tab) {
                    when (page) {
                        is Page.OfMeal -> MealPage(model, page, b)
                        is Page.OfFood -> FoodPage(model, page.id)
                        Page.Scan -> ScanPage(model)
                        Page.Waiting -> WaitingPage(model)
                        Page.Profile -> ProfilePage(model, b)
                        Page.Settings -> SettingsPage(model, b, allowNotifications)
                        Page.Changes -> ChangesPage(model)
                        Page.Trash -> TrashPage(model)
                        null -> if (model.tab == Tab.Camera) CameraPage(model, b, eye) else Column {
                            Box(Modifier.weight(1f)) {
                                when (model.tab) {
                                    Tab.Today -> TodayPage(model, b)
                                    Tab.Week -> WeekPage(model, b)
                                    Tab.Foods -> FoodsPage(model, b)
                                    else -> YouPage(model, b)
                                }
                            }
                            Bar(model)
                        }
                    }
                }
                if (model.typing) TypeSheet(model, b)
                if (model.offerNotify) Offer(model, allowNotifications)
            }
        }
        Toast(model, Modifier.align(Alignment.BottomCenter).padding(bottom = if (model.signedIn && sees && page == null) 84.dp else 16.dp))
    }
}

/** Every page but the camera: one column that scrolls, with the same edges. */
@Composable
fun PageList(state: LazyListState = rememberLazyListState(), content: LazyListScope.() -> Unit) = LazyColumn(
    Modifier.fillMaxSize().statusBarsPadding(), state, contentPadding = androidx.compose.foundation.layout.PaddingValues(start = 14.dp, end = 14.dp, top = 4.dp, bottom = 28.dp),
    verticalArrangement = Arrangement.spacedBy(12.dp), content = content,
)

/** Today, Week, the camera in the middle, Foods and You. */
@Composable
fun Bar(model: Model, modifier: Modifier = Modifier) {
    Column(modifier.background(Skin.panel)) {
        Line()
        Row(Modifier.fillMaxWidth().navigationBarsPadding(), verticalAlignment = Alignment.CenterVertically) {
            Tab.entries.filter { it != Tab.Camera || model.writes }.forEach { t ->
                val on = t == model.tab
                if (t == Tab.Camera) Box(Modifier.weight(1f), contentAlignment = Alignment.Center) {
                    Box(
                        // On the camera itself only the shutter is a full circle.
                        Modifier.size(54.dp).clip(CircleShape).background(if (on) Skin.raised else Skin.beet).clickable(role = Role.Button) { model.home() }.semantics { contentDescription = "Camera" },
                        contentAlignment = Alignment.Center,
                    ) { Icon(Icons.Camera, null, Modifier.size(25.dp), tint = if (on) Skin.beet else Skin.onBeet) }
                } else Column(
                    Modifier.weight(1f).selectable(on, role = Role.Tab) { model.day = null; model.tab = t }.defaultMinSize(minHeight = 64.dp).padding(vertical = 8.dp),
                    horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center,
                ) {
                    val icon = when (t) { Tab.Today -> Icons.Bowl; Tab.Week -> Icons.Bars; Tab.Foods -> Icons.Food; else -> Icons.Person }
                    Icon(icon, null, Modifier.size(21.dp), tint = if (on) Skin.beet else Skin.quiet)
                    Text(t.label, style = if (on) Type.small.copy(fontWeight = Type.strong.fontWeight) else Type.small, color = if (on) Skin.beet else Skin.quiet, maxLines = 1, modifier = Modifier.padding(top = 3.dp))
                }
            }
        }
    }
}

/** Offline, or signed out by the server. Nothing when all is well. */
@Composable
fun StateLine(model: Model) {
    val reach by model.app.reachable.collectAsState()
    val out by model.app.book.outgoing.collectAsState()
    val waiting = out.count { it.kind == Op.MEAL }
    when {
        model.expired -> Panel(inset = 12.dp) {
            Text(
                when (waiting) { 0 -> "Your server has signed this phone out."; 1 -> "Sign in again to send 1 waiting meal."; else -> "Sign in again to send $waiting waiting meals." },
                style = Type.body,
            )
            Btn("Sign in", model::signInAgain, look = Look.Primary, modifier = Modifier.padding(top = 6.dp))
        }
        !reach -> Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Offline, null, Modifier.size(16.dp), tint = Skin.warn)
            val at = runCatching { java.time.Instant.parse(model.app.book.synced) }.getOrNull()?.let { java.time.LocalDateTime.ofInstant(it, model.zone) }
            Hint(
                "Offline" + (at?.let { " · as of " + (if (it.toLocalDate() == model.today()) "" else Times.dayName(it.toLocalDate(), model.today()) + ", ") + Times.clock(it.toLocalTime()) } ?: ""),
                Modifier.padding(start = 8.dp), Skin.warn,
            )
        }
    }
}

@Composable
private fun Offer(model: Model, allow: () -> Unit) {
    Sheet("When the numbers are there", { model.offerNotify = false }) {
        Text("Katori can tell you in one quiet line, so the phone can stay in your pocket.", style = Type.body, color = Skin.quiet)
        Btn("Allow notifications", { model.offerNotify = false; allow() }, Modifier.fillMaxWidth(), Look.Primary)
        Btn("Not now", { model.offerNotify = false; model.app.store.askedNotifications = true }, Modifier.fillMaxWidth(), Look.Quiet)
    }
}

/** One message at a time, for 6 seconds when it can be undone. */
@Composable
private fun Toast(model: Model, modifier: Modifier) {
    val s = model.said.lastOrNull()
    LaunchedEffect(s) {
        if (s != null) {
            delay(if (s.actions.isNotEmpty()) 6_000 else 4_000)
            model.said.remove(s)
        }
    }
    AnimatedVisibility(s != null, modifier.navigationBarsPadding().padding(horizontal = 12.dp), enter = fadeIn(tween(150)), exit = fadeOut(tween(150))) {
        if (s == null) return@AnimatedVisibility
        val row = s.actions.size < 2
        Column(Modifier.fillMaxWidth().clip(PanelCorner).background(Skin.text).padding(start = 16.dp, end = 4.dp).semantics { liveRegion = LiveRegionMode.Polite }) {
            Row(Modifier.defaultMinSize(minHeight = 52.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(s.text, style = Type.strong, color = Skin.ground, modifier = Modifier.weight(1f).padding(top = 10.dp, bottom = if (row) 10.dp else 0.dp, end = 8.dp))
                if (row) s.actions.forEach { Act(model, s, it) }
            }
            if (!row) Row(Modifier.align(Alignment.End)) { s.actions.forEach { Act(model, s, it) } }
        }
    }
}

@Composable
private fun Act(model: Model, s: Said, action: Pair<String, () -> Unit>) = Box(
    Modifier.clip(Corner).clickable(role = Role.Button) { model.said.remove(s); action.second() }.defaultMinSize(minHeight = 48.dp).padding(horizontal = 12.dp),
    contentAlignment = Alignment.Center,
) { Text(action.first, style = Type.strong, color = if (Skin.dark) Light.beet else Dark.beet, textAlign = TextAlign.Center) }

package com.businessai.insights

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.businessai.insights.ui.AskMetricsScreen
import com.businessai.insights.ui.BreakdownScreen
import com.businessai.insights.ui.DrillScreen
import com.businessai.insights.ui.InsightsTheme
import java.text.DateFormat
import java.util.Date

private sealed class AppRoute {
    data object Home : AppRoute()
    data object Ask : AppRoute()
    data class Breakdown(val ref: MetricPeriodRef) : AppRoute()
    data class Drill(val ref: MetricPeriodRef) : AppRoute()
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            InsightsTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = MaterialTheme.colorScheme.background,
                ) {
                    InsightsAppShell()
                }
            }
        }
    }
}

@Composable
private fun InsightsAppShell() {
    var session by remember { mutableStateOf<AuthSession?>(null) }
    var navStack by remember { mutableStateOf(listOf<AppRoute>(AppRoute.Home)) }
    val route = navStack.lastOrNull() ?: AppRoute.Home

    fun push(next: AppRoute) {
        navStack = navStack + next
    }

    fun pop() {
        if (navStack.size > 1) {
            navStack = navStack.dropLast(1)
        }
    }

    fun resetHome() {
        navStack = listOf(AppRoute.Home)
    }

    if (session == null) {
        DemoLoginScreen(
            onLoggedIn = {
                session = it
                resetHome()
            },
        )
    } else {
        when (val r = route) {
            AppRoute.Home -> KpiHomeScreen(
                session = session!!,
                onSignOut = {
                    session = null
                    resetHome()
                },
                onAskMetrics = { push(AppRoute.Ask) },
                onOpenDrill = { ref -> push(AppRoute.Drill(ref)) },
            )
            AppRoute.Ask -> AskMetricsScreen(
                session = session!!,
                onBack = { pop() },
                onOpenBreakdown = { ref -> push(AppRoute.Breakdown(ref)) },
            )
            is AppRoute.Breakdown -> BreakdownScreen(
                session = session!!,
                ref = r.ref,
                onBack = { pop() },
                onOpenDrill = { ref -> push(AppRoute.Drill(ref)) },
            )
            is AppRoute.Drill -> DrillScreen(
                session = session!!,
                ref = r.ref,
                onBack = { pop() },
            )
        }
    }
}

@Composable
private fun DemoLoginScreen(onLoggedIn: (AuthSession) -> Unit) {
    val context = LocalContext.current
    var email by remember { mutableStateOf(DemoCredentials.EMAIL) }
    var password by remember { mutableStateOf(DemoCredentials.PASSWORD) }
    var error by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(false) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(
            "BI",
            style = MaterialTheme.typography.labelLarge,
            color = MaterialTheme.colorScheme.primary,
        )
        Text("Business Insights", style = MaterialTheme.typography.headlineMedium)
        Text(
            "Verified KPIs · ${platformName()}",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        OutlinedTextField(
            value = email,
            onValueChange = { email = it },
            label = { Text("Email") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
        )
        OutlinedTextField(
            value = password,
            onValueChange = { password = it },
            label = { Text("Password") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
        )
        error?.let {
            Text(it, color = MaterialTheme.colorScheme.error)
        }
        Button(
            onClick = {
                loading = true
                error = null
                InsightsApiClient.runAsync(
                    block = {
                        val api = InsightsApiClient()
                        val live = try {
                            api.login(email, password)
                        } catch (_: Exception) {
                            null
                        }
                        val session = live ?: DemoAuth.offlineSession(email, password)
                        context.mainExecutor.execute {
                            loading = false
                            if (session == null) {
                                error = "Invalid credentials (and API unreachable)"
                            } else {
                                if (live == null) {
                                    error = "API offline — using offline demo session"
                                }
                                onLoggedIn(session)
                            }
                        }
                    },
                    onError = { e ->
                        context.mainExecutor.execute {
                            loading = false
                            error = e.message ?: "Login failed"
                        }
                    },
                )
            },
            enabled = !loading,
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text(if (loading) "Signing in…" else "Enter dashboard")
        }
    }
}

@Composable
private fun KpiHomeScreen(
    session: AuthSession,
    onSignOut: () -> Unit,
    onAskMetrics: () -> Unit,
    onOpenDrill: (MetricPeriodRef) -> Unit,
) {
    val context = LocalContext.current
    val cacheStore = remember { DashboardCacheStore(context) }
    var start by remember { mutableStateOf(ApiConfig.DEFAULT_START) }
    var end by remember { mutableStateOf(ApiConfig.DEFAULT_END) }
    var cache by remember { mutableStateOf(cacheStore.load()) }
    var loading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var offline by remember { mutableStateOf(false) }

    fun refresh() {
        if (DemoAuth.isOfflineToken(session.accessToken)) {
            offline = true
            error = "Offline session — showing cached KPIs only"
            return
        }
        loading = true
        error = null
        InsightsApiClient.runAsync(
            block = {
                val api = InsightsApiClient()
                val next = api.fetchKpis(session.accessToken, start, end)
                cacheStore.save(next)
                context.mainExecutor.execute {
                    cache = next
                    offline = false
                    loading = false
                }
            },
            onError = { e ->
                context.mainExecutor.execute {
                    loading = false
                    offline = true
                    error = e.message ?: "Refresh failed — showing cache if available"
                    if (cache == null) cache = cacheStore.load()
                }
            },
        )
    }

    LaunchedEffect(session.accessToken) {
        refresh()
    }

    val cards = cache?.cards.orEmpty()
    val featured = cards.firstOrNull()
    val rest = if (cards.isEmpty()) emptyList() else cards.drop(1)

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Text("Business Insights", style = MaterialTheme.typography.headlineSmall)
        Text(
            "${session.displayName.ifBlank { session.email }} · ${session.role}",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(
                value = start,
                onValueChange = { start = it },
                label = { Text("From") },
                modifier = Modifier.weight(1f),
                singleLine = true,
            )
            OutlinedTextField(
                value = end,
                onValueChange = { end = it },
                label = { Text("To") },
                modifier = Modifier.weight(1f),
                singleLine = true,
            )
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = onAskMetrics, modifier = Modifier.weight(1f)) {
                Text("Ask metrics")
            }
            TextButton(onClick = { refresh() }, enabled = !loading) {
                Text(if (loading) "Loading…" else "Refresh")
            }
            TextButton(
                onClick = {
                    val text = buildShareText(cache)
                    val intent = Intent(Intent.ACTION_SEND).apply {
                        type = "text/plain"
                        putExtra(Intent.EXTRA_SUBJECT, "Business Insights KPIs")
                        putExtra(Intent.EXTRA_TEXT, text)
                    }
                    context.startActivity(Intent.createChooser(intent, "Share KPIs"))
                },
                enabled = cache != null,
            ) {
                Text("Share")
            }
        }
        cache?.let {
            val freshness = DateFormat.getDateTimeInstance().format(Date(it.fetchedAtEpochMs))
            Text(
                if (offline) "Cached (read-only) · $freshness"
                else "Live · $freshness",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Text(
                "${it.periodStart} → ${it.periodEnd}",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        error?.let {
            Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
        }

        featured?.let { card ->
            Text(
                "Key performance",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            KpiCardView(
                card = card,
                featured = true,
                onClick = {
                    onOpenDrill(
                        MetricPeriodRef(
                            metricCode = card.code,
                            start = start,
                            end = end,
                            unit = card.unit,
                        ),
                    )
                },
            )
        }

        if (rest.isNotEmpty()) {
            Text(
                "All metrics",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            LazyVerticalGrid(
                columns = GridCells.Adaptive(minSize = 150.dp),
                contentPadding = PaddingValues(vertical = 4.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
                modifier = Modifier.weight(1f),
            ) {
                items(rest, key = { it.code }) { card ->
                    KpiCardView(
                        card = card,
                        featured = false,
                        onClick = {
                            onOpenDrill(
                                MetricPeriodRef(
                                    metricCode = card.code,
                                    start = start,
                                    end = end,
                                    unit = card.unit,
                                ),
                            )
                        },
                    )
                }
            }
        } else {
            Column(modifier = Modifier.weight(1f)) {}
        }
        TextButton(onClick = onSignOut) {
            Text("Sign out")
        }
    }
}

@Composable
private fun KpiCardView(card: KpiCard, featured: Boolean, onClick: () -> Unit) {
    val shape = RoundedCornerShape(12.dp)
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(MaterialTheme.colorScheme.surface)
            .border(1.dp, MaterialTheme.colorScheme.outline, shape)
            .clickable(onClick = onClick)
            .padding(if (featured) 16.dp else 12.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Text(
            card.title,
            style = if (featured) MaterialTheme.typography.titleLarge else MaterialTheme.typography.titleMedium,
        )
        Text(
            card.displayValue,
            style = if (featured) MaterialTheme.typography.headlineSmall else MaterialTheme.typography.titleLarge,
            color = MaterialTheme.colorScheme.onSurface,
        )
        Text(
            card.subtitle,
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        if (featured && card.formulaHint.isNotBlank()) {
            Text(
                card.formulaHint,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Text(
            "Tap to drill source rows",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.primary,
        )
    }
}

private fun buildShareText(cache: DashboardCache?): String {
    if (cache == null) return "No KPI cache"
    val lines = mutableListOf(
        "Business Insights KPIs",
        "${cache.periodStart} → ${cache.periodEnd}",
        "Updated: ${DateFormat.getDateTimeInstance().format(Date(cache.fetchedAtEpochMs))}",
        "",
    )
    cache.cards.forEach { card ->
        lines.add("${card.title}: ${card.displayValue}")
    }
    return lines.joinToString("\n")
}

package com.businessai.insights

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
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
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.businessai.insights.ui.InsightsTheme
import java.text.DateFormat
import java.util.Date

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            InsightsTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    InsightsAppShell()
                }
            }
        }
    }
}

@Composable
private fun InsightsAppShell() {
    var session by remember { mutableStateOf<AuthSession?>(null) }

    if (session == null) {
        DemoLoginScreen(onLoggedIn = { session = it })
    } else {
        KpiHomeScreen(
            session = session!!,
            onSignOut = { session = null },
        )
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
        Text("Business Insights", style = MaterialTheme.typography.headlineMedium)
        Text(
            "Demo login against API · ${platformName()}",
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
            Text(if (loading) "Signing in…" else "Sign in")
        }
    }
}

@Composable
private fun KpiHomeScreen(session: AuthSession, onSignOut: () -> Unit) {
    val context = LocalContext.current
    val cacheStore = remember { DashboardCacheStore(context) }
    var start by remember { mutableStateOf(ApiConfig.DEFAULT_START) }
    var end by remember { mutableStateOf(ApiConfig.DEFAULT_END) }
    var cache by remember { mutableStateOf(cacheStore.load()) }
    var loading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var offline by remember { mutableStateOf(false) }

    fun refresh() {
        if (session.accessToken == "offline-demo-token") {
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

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text("KPI overview", style = MaterialTheme.typography.headlineSmall)
        Text(
            "${session.email} · ${session.role}",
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
            Button(onClick = { refresh() }, enabled = !loading) {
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
                if (offline) "Cached (read-only) · last updated $freshness"
                else "Live · last updated $freshness",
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
        LazyVerticalGrid(
            columns = GridCells.Adaptive(minSize = 150.dp),
            contentPadding = PaddingValues(vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            modifier = Modifier.weight(1f),
        ) {
            items(cache?.cards.orEmpty(), key = { it.code }) { card ->
                KpiCardView(card)
            }
        }
        TextButton(onClick = onSignOut) {
            Text("Sign out")
        }
    }
}

@Composable
private fun KpiCardView(card: KpiCard) {
    Card(
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceVariant,
        ),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(card.title, style = MaterialTheme.typography.titleMedium)
            Text(card.displayValue, style = MaterialTheme.typography.headlineSmall)
            Text(card.subtitle, style = MaterialTheme.typography.labelMedium)
            Text(
                card.formulaHint,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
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

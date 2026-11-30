package com.businessai.insights.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.businessai.insights.AuthSession
import com.businessai.insights.DemoAuth
import com.businessai.insights.DrillResult
import com.businessai.insights.InsightsApiClient
import com.businessai.insights.MetricPeriodRef

@Composable
fun DrillScreen(
    session: AuthSession,
    ref: MetricPeriodRef,
    onBack: () -> Unit,
) {
    val context = LocalContext.current
    var page by remember { mutableIntStateOf(1) }
    var loading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var result by remember { mutableStateOf<DrillResult?>(null) }

    fun load(targetPage: Int) {
        if (DemoAuth.isOfflineToken(session.accessToken)) {
            error = "Drill needs a live API session — offline token cannot load source rows"
            result = null
            return
        }
        loading = true
        error = null
        InsightsApiClient.runAsync(
            block = {
                val api = InsightsApiClient()
                val next = api.fetchDrill(
                    token = session.accessToken,
                    metricCode = ref.metricCode,
                    start = ref.start,
                    end = ref.end,
                    page = targetPage,
                    pageSize = 50,
                )
                context.mainExecutor.execute {
                    loading = false
                    page = targetPage
                    result = next
                }
            },
            onError = { e ->
                context.mainExecutor.execute {
                    loading = false
                    error = e.message ?: "Drill failed"
                }
            },
        )
    }

    LaunchedEffect(ref.metricCode, ref.start, ref.end, session.accessToken) {
        load(1)
    }

    val totalPages = result?.let {
        if (it.pageSize <= 0) 1 else ((it.total + it.pageSize - 1) / it.pageSize).coerceAtLeast(1)
    } ?: 1

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text("Drill", style = MaterialTheme.typography.headlineSmall)
        Text(
            "${ref.metricCode} · ${ref.start} → ${ref.end}",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        result?.datasetName?.let {
            Text("Dataset: $it", style = MaterialTheme.typography.labelMedium)
        }
        result?.let {
            Text(
                "${it.total} row(s) · page ${it.page} / $totalPages",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { load(page) }, enabled = !loading) {
                Text(if (loading) "Loading…" else "Refresh")
            }
            TextButton(onClick = onBack) { Text("Back") }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            TextButton(
                onClick = { load(page - 1) },
                enabled = !loading && page > 1,
            ) { Text("Prev") }
            TextButton(
                onClick = { load(page + 1) },
                enabled = !loading && page < totalPages,
            ) { Text("Next") }
        }
        error?.let {
            Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
        }
        LazyColumn(
            contentPadding = PaddingValues(vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier.weight(1f),
        ) {
            items(result?.items.orEmpty(), key = { it.id }) { row ->
                val shape = RoundedCornerShape(12.dp)
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(shape)
                        .background(MaterialTheme.colorScheme.surface)
                        .border(1.dp, MaterialTheme.colorScheme.outline, shape)
                        .padding(12.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                    Text(
                        row.dimensionKey.ifBlank { "(no dimension)" },
                        style = MaterialTheme.typography.titleSmall,
                    )
                    Text(row.periodDate, style = MaterialTheme.typography.labelMedium)
                    Text(
                        row.measuresSummary,
                        style = MaterialTheme.typography.bodySmall,
                    )
                    Text(
                        row.dimensionsSummary,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
        if (!loading && error == null && result?.items.isNullOrEmpty()) {
            Text(
                "No source rows for this metric/period.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

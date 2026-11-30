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
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.businessai.insights.AuthSession
import com.businessai.insights.BreakdownResult
import com.businessai.insights.DemoAuth
import com.businessai.insights.InsightsApiClient
import com.businessai.insights.MetricPeriodRef

@Composable
fun BreakdownScreen(
    session: AuthSession,
    ref: MetricPeriodRef,
    onBack: () -> Unit,
    onOpenDrill: (MetricPeriodRef) -> Unit,
) {
    val context = LocalContext.current
    var loading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var result by remember { mutableStateOf<BreakdownResult?>(null) }

    fun load() {
        if (DemoAuth.isOfflineToken(session.accessToken)) {
            error = "Breakdown needs a live API session — offline token cannot load dimensions"
            result = null
            return
        }
        loading = true
        error = null
        InsightsApiClient.runAsync(
            block = {
                val api = InsightsApiClient()
                val next = api.fetchBreakdown(
                    token = session.accessToken,
                    metricCode = ref.metricCode,
                    start = ref.start,
                    end = ref.end,
                )
                context.mainExecutor.execute {
                    loading = false
                    result = next
                }
            },
            onError = { e ->
                context.mainExecutor.execute {
                    loading = false
                    error = e.message ?: "Breakdown failed"
                }
            },
        )
    }

    LaunchedEffect(ref.metricCode, ref.start, ref.end, session.accessToken) {
        load()
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text("Breakdown", style = MaterialTheme.typography.headlineSmall)
        Text(
            "${ref.metricCode} · ${ref.start} → ${ref.end}",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { load() }, enabled = !loading) {
                Text(if (loading) "Loading…" else "Refresh")
            }
            TextButton(onClick = onBack) { Text("Back") }
        }
        error?.let {
            Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
        }
        Button(
            onClick = { onOpenDrill(ref) },
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text("View source rows")
        }
        LazyColumn(
            contentPadding = PaddingValues(vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier.weight(1f),
        ) {
            items(result?.items.orEmpty(), key = { it.dimension }) { item ->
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
                    Text(item.dimension, style = MaterialTheme.typography.titleMedium)
                    Text(
                        InsightsApiClient.formatValue(item.value, ref.unit),
                        style = MaterialTheme.typography.headlineSmall,
                    )
                    Text(
                        "${item.rowCount} row(s)",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
        if (!loading && error == null && result?.items.isNullOrEmpty()) {
            Text(
                "No dimensional breakdown for this metric/period.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

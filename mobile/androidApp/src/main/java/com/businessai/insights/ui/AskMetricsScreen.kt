package com.businessai.insights.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.businessai.insights.AskMetricsResponse
import com.businessai.insights.AuthSession
import com.businessai.insights.DemoAuth
import com.businessai.insights.InsightsApiClient
import com.businessai.insights.MetricPeriodRef

private val METRIC_HINTS = listOf(
    "",
    "revenue",
    "expenses",
    "gross_margin",
    "receivables",
    "inventory_value",
    "service_completion_rate",
)

@Composable
fun AskMetricsScreen(
    session: AuthSession,
    onBack: () -> Unit,
    onOpenBreakdown: (MetricPeriodRef) -> Unit,
) {
    val context = LocalContext.current
    var question by remember { mutableStateOf("What was our revenue last month?") }
    var metricOverride by remember { mutableStateOf("") }
    var start by remember { mutableStateOf("") }
    var end by remember { mutableStateOf("") }
    var loading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var response by remember { mutableStateOf<AskMetricsResponse?>(null) }

    fun runAsk() {
        if (DemoAuth.isOfflineToken(session.accessToken)) {
            error = "Ask metrics needs a live API session — sign in while the API is reachable"
            response = null
            return
        }
        loading = true
        error = null
        response = null
        InsightsApiClient.runAsync(
            block = {
                val api = InsightsApiClient()
                val next = api.askMetrics(
                    token = session.accessToken,
                    question = question.trim(),
                    metricCode = metricOverride.trim().ifBlank { null },
                    startDate = start.trim().ifBlank { null },
                    endDate = end.trim().ifBlank { null },
                )
                context.mainExecutor.execute {
                    loading = false
                    response = next
                }
            },
            onError = { e ->
                context.mainExecutor.execute {
                    loading = false
                    error = e.message ?: "Ask failed — check API on :8005"
                }
            },
        )
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp)
            .verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Text("Ask metrics", style = MaterialTheme.typography.headlineSmall)
        Text(
            "NL → verified metric + period. No paid LLM. No invented figures.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        OutlinedTextField(
            value = question,
            onValueChange = { question = it },
            label = { Text("Question") },
            modifier = Modifier.fillMaxWidth(),
            minLines = 2,
        )
        OutlinedTextField(
            value = metricOverride,
            onValueChange = { metricOverride = it },
            label = { Text("Metric override (optional)") },
            placeholder = { Text("e.g. revenue") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
            supportingText = {
                Text(
                    "Codes: ${METRIC_HINTS.filter { it.isNotEmpty() }.joinToString()}",
                    style = MaterialTheme.typography.labelSmall,
                )
            },
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(
                value = start,
                onValueChange = { start = it },
                label = { Text("From (optional)") },
                modifier = Modifier.weight(1f),
                singleLine = true,
            )
            OutlinedTextField(
                value = end,
                onValueChange = { end = it },
                label = { Text("To (optional)") },
                modifier = Modifier.weight(1f),
                singleLine = true,
            )
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { runAsk() }, enabled = !loading && question.isNotBlank()) {
                Text(if (loading) "Asking…" else "Ask")
            }
            TextButton(onClick = onBack) { Text("Back") }
        }
        error?.let {
            Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
        }
        response?.let { resp ->
            val result = resp.result
            val shape = RoundedCornerShape(12.dp)
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(shape)
                    .background(MaterialTheme.colorScheme.surface)
                    .border(1.dp, MaterialTheme.colorScheme.outline, shape)
                    .padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    if (result.insufficientData) "Insufficient data" else "Verified answer",
                    style = MaterialTheme.typography.labelLarge,
                    color = if (result.insufficientData) {
                        MaterialTheme.colorScheme.error
                    } else {
                        MaterialTheme.colorScheme.primary
                    },
                )
                Text(result.answer, style = MaterialTheme.typography.bodyMedium)
                result.metric?.let { code ->
                    Text(
                        "Metric: $code",
                        style = MaterialTheme.typography.labelLarge,
                        color = MaterialTheme.colorScheme.primary,
                    )
                }
                result.dateRange?.let { range ->
                    Text(
                        "Period: ${range.start} → ${range.end}",
                        style = MaterialTheme.typography.labelMedium,
                    )
                }
                if (result.facts.isNotEmpty()) {
                    Text("Facts", style = MaterialTheme.typography.titleMedium)
                    result.facts.forEach { fact ->
                        Text("• ${fact.text}", style = MaterialTheme.typography.bodySmall)
                    }
                }
                if (result.hypotheses.isNotEmpty()) {
                    Text("Hypotheses (not certified)", style = MaterialTheme.typography.titleMedium)
                    result.hypotheses.forEach { hyp ->
                        Text(
                            "• ${hyp.text}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
                if (resp.sources.isNotEmpty()) {
                    Text(
                        "Sources: ${resp.sources.joinToString { it.label }}",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                result.provider?.let {
                    Text("Provider: $it", style = MaterialTheme.typography.labelSmall)
                }
            }
            val verifiedMetric = result.metric
            val verifiedRange = result.dateRange
            if (
                !result.insufficientData &&
                verifiedMetric != null &&
                verifiedMetric.isNotBlank() &&
                verifiedRange != null
            ) {
                val unit = result.facts.firstOrNull()?.unit
                    ?: when (verifiedMetric) {
                        "gross_margin", "service_completion_rate" -> "ratio"
                        else -> "currency"
                    }
                Button(
                    onClick = {
                        onOpenBreakdown(
                            MetricPeriodRef(
                                metricCode = verifiedMetric,
                                start = verifiedRange.start,
                                end = verifiedRange.end,
                                unit = unit,
                            ),
                        )
                    },
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text("Open breakdown")
                }
            } else if (result.insufficientData) {
                Text(
                    "Breakdown unavailable until a verified metric + period is retrieved.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

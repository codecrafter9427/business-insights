package com.businessai.insights

/** Shared DTOs for Ask-metrics, breakdown, and drill (M5). */

data class DateRange(
    val start: String,
    val end: String,
)

data class AiSource(
    val type: String,
    val id: String,
    val label: String,
)

data class AskFact(
    val text: String,
    val value: Double? = null,
    val unit: String? = null,
    val rowCount: Int? = null,
)

data class AskHypothesis(
    val text: String,
)

data class AskMetricsResult(
    val answer: String,
    val metric: String?,
    val dateRange: DateRange?,
    val facts: List<AskFact>,
    val hypotheses: List<AskHypothesis>,
    val insufficientData: Boolean,
    val provider: String?,
)

data class AskMetricsResponse(
    val result: AskMetricsResult,
    val explanation: String,
    val sources: List<AiSource>,
    val requiresConfirmation: Boolean,
)

data class BreakdownItem(
    val dimension: String,
    val value: Double,
    val rowCount: Int,
)

data class BreakdownResult(
    val metricCode: String,
    val periodStart: String,
    val periodEnd: String,
    val items: List<BreakdownItem>,
)

data class DrillRow(
    val id: String,
    val periodDate: String,
    val dimensionKey: String,
    val dimensionsSummary: String,
    val measuresSummary: String,
)

data class DrillResult(
    val metricCode: String,
    val datasetName: String?,
    val periodStart: String,
    val periodEnd: String,
    val items: List<DrillRow>,
    val page: Int,
    val pageSize: Int,
    val total: Int,
)

/** Navigation args for breakdown/drill screens. */
data class MetricPeriodRef(
    val metricCode: String,
    val start: String,
    val end: String,
    /** Display unit for breakdown values (from KPI/Ask — not invented). */
    val unit: String = "currency",
)

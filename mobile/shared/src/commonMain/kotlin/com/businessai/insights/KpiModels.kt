package com.businessai.insights

/**
 * Shared KPI models for Android (and future iOS) UI.
 * Values come from the FastAPI `/api/v1/metrics` and `/dashboards` endpoints.
 */
data class KpiCard(
    val code: String,
    val title: String,
    val displayValue: String,
    val subtitle: String,
    val formulaHint: String,
    val unit: String = "currency",
)

data class DashboardCache(
    val periodStart: String,
    val periodEnd: String,
    val fetchedAtEpochMs: Long,
    val cards: List<KpiCard>,
)

data class AuthSession(
    val accessToken: String,
    val email: String,
    val role: String,
    val displayName: String = "",
)

object DemoCredentials {
    const val EMAIL = "demo@insights.example.com"
    const val PASSWORD = "demo"
}

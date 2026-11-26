package com.businessai.insights

/**
 * Shared KPI card models for Android (and future iOS) UI.
 * Values are stubs — real calculations live on the backend.
 */
data class KpiCardStub(
    val id: String,
    val title: String,
    val displayValue: String,
    val subtitle: String,
    val formulaHint: String,
    val comingSoon: Boolean = true,
)

object DemoKpiCatalog {
    val cards: List<KpiCardStub> = listOf(
        KpiCardStub(
            id = "revenue",
            title = "Revenue",
            displayValue = "—",
            subtitle = "Coming Soon",
            formulaHint = "Sum of sales amount in date range",
        ),
        KpiCardStub(
            id = "expenses",
            title = "Expenses",
            displayValue = "—",
            subtitle = "Coming Soon",
            formulaHint = "Sum of expense amount in date range",
        ),
        KpiCardStub(
            id = "gross_margin",
            title = "Gross margin",
            displayValue = "—",
            subtitle = "Requires cost data",
            formulaHint = "(Revenue - COGS) / Revenue when cost data exists",
        ),
        KpiCardStub(
            id = "receivables",
            title = "Receivables",
            displayValue = "—",
            subtitle = "Coming Soon",
            formulaHint = "Outstanding receivable balance",
        ),
        KpiCardStub(
            id = "inventory_value",
            title = "Inventory value",
            displayValue = "—",
            subtitle = "Coming Soon",
            formulaHint = "Qty × cost across locations",
        ),
        KpiCardStub(
            id = "service_completion",
            title = "Service completion",
            displayValue = "—",
            subtitle = "Coming Soon",
            formulaHint = "Completed jobs / scheduled jobs",
        ),
    )
}

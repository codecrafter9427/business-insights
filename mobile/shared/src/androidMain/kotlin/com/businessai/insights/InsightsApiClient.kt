package com.businessai.insights

import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.text.NumberFormat
import java.util.Currency
import java.util.Locale
import kotlin.concurrent.thread

/**
 * Lightweight Android HTTP client against the Business Insights API.
 * Uses java.net only — no paid SDKs. Call from a background thread.
 */
class InsightsApiClient(
    private val baseUrl: String = ApiConfig.DEFAULT_BASE_URL,
) {
    fun login(email: String, password: String): AuthSession {
        val body = JSONObject()
            .put("email", email)
            .put("password", password)
            .toString()
        val json = request("POST", ApiConfig.DEMO_LOGIN, body = body, token = null)
        val user = json.getJSONObject("user")
        return AuthSession(
            accessToken = json.getString("access_token"),
            email = user.optString("email", email),
            role = user.optString("role", "viewer"),
            displayName = user.optString("display_name", ""),
        )
    }

    fun fetchKpis(
        token: String,
        start: String = ApiConfig.DEFAULT_START,
        end: String = ApiConfig.DEFAULT_END,
    ): DashboardCache {
        val path =
            "${ApiConfig.METRICS}?start_date=$start&end_date=$end"
        val json = request("GET", path, token = token)
        val items = json.getJSONArray("items")
        val cards = mutableListOf<KpiCard>()
        for (i in 0 until items.length()) {
            val item = items.getJSONObject(i)
            val unit = item.optString("unit", "currency")
            val value = item.getDouble("value")
            cards.add(
                KpiCard(
                    code = item.getString("code"),
                    title = item.getString("name"),
                    displayValue = formatValue(value, unit),
                    subtitle = "${item.getString("period_start")} → ${item.getString("period_end")}",
                    formulaHint = item.optString("formula", ""),
                    unit = unit,
                ),
            )
        }
        return DashboardCache(
            periodStart = json.optString("period_start", start),
            periodEnd = json.optString("period_end", end),
            fetchedAtEpochMs = System.currentTimeMillis(),
            cards = cards,
        )
    }

    fun askMetrics(
        token: String,
        question: String,
        metricCode: String? = null,
        startDate: String? = null,
        endDate: String? = null,
    ): AskMetricsResponse {
        val options = JSONObject()
        if (!metricCode.isNullOrBlank()) options.put("metric_code", metricCode)
        if (!startDate.isNullOrBlank()) options.put("start_date", startDate)
        if (!endDate.isNullOrBlank()) options.put("end_date", endDate)
        val body = JSONObject()
            .put("input", question)
            .put("context_ids", JSONArray())
            .put("options", options)
            .toString()
        val json = request("POST", ApiConfig.ASK_METRICS, body = body, token = token)
        return parseAskMetrics(json)
    }

    fun fetchBreakdown(
        token: String,
        metricCode: String,
        start: String,
        end: String,
        limit: Int = 10,
    ): BreakdownResult {
        val path =
            "${ApiConfig.metricBreakdown(metricCode)}?start_date=$start&end_date=$end&limit=$limit"
        val json = request("GET", path, token = token)
        val items = mutableListOf<BreakdownItem>()
        val arr = json.getJSONArray("items")
        for (i in 0 until arr.length()) {
            val o = arr.getJSONObject(i)
            items.add(
                BreakdownItem(
                    dimension = o.getString("dimension"),
                    value = o.getDouble("value"),
                    rowCount = o.optInt("row_count", 0),
                ),
            )
        }
        return BreakdownResult(
            metricCode = json.getString("metric_code"),
            periodStart = json.getString("period_start"),
            periodEnd = json.getString("period_end"),
            items = items,
        )
    }

    fun fetchDrill(
        token: String,
        metricCode: String,
        start: String,
        end: String,
        page: Int = 1,
        pageSize: Int = 50,
    ): DrillResult {
        val path =
            "${ApiConfig.metricDrill(metricCode)}?start_date=$start&end_date=$end" +
                "&page=$page&page_size=$pageSize"
        val json = request("GET", path, token = token)
        val items = mutableListOf<DrillRow>()
        val arr = json.getJSONArray("items")
        for (i in 0 until arr.length()) {
            val o = arr.getJSONObject(i)
            items.add(
                DrillRow(
                    id = o.getString("id"),
                    periodDate = o.optString("period_date", ""),
                    dimensionKey = o.optString("dimension_key", ""),
                    dimensionsSummary = summarizeMap(o.optJSONObject("dimensions")),
                    measuresSummary = summarizeMap(o.optJSONObject("measures")),
                ),
            )
        }
        val datasetRaw = if (json.isNull("dataset_name")) "" else json.optString("dataset_name", "")
        return DrillResult(
            metricCode = json.getString("metric_code"),
            datasetName = datasetRaw.takeIf { it.isNotBlank() },
            periodStart = json.getString("period_start"),
            periodEnd = json.getString("period_end"),
            items = items,
            page = json.optInt("page", page),
            pageSize = json.optInt("page_size", pageSize),
            total = json.optInt("total", items.size),
        )
    }

    fun health(): Boolean {
        return try {
            val conn = open("GET", ApiConfig.HEALTH_PATH, token = null)
            conn.responseCode in 200..299
        } catch (_: Exception) {
            false
        }
    }

    private fun request(
        method: String,
        path: String,
        body: String? = null,
        token: String?,
    ): JSONObject {
        val conn = open(method, path, token)
        if (body != null) {
            conn.doOutput = true
            OutputStreamWriter(conn.outputStream).use { it.write(body) }
        }
        val code = conn.responseCode
        val stream = if (code in 200..299) conn.inputStream else conn.errorStream
        val text = BufferedReader(InputStreamReader(stream)).use { it.readText() }
        if (code !in 200..299) {
            val message = try {
                JSONObject(text).optJSONObject("error")?.optString("message")
            } catch (_: Exception) {
                null
            }
            throw IllegalStateException(message ?: "HTTP $code")
        }
        return JSONObject(text)
    }

    private fun open(method: String, path: String, token: String?): HttpURLConnection {
        val url = URL(baseUrl.trimEnd('/') + path)
        val conn = (url.openConnection() as HttpURLConnection).apply {
            requestMethod = method
            connectTimeout = 8_000
            readTimeout = 12_000
            setRequestProperty("Accept", "application/json")
            setRequestProperty("Content-Type", "application/json")
            if (!token.isNullOrBlank()) {
                setRequestProperty("Authorization", "Bearer $token")
            }
        }
        return conn
    }

    companion object {
        fun formatValue(value: Double, unit: String): String {
            return when (unit) {
                "ratio" -> String.format(Locale.US, "%.1f%%", value * 100.0)
                "currency" -> {
                    val fmt = NumberFormat.getCurrencyInstance(Locale.US)
                    fmt.currency = Currency.getInstance("USD")
                    fmt.maximumFractionDigits = 0
                    fmt.format(value)
                }
                else -> NumberFormat.getNumberInstance(Locale.US).format(value)
            }
        }

        fun runAsync(block: () -> Unit, onError: (Exception) -> Unit = {}) {
            thread {
                try {
                    block()
                } catch (e: Exception) {
                    onError(e)
                }
            }
        }

        private fun parseAskMetrics(json: JSONObject): AskMetricsResponse {
            val resultObj = json.getJSONObject("result")
            val dateRangeObj = resultObj.optJSONObject("date_range")
            val dateRange = if (dateRangeObj != null) {
                val start = dateRangeObj.optString("start", "").takeIf { it.isNotBlank() }
                val end = dateRangeObj.optString("end", "").takeIf { it.isNotBlank() }
                if (start != null && end != null) DateRange(start, end) else null
            } else {
                null
            }
            val facts = mutableListOf<AskFact>()
            val factsArr = resultObj.optJSONArray("facts")
            if (factsArr != null) {
                for (i in 0 until factsArr.length()) {
                    val f = factsArr.getJSONObject(i)
                    facts.add(
                        AskFact(
                            text = f.optString("text", ""),
                            value = if (f.has("value") && !f.isNull("value")) f.getDouble("value") else null,
                            unit = (if (f.isNull("unit")) "" else f.optString("unit", ""))
                                .takeIf { it.isNotBlank() },
                            rowCount = if (f.has("row_count")) f.optInt("row_count") else null,
                        ),
                    )
                }
            }
            val hypotheses = mutableListOf<AskHypothesis>()
            val hypArr = resultObj.optJSONArray("hypotheses")
            if (hypArr != null) {
                for (i in 0 until hypArr.length()) {
                    val h = hypArr.getJSONObject(i)
                    hypotheses.add(AskHypothesis(text = h.optString("text", "")))
                }
            }
            val metricRaw = if (resultObj.isNull("metric")) "" else resultObj.optString("metric", "")
            val metric = metricRaw.takeIf { it.isNotBlank() }
            val answer = resultObj.optString(
                "answer",
                if (resultObj.optBoolean("insufficient_data", false)) {
                    "Insufficient data"
                } else {
                    ""
                },
            )
            val sources = mutableListOf<AiSource>()
            val sourcesArr = json.optJSONArray("sources")
            if (sourcesArr != null) {
                for (i in 0 until sourcesArr.length()) {
                    val s = sourcesArr.getJSONObject(i)
                    sources.add(
                        AiSource(
                            type = s.optString("type", ""),
                            id = s.optString("id", ""),
                            label = s.optString("label", ""),
                        ),
                    )
                }
            }
            val providerRaw =
                if (resultObj.isNull("provider")) "" else resultObj.optString("provider", "")
            return AskMetricsResponse(
                result = AskMetricsResult(
                    answer = answer,
                    metric = metric,
                    dateRange = dateRange,
                    facts = facts,
                    hypotheses = hypotheses,
                    insufficientData = resultObj.optBoolean("insufficient_data", false),
                    provider = providerRaw.takeIf { it.isNotBlank() },
                ),
                explanation = json.optString("explanation", ""),
                sources = sources,
                requiresConfirmation = json.optBoolean("requires_confirmation", false),
            )
        }

        private fun summarizeMap(obj: JSONObject?): String {
            if (obj == null || obj.length() == 0) return "—"
            val parts = mutableListOf<String>()
            val keys = obj.keys()
            while (keys.hasNext()) {
                val key = keys.next()
                parts.add("$key=${obj.opt(key)}")
            }
            return parts.joinToString(", ")
        }
    }
}

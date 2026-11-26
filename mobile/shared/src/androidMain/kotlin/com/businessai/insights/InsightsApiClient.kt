package com.businessai.insights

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
    }
}

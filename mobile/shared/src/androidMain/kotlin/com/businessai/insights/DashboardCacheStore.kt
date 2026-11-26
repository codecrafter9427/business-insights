package com.businessai.insights

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

/** Read-only offline cache of the latest dashboard with freshness timestamp. */
class DashboardCacheStore(context: Context) {
    private val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    fun save(cache: DashboardCache) {
        val cards = JSONArray()
        cache.cards.forEach { card ->
            cards.put(
                JSONObject()
                    .put("code", card.code)
                    .put("title", card.title)
                    .put("displayValue", card.displayValue)
                    .put("subtitle", card.subtitle)
                    .put("formulaHint", card.formulaHint)
                    .put("unit", card.unit),
            )
        }
        val root = JSONObject()
            .put("periodStart", cache.periodStart)
            .put("periodEnd", cache.periodEnd)
            .put("fetchedAtEpochMs", cache.fetchedAtEpochMs)
            .put("cards", cards)
        prefs.edit().putString(KEY, root.toString()).apply()
    }

    fun load(): DashboardCache? {
        val raw = prefs.getString(KEY, null) ?: return null
        return try {
            val root = JSONObject(raw)
            val arr = root.getJSONArray("cards")
            val cards = mutableListOf<KpiCard>()
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                cards.add(
                    KpiCard(
                        code = o.getString("code"),
                        title = o.getString("title"),
                        displayValue = o.getString("displayValue"),
                        subtitle = o.getString("subtitle"),
                        formulaHint = o.optString("formulaHint", ""),
                        unit = o.optString("unit", "currency"),
                    ),
                )
            }
            DashboardCache(
                periodStart = root.getString("periodStart"),
                periodEnd = root.getString("periodEnd"),
                fetchedAtEpochMs = root.getLong("fetchedAtEpochMs"),
                cards = cards,
            )
        } catch (_: Exception) {
            null
        }
    }

    companion object {
        private const val PREFS = "insights_dashboard_cache"
        private const val KEY = "latest"
    }
}

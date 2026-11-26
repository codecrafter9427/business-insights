package com.businessai.insights

object ApiConfig {
    /** Emulator loopback to host machine (API on port 8005). */
    const val DEFAULT_BASE_URL = "http://10.0.2.2:8005"
    const val HEALTH_PATH = "/health"
    const val API_V1 = "/api/v1"
    const val DEMO_LOGIN = "$API_V1/auth/demo-login"
    const val METRICS = "$API_V1/metrics"
    const val DASHBOARD_DEFAULT = "$API_V1/dashboards/default"

    const val DEFAULT_START = "2025-11-01"
    const val DEFAULT_END = "2026-10-31"
}

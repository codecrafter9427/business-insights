package com.businessai.insights

object ApiConfig {
    /** Emulator loopback to host machine; override in later builds. */
    const val DEFAULT_BASE_URL = "http://10.0.2.2:8005"
    const val HEALTH_PATH = "/health"
    const val API_V1 = "/api/v1"
}

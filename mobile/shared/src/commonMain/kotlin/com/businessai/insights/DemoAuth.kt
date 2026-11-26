package com.businessai.insights

/** Demo login placeholder — mirror of web/backend demo credentials. */
data class DemoSession(
    val token: String,
    val email: String,
    val role: String,
)

object DemoAuth {
    const val DEMO_EMAIL = "demo@insights.example.com"
    const val DEMO_PASSWORD = "demo"

    fun login(email: String, password: String): DemoSession? {
        if (email != DEMO_EMAIL || password != DEMO_PASSWORD) return null
        return DemoSession(
            token = "demo-token-insights-mobile-scaffold",
            email = email,
            role = "admin",
        )
    }
}

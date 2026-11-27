package com.businessai.insights

/**
 * Offline credential gate used when the API is unreachable.
 * Live login goes through [InsightsApiClient] on Android.
 */
object DemoAuth {
    const val DEMO_EMAIL = DemoCredentials.EMAIL
    const val DEMO_PASSWORD = DemoCredentials.PASSWORD
    const val OFFLINE_TOKEN = "offline-demo-token"

    fun isOfflineToken(token: String): Boolean = token == OFFLINE_TOKEN

    fun offlineSession(email: String, password: String): AuthSession? {
        if (email != DEMO_EMAIL || password != DEMO_PASSWORD) return null
        return AuthSession(
            accessToken = OFFLINE_TOKEN,
            email = email,
            role = "admin",
            displayName = "Offline demo",
        )
    }
}

/** @deprecated Prefer [AuthSession] + API login. */
typealias DemoSession = AuthSession

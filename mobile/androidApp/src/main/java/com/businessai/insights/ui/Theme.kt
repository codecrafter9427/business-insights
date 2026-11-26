package com.businessai.insights.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val Teal = Color(0xFF2AA8A0)
private val Bg = Color(0xFF0F1419)
private val Surface = Color(0xFF182029)

private val Scheme = darkColorScheme(
    primary = Teal,
    background = Bg,
    surface = Surface,
    surfaceVariant = Color(0xFF1F2A36),
    onPrimary = Color(0xFF041414),
    onBackground = Color(0xFFE8EEF4),
    onSurface = Color(0xFFE8EEF4),
    onSurfaceVariant = Color(0xFF9AADB8),
    error = Color(0xFFD97757),
)

@Composable
fun InsightsTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = Scheme,
        content = content,
    )
}

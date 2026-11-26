package com.businessai.insights

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.businessai.insights.ui.InsightsTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            InsightsTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    InsightsAppShell()
                }
            }
        }
    }
}

@Composable
private fun InsightsAppShell() {
    var session by remember { mutableStateOf<DemoSession?>(null) }

    if (session == null) {
        DemoLoginScreen(onLoggedIn = { session = it })
    } else {
        KpiHomeScreen(
            session = session!!,
            onSignOut = { session = null },
        )
    }
}

@Composable
private fun DemoLoginScreen(onLoggedIn: (DemoSession) -> Unit) {
    var email by remember { mutableStateOf(DemoAuth.DEMO_EMAIL) }
    var password by remember { mutableStateOf(DemoAuth.DEMO_PASSWORD) }
    var error by remember { mutableStateOf<String?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("Business Insights", style = MaterialTheme.typography.headlineMedium)
        Text(
            "Demo login placeholder · ${platformName()}",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        OutlinedTextField(
            value = email,
            onValueChange = { email = it },
            label = { Text("Email") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
        )
        OutlinedTextField(
            value = password,
            onValueChange = { password = it },
            label = { Text("Password") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
        )
        error?.let {
            Text(it, color = MaterialTheme.colorScheme.error)
        }
        Button(
            onClick = {
                val result = DemoAuth.login(email, password)
                if (result == null) {
                    error = "Invalid demo credentials"
                } else {
                    error = null
                    onLoggedIn(result)
                }
            },
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text("Sign in")
        }
    }
}

@Composable
private fun KpiHomeScreen(session: DemoSession, onSignOut: () -> Unit) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
    ) {
        Text("KPI overview", style = MaterialTheme.typography.headlineSmall)
        Text(
            "${session.email} · stubs only — no live calculations",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(bottom = 8.dp),
        )
        LazyVerticalGrid(
            columns = GridCells.Adaptive(minSize = 150.dp),
            contentPadding = PaddingValues(vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            modifier = Modifier.weight(1f),
        ) {
            items(DemoKpiCatalog.cards, key = { it.id }) { card ->
                KpiCard(card)
            }
        }
        TextButton(onClick = onSignOut) {
            Text("Sign out")
        }
    }
}

@Composable
private fun KpiCard(card: KpiCardStub) {
    Card(
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceVariant,
        ),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(card.title, style = MaterialTheme.typography.titleMedium)
            Text(card.displayValue, style = MaterialTheme.typography.headlineSmall)
            Text(card.subtitle, style = MaterialTheme.typography.labelMedium)
            Text(
                card.formulaHint,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

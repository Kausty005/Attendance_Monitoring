package com.attendai.mobile.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Face
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Shield
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.attendai.mobile.ui.components.AttendAiCard
import com.attendai.mobile.ui.theme.DangerBg
import com.attendai.mobile.ui.theme.DangerBorder
import com.attendai.mobile.ui.theme.DangerRed
import com.attendai.mobile.ui.theme.InkDark
import com.attendai.mobile.ui.theme.SlateMuted
import com.attendai.mobile.ui.theme.SuccessBg
import com.attendai.mobile.ui.theme.SuccessBorder
import com.attendai.mobile.ui.theme.SuccessGreen
import com.attendai.mobile.ui.theme.TerracottaPrimary
import com.attendai.mobile.ui.theme.TerracottaSoft
import com.attendai.mobile.ui.theme.WarmPaper
import com.attendai.mobile.viewmodel.AppUiState

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun LoginScreen(
    state: AppUiState,
    onTestConnection: (String) -> Unit,
    onLogin: (String, String, String) -> Unit,
) {
    var serverUrl by remember(state.baseUrl) { mutableStateOf(state.baseUrl) }
    var email by remember { mutableStateOf("teacher@attendai.edu") }
    var password by remember { mutableStateOf("Teacher@12345") }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(WarmPaper)
            .statusBarsPadding()
            .navigationBarsPadding()
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 20.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Spacer(modifier = Modifier.height(12.dp))

        // Brand Header
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Box(
                modifier = Modifier
                    .size(48.dp)
                    .background(InkDark, RoundedCornerShape(14.dp)),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    imageVector = Icons.Default.Face,
                    contentDescription = null,
                    tint = Color(0xFFFB923C),
                    modifier = Modifier.size(28.dp),
                )
            }
            Column {
                Text(
                    text = "AttendAI Mobile",
                    fontSize = 24.sp,
                    fontWeight = FontWeight.Bold,
                    color = InkDark,
                )
                Text(
                    text = "1:1 Biometric Verification • Target FPR < 0.5%",
                    fontSize = 13.sp,
                    color = SlateMuted,
                )
            }
        }

        // Backend Server Connection Card
        AttendAiCard {
            Text(
                text = "Backend Server Endpoint",
                fontWeight = FontWeight.SemiBold,
                fontSize = 15.sp,
                color = InkDark,
            )
            OutlinedTextField(
                value = serverUrl,
                onValueChange = { serverUrl = it },
                label = { Text("FastAPI Server URL") },
                placeholder = { Text("http://10.0.2.2:8000") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                FilterChip(
                    selected = serverUrl == "http://10.0.2.2:8000",
                    onClick = { serverUrl = "http://10.0.2.2:8000" },
                    label = { Text("Emulator (10.0.2.2)") },
                )
                FilterChip(
                    selected = serverUrl == "http://127.0.0.1:8000",
                    onClick = { serverUrl = "http://127.0.0.1:8000" },
                    label = { Text("USB ADB (127.0.0.1)") },
                )
            }
            OutlinedButton(
                onClick = { onTestConnection(serverUrl) },
                enabled = !state.isBusy,
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text("Test Server Connection (/health)")
            }
            if (state.healthStatus != null) {
                AttendAiCard(
                    containerColor = SuccessBg,
                    borderColor = SuccessBorder,
                ) {
                    Text(
                        text = state.healthStatus,
                        color = SuccessGreen,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.Medium,
                    )
                }
            }
        }

        // Login Card
        AttendAiCard {
            Text(
                text = "Sign In",
                fontWeight = FontWeight.SemiBold,
                fontSize = 16.sp,
                color = InkDark,
            )
            OutlinedTextField(
                value = email,
                onValueChange = { email = it },
                label = { Text("Email") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = password,
                onValueChange = { password = it },
                label = { Text("Password") },
                visualTransformation = PasswordVisualTransformation(),
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )

            if (state.errorMessage != null) {
                AttendAiCard(
                    containerColor = DangerBg,
                    borderColor = DangerBorder,
                ) {
                    Text(
                        text = state.errorMessage,
                        color = DangerRed,
                        fontSize = 13.sp,
                    )
                }
            }

            Button(
                onClick = { onLogin(serverUrl, email, password) },
                enabled = !state.isBusy && email.isNotBlank() && password.isNotBlank(),
                colors = ButtonDefaults.buttonColors(containerColor = TerracottaPrimary),
                modifier = Modifier
                    .fillMaxWidth()
                    .height(48.dp),
            ) {
                if (state.isBusy) {
                    CircularProgressIndicator(
                        color = Color.White,
                        strokeWidth = 2.dp,
                        modifier = Modifier.size(20.dp),
                    )
                } else {
                    Icon(Icons.Default.Lock, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.size(8.dp))
                    Text("Sign In to AttendAI", fontWeight = FontWeight.SemiBold)
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                OutlinedButton(
                    onClick = {
                        email = "teacher@attendai.edu"
                        password = "Teacher@12345"
                    },
                    modifier = Modifier.weight(1f),
                ) {
                    Text("Teacher", fontSize = 12.sp)
                }
                OutlinedButton(
                    onClick = {
                        email = "student@attendai.edu"
                        password = "Student@12345"
                    },
                    modifier = Modifier.weight(1f),
                ) {
                    Text("Student", fontSize = 12.sp)
                }
                OutlinedButton(
                    onClick = {
                        email = "admin@attendai.edu"
                        password = "Admin@12345"
                    },
                    modifier = Modifier.weight(1f),
                ) {
                    Text("Admin", fontSize = 12.sp)
                }
            }
        }

        // Security note
        AttendAiCard(containerColor = TerracottaSoft) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Icon(Icons.Default.Shield, contentDescription = null, tint = TerracottaPrimary)
                Text(
                    text = "For real Android phones on Wi-Fi, enter your PC's LAN IP (e.g. http://192.168.x.x:8000) or use USB with `adb reverse tcp:8000 tcp:8000`.",
                    fontSize = 12.sp,
                    color = SlateMuted,
                )
            }
        }
    }
}

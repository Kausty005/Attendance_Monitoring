package com.attendai.mobile

import android.graphics.Color as AndroidColor
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Logout
import androidx.compose.material.icons.filled.Analytics
import androidx.compose.material.icons.filled.CameraAlt
import androidx.compose.material.icons.filled.Dashboard
import androidx.compose.material.icons.filled.Face
import androidx.compose.material.icons.filled.PersonAdd
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.attendai.mobile.ui.screens.ClassPhotoScreen
import com.attendai.mobile.ui.screens.DashboardScreen
import com.attendai.mobile.ui.screens.EnrollStudentScreen
import com.attendai.mobile.ui.screens.LoginScreen
import com.attendai.mobile.ui.screens.TelemetryLogsScreen
import com.attendai.mobile.ui.screens.VerifyCheckInScreen
import com.attendai.mobile.ui.theme.AttendAiTheme
import com.attendai.mobile.ui.theme.InkDark
import com.attendai.mobile.ui.theme.SlateMuted
import com.attendai.mobile.ui.theme.TerracottaPrimary
import com.attendai.mobile.ui.theme.TerracottaSoft
import com.attendai.mobile.ui.theme.WarmPaper
import com.attendai.mobile.viewmodel.AttendAiViewModel

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.light(
                AndroidColor.TRANSPARENT,
                AndroidColor.TRANSPARENT,
            ),
            navigationBarStyle = SystemBarStyle.light(
                AndroidColor.TRANSPARENT,
                AndroidColor.TRANSPARENT,
            ),
        )
        setContent {
            AttendAiTheme {
                AttendAiApp()
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AttendAiApp(viewModel: AttendAiViewModel = viewModel()) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    var selectedTab by rememberSaveable(state.userRole) { mutableIntStateOf(0) }

    if (!state.isAuthenticated) {
        LoginScreen(
            state = state,
            onTestConnection = viewModel::testConnection,
            onLogin = viewModel::login,
        )
        return
    }

    val isStudent = state.userRole == "student"

    Scaffold(
        containerColor = WarmPaper,
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(
                            text = if (isStudent) {
                                when (selectedTab) {
                                    0 -> "Student 1:1 Check-In"
                                    else -> "Class Attendance"
                                }
                            } else {
                                when (selectedTab) {
                                    0 -> "Attendance Dashboard"
                                    1 -> "Teacher Class Photo"
                                    2 -> "1:1 Individual Scan"
                                    3 -> "Enroll & Manage"
                                    else -> "FPR & Audit Telemetry"
                                }
                            },
                            fontWeight = FontWeight.Bold,
                            fontSize = 17.sp,
                            color = InkDark,
                        )
                        Text(
                            text = "${state.userName} (${state.userRole})",
                            fontSize = 11.sp,
                            color = SlateMuted,
                        )
                    }
                },
                actions = {
                    IconButton(onClick = { viewModel.logout() }) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.Logout,
                            contentDescription = "Sign out",
                            tint = InkDark,
                        )
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = WarmPaper,
                ),
            )
        },
        bottomBar = {
            NavigationBar(containerColor = Color.White) {
                val navColors = NavigationBarItemDefaults.colors(
                    selectedIconColor = TerracottaPrimary,
                    selectedTextColor = TerracottaPrimary,
                    indicatorColor = TerracottaSoft,
                )
                if (isStudent) {
                    NavigationBarItem(
                        selected = selectedTab == 0,
                        onClick = { selectedTab = 0 },
                        icon = { Icon(Icons.Default.Face, contentDescription = null) },
                        label = { Text("1:1 Check-In", maxLines = 1, overflow = TextOverflow.Ellipsis) },
                        colors = navColors,
                    )
                    NavigationBarItem(
                        selected = selectedTab == 1,
                        onClick = {
                            selectedTab = 1
                            viewModel.refreshAll()
                        },
                        icon = { Icon(Icons.Default.Dashboard, contentDescription = null) },
                        label = { Text("Attendance", maxLines = 1, overflow = TextOverflow.Ellipsis) },
                        colors = navColors,
                    )
                } else {
                    NavigationBarItem(
                        selected = selectedTab == 0,
                        onClick = {
                            selectedTab = 0
                            viewModel.refreshAll()
                        },
                        icon = { Icon(Icons.Default.Dashboard, contentDescription = null) },
                        label = { Text("Dash", maxLines = 1, fontSize = 11.sp) },
                        colors = navColors,
                    )
                    NavigationBarItem(
                        selected = selectedTab == 1,
                        onClick = { selectedTab = 1 },
                        icon = { Icon(Icons.Default.CameraAlt, contentDescription = null) },
                        label = { Text("Class", maxLines = 1, fontSize = 11.sp) },
                        colors = navColors,
                    )
                    NavigationBarItem(
                        selected = selectedTab == 2,
                        onClick = { selectedTab = 2 },
                        icon = { Icon(Icons.Default.Face, contentDescription = null) },
                        label = { Text("1:1", maxLines = 1, fontSize = 11.sp) },
                        colors = navColors,
                    )
                    NavigationBarItem(
                        selected = selectedTab == 3,
                        onClick = { selectedTab = 3 },
                        icon = { Icon(Icons.Default.PersonAdd, contentDescription = null) },
                        label = { Text("Enroll", maxLines = 1, fontSize = 11.sp) },
                        colors = navColors,
                    )
                    NavigationBarItem(
                        selected = selectedTab == 4,
                        onClick = {
                            selectedTab = 4
                            viewModel.refreshTelemetry()
                        },
                        icon = { Icon(Icons.Default.Analytics, contentDescription = null) },
                        label = { Text("FPR", maxLines = 1, fontSize = 11.sp) },
                        colors = navColors,
                    )
                }
            }
        },
    ) { innerPadding ->
        Box(modifier = Modifier.padding(innerPadding)) {
            if (isStudent) {
                when (selectedTab) {
                    0 -> VerifyCheckInScreen(
                        state = state,
                        viewModel = viewModel,
                        onGoEnroll = {},
                        isStudentRole = true,
                    )
                    else -> DashboardScreen(
                        state = state,
                        viewModel = viewModel,
                        isStudentRole = true,
                        onOpenIndividualScan = { sid, sessId ->
                            viewModel.prepareIndividualCheckIn(sid, sessId)
                            selectedTab = 0
                        },
                        onOpenClassPhoto = {},
                    )
                }
            } else {
                when (selectedTab) {
                    0 -> DashboardScreen(
                        state = state,
                        viewModel = viewModel,
                        isStudentRole = false,
                        onOpenIndividualScan = { sid, sessId ->
                            viewModel.prepareIndividualCheckIn(sid, sessId)
                            selectedTab = 2
                        },
                        onOpenClassPhoto = { selectedTab = 1 },
                    )
                    1 -> ClassPhotoScreen(
                        state = state,
                        viewModel = viewModel,
                        onVerifyRemainingStudent = { sid, sessId ->
                            viewModel.prepareIndividualCheckIn(sid, sessId)
                            selectedTab = 2
                        },
                    )
                    2 -> VerifyCheckInScreen(
                        state = state,
                        viewModel = viewModel,
                        onGoEnroll = { selectedTab = 3 },
                        isStudentRole = false,
                    )
                    3 -> EnrollStudentScreen(
                        state = state,
                        viewModel = viewModel,
                    )
                    else -> TelemetryLogsScreen(
                        state = state,
                        viewModel = viewModel,
                    )
                }
            }
        }
    }
}

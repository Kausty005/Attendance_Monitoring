package com.attendai.mobile.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CameraAlt
import androidx.compose.material.icons.filled.Face
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.attendai.mobile.ui.components.AttendAiCard
import com.attendai.mobile.ui.components.DropdownSelector
import com.attendai.mobile.ui.components.StatusPill
import com.attendai.mobile.ui.theme.DangerBg
import com.attendai.mobile.ui.theme.DangerRed
import com.attendai.mobile.ui.theme.InkDark
import com.attendai.mobile.ui.theme.SlateMuted
import com.attendai.mobile.ui.theme.SuccessBg
import com.attendai.mobile.ui.theme.SuccessGreen
import com.attendai.mobile.ui.theme.TerracottaBorder
import com.attendai.mobile.ui.theme.TerracottaPrimary
import com.attendai.mobile.ui.theme.TerracottaSoft
import com.attendai.mobile.ui.theme.TerracottaText
import com.attendai.mobile.ui.theme.WarmPaper
import com.attendai.mobile.ui.theme.WarmSand
import com.attendai.mobile.viewmodel.AppUiState
import com.attendai.mobile.viewmodel.AttendAiViewModel
import java.util.Locale

@Composable
fun DashboardScreen(
    state: AppUiState,
    viewModel: AttendAiViewModel,
    isStudentRole: Boolean,
    onOpenIndividualScan: (studentId: String, sessionId: String?) -> Unit,
    onOpenClassPhoto: () -> Unit,
) {
    val dash = state.dashboard
    val summary = state.classSummary
    val selectedClass = state.classes.firstOrNull { it.id == state.selectedClassId }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(WarmPaper)
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = "Class & Student Attendance",
                fontWeight = FontWeight.Bold,
                fontSize = 18.sp,
                color = InkDark,
            )
            OutlinedButton(onClick = { viewModel.refreshAll() }) {
                Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(16.dp))
                Spacer(Modifier.size(4.dp))
                Text("Refresh", fontSize = 12.sp)
            }
        }

        // Overall Totals Across Platform
        AttendAiCard {
            Text(
                text = "Overall Today",
                fontWeight = FontWeight.SemiBold,
                fontSize = 14.sp,
                color = InkDark,
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                DashMetricTile(
                    label = "Students",
                    value = "${dash?.totalStudents ?: state.students.size}",
                    bg = WarmSand,
                    fg = InkDark,
                    modifier = Modifier.weight(1f),
                )
                DashMetricTile(
                    label = "Present",
                    value = "${dash?.presentToday ?: 0}",
                    bg = SuccessBg,
                    fg = SuccessGreen,
                    modifier = Modifier.weight(1f),
                )
                DashMetricTile(
                    label = "Remaining",
                    value = "${dash?.unverifiedToday ?: 0}",
                    bg = TerracottaSoft,
                    fg = TerracottaText,
                    modifier = Modifier.weight(1f),
                )
                DashMetricTile(
                    label = "Overall %",
                    value = String.format(Locale.US, "%.0f%%", dash?.overallAttendancePercentage ?: 0.0),
                    bg = WarmSand,
                    fg = InkDark,
                    modifier = Modifier.weight(1f),
                )
            }
        }

        // Class Selector + Class Total Attendance
        AttendAiCard {
            DropdownSelector(
                label = "Class Attendance View",
                items = state.classes,
                selectedItem = selectedClass,
                itemLabel = { "${it.name} (${it.academicYear})" },
                onSelect = { viewModel.selectClass(it.id) },
                placeholder = "No classes created",
            )

            if (summary != null) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column {
                        Text(
                            text = "${summary.className} Total Attendance",
                            fontWeight = FontWeight.SemiBold,
                            fontSize = 14.sp,
                            color = InkDark,
                        )
                        Text(
                            text = "${summary.totalSessions} session(s) • ${summary.totalStudents} active student(s)",
                            fontSize = 12.sp,
                            color = SlateMuted,
                        )
                    }
                    StatusPill(
                        text = String.format(Locale.US, "%.1f%%", summary.overallAttendancePercentage),
                        bgColor = SuccessBg,
                        textColor = SuccessGreen,
                    )
                }

                LinearProgressIndicator(
                    progress = { (summary.overallAttendancePercentage / 100.0).toFloat().coerceIn(0f, 1f) },
                    color = TerracottaPrimary,
                    modifier = Modifier.fillMaxWidth(),
                )

                val latest = summary.latestSession
                if (latest != null) {
                    AttendAiCard(containerColor = TerracottaSoft, borderColor = TerracottaBorder) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(
                                text = "Latest Session",
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 13.sp,
                                color = TerracottaText,
                            )
                            StatusPill(
                                text = "${latest.presentCount}/${latest.totalStudents} Present",
                                bgColor = Color.White,
                                textColor = SuccessGreen,
                            )
                        }
                        Text(
                            text = "${latest.unverifiedCount} remaining unverified • ${latest.absentCount} absent",
                            fontSize = 12.sp,
                            color = SlateMuted,
                        )
                        if (!isStudentRole) {
                            OutlinedButton(
                                onClick = onOpenClassPhoto,
                                modifier = Modifier.fillMaxWidth(),
                            ) {
                                Icon(Icons.Default.CameraAlt, contentDescription = null, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.size(6.dp))
                                Text("Take New Classroom Photo", fontSize = 12.sp)
                            }
                        }
                    }
                } else if (!isStudentRole) {
                    Button(
                        onClick = onOpenClassPhoto,
                        colors = ButtonDefaults.buttonColors(containerColor = TerracottaPrimary),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Icon(Icons.Default.CameraAlt, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.size(6.dp))
                        Text("Capture First Classroom Photo")
                    }
                }
            }
        }

        // Per-Student Attendance Breakdown
        AttendAiCard {
            Text(
                text = "Student Attendance Breakdown",
                fontWeight = FontWeight.SemiBold,
                fontSize = 15.sp,
                color = InkDark,
            )

            val students = summary?.students.orEmpty()
            if (students.isEmpty()) {
                Text(
                    text = "No active students enrolled in this class yet.",
                    fontSize = 13.sp,
                    color = SlateMuted,
                )
            } else {
                val latestSessionId = summary?.latestSession?.id
                students.forEach { st ->
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .background(WarmPaper, RoundedCornerShape(12.dp))
                            .padding(12.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    text = "${st.rollNumber} — ${st.fullName}",
                                    fontWeight = FontWeight.SemiBold,
                                    fontSize = 13.sp,
                                    color = InkDark,
                                )
                                Text(
                                    text = "${st.sessionsPresent}/${st.sessionsTotal} sessions • ${String.format(Locale.US, "%.1f%%", st.attendancePercentage)} • ${st.embeddingCount} emb",
                                    fontSize = 12.sp,
                                    fontFamily = FontFamily.Monospace,
                                    color = SlateMuted,
                                )
                            }
                            StatusPill(
                                text = st.latestStatus ?: "NO SESSION",
                                bgColor = when (st.latestStatus) {
                                    "PRESENT" -> SuccessBg
                                    "ABSENT" -> DangerBg
                                    "UNVERIFIED" -> TerracottaSoft
                                    else -> WarmSand
                                },
                                textColor = when (st.latestStatus) {
                                    "PRESENT" -> SuccessGreen
                                    "ABSENT" -> DangerRed
                                    "UNVERIFIED" -> TerracottaText
                                    else -> SlateMuted
                                },
                            )
                        }

                        LinearProgressIndicator(
                            progress = { (st.attendancePercentage / 100.0).toFloat().coerceIn(0f, 1f) },
                            color = if (st.attendancePercentage >= 75.0) SuccessGreen else TerracottaPrimary,
                            modifier = Modifier
                                .fillMaxWidth()
                                .height(4.dp),
                        )

                        if (st.latestStatus == "UNVERIFIED" || st.latestStatus == null) {
                            OutlinedButton(
                                onClick = { onOpenIndividualScan(st.studentId, latestSessionId) },
                                modifier = Modifier.fillMaxWidth(),
                            ) {
                                Icon(Icons.Default.Face, contentDescription = null, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.size(6.dp))
                                Text(
                                    text = if (isStudentRole) "Mark My Attendance (1:1 Scan)" else "Verify Individually (1:1 Scan)",
                                    fontSize = 12.sp,
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun DashMetricTile(
    label: String,
    value: String,
    bg: Color,
    fg: Color,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .background(bg, RoundedCornerShape(10.dp))
            .padding(vertical = 10.dp, horizontal = 6.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(text = label, fontSize = 11.sp, color = SlateMuted)
        Text(
            text = value,
            fontSize = 16.sp,
            fontWeight = FontWeight.Bold,
            fontFamily = FontFamily.Monospace,
            color = fg,
        )
    }
}

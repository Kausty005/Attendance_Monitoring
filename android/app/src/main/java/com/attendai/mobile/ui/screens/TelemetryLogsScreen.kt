package com.attendai.mobile.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.attendai.mobile.ui.components.AttendAiCard
import com.attendai.mobile.ui.components.StatusPill
import com.attendai.mobile.ui.theme.DangerBg
import com.attendai.mobile.ui.theme.DangerRed
import com.attendai.mobile.ui.theme.InkDark
import com.attendai.mobile.ui.theme.SlateMuted
import com.attendai.mobile.ui.theme.SuccessBg
import com.attendai.mobile.ui.theme.SuccessGreen
import com.attendai.mobile.ui.theme.TerracottaSoft
import com.attendai.mobile.ui.theme.TerracottaText
import com.attendai.mobile.ui.theme.WarmPaper
import com.attendai.mobile.ui.theme.WarmSand
import com.attendai.mobile.viewmodel.AppUiState
import com.attendai.mobile.viewmodel.AttendAiViewModel
import java.util.Locale

@Composable
fun TelemetryLogsScreen(
    state: AppUiState,
    viewModel: AttendAiViewModel,
) {
    val metrics = state.metrics
    val cal = metrics?.calibrationReport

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
                text = "FPR & Anti-Spoof Telemetry",
                fontWeight = FontWeight.Bold,
                fontSize = 18.sp,
                color = InkDark,
            )
            OutlinedButton(onClick = { viewModel.refreshTelemetry() }) {
                Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(16.dp))
                Spacer(Modifier.size(4.dp))
                Text("Refresh", fontSize = 12.sp)
            }
        }

        // Counters Card
        AttendAiCard {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                StatTile(
                    label = "Attempts",
                    value = "${metrics?.totalAttempts ?: 0}",
                    bgColor = WarmSand,
                    textColor = InkDark,
                    modifier = Modifier.weight(1f),
                )
                StatTile(
                    label = "Verified",
                    value = "${metrics?.verifiedCount ?: 0}",
                    bgColor = SuccessBg,
                    textColor = SuccessGreen,
                    modifier = Modifier.weight(1f),
                )
                StatTile(
                    label = "Spoofs Blocked",
                    value = "${metrics?.rejectedSpoofCount ?: 0}",
                    bgColor = DangerBg,
                    textColor = DangerRed,
                    modifier = Modifier.weight(1f),
                )
            }

            if (cal != null) {
                AttendAiCard(containerColor = WarmSand) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = "Benchmark Calibration (${cal.dataset.uppercase(Locale.US)})",
                            fontWeight = FontWeight.SemiBold,
                            fontSize = 13.sp,
                            color = InkDark,
                        )
                        StatusPill(
                            text = String.format(Locale.US, "FPR %.2f%%", cal.configuredThresholdFpr * 100.0),
                            bgColor = if (cal.passesTargetFpr) SuccessBg else DangerBg,
                            textColor = if (cal.passesTargetFpr) SuccessGreen else DangerRed,
                        )
                    }
                    Text(
                        text = String.format(
                            Locale.US,
                            "ROC-AUC: %.5f • EER: %.2f%% • TPR: %.1f%%",
                            cal.rocAuc,
                            cal.eer * 100.0,
                            cal.configuredThresholdTpr * 100.0,
                        ),
                        fontSize = 12.sp,
                        fontFamily = FontFamily.Monospace,
                        color = SlateMuted,
                    )
                    Text(
                        text = String.format(
                            Locale.US,
                            "Evaluated %d pairs @ threshold %.2f",
                            cal.pairsEvaluated,
                            cal.configuredThreshold,
                        ),
                        fontSize = 12.sp,
                        color = SlateMuted,
                    )
                }
            }
        }

        // Recent Audit Logs
        AttendAiCard {
            Text(
                text = "Recent 1:1 Verification Audit Log",
                fontWeight = FontWeight.SemiBold,
                fontSize = 15.sp,
                color = InkDark,
            )

            if (state.logs.isEmpty()) {
                Text(
                    text = "No 1:1 check-in attempts logged yet.",
                    fontSize = 13.sp,
                    color = SlateMuted,
                )
            } else {
                state.logs.forEach { item ->
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .background(WarmPaper, RoundedCornerShape(10.dp))
                            .padding(12.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(
                                text = "${item.rollNumber} — ${item.fullName}",
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 13.sp,
                                color = InkDark,
                            )
                            StatusPill(
                                text = item.decision,
                                bgColor = when {
                                    item.verified -> SuccessBg
                                    item.decision == "REJECTED_SPOOF" -> DangerBg
                                    else -> TerracottaSoft
                                },
                                textColor = when {
                                    item.verified -> SuccessGreen
                                    item.decision == "REJECTED_SPOOF" -> DangerRed
                                    else -> TerracottaText
                                },
                            )
                        }
                        Text(
                            text = String.format(
                                Locale.US,
                                "Sim: %.3f / %.2f • Live: %.2f (%s) • %s",
                                item.matchScore,
                                item.thresholdUsed,
                                item.livenessScore,
                                if (item.livenessPassed) "PASS" else "FAIL",
                                item.challengeType,
                            ),
                            fontSize = 12.sp,
                            fontFamily = FontFamily.Monospace,
                            color = SlateMuted,
                        )
                        if (!item.rejectionReason.isNullOrBlank()) {
                            Text(
                                text = item.rejectionReason,
                                fontSize = 12.sp,
                                color = DangerRed,
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun StatTile(
    label: String,
    value: String,
    bgColor: androidx.compose.ui.graphics.Color,
    textColor: androidx.compose.ui.graphics.Color,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .background(bgColor, RoundedCornerShape(12.dp))
            .padding(10.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(text = label, fontSize = 11.sp, color = textColor)
        Text(
            text = value,
            fontSize = 18.sp,
            fontWeight = FontWeight.Bold,
            fontFamily = FontFamily.Monospace,
            color = textColor,
        )
    }
}

package com.attendai.mobile.ui.screens

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageCapture
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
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
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.ErrorOutline
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Security
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import com.attendai.mobile.camera.captureUprightJpegBytes
import com.attendai.mobile.data.remote.ApiClientFactory
import com.attendai.mobile.ui.components.AttendAiCard
import com.attendai.mobile.ui.components.CameraXPreviewWithOverlay
import com.attendai.mobile.ui.components.DropdownSelector
import com.attendai.mobile.ui.components.StatusPill
import com.attendai.mobile.ui.theme.DangerBg
import com.attendai.mobile.ui.theme.DangerBorder
import com.attendai.mobile.ui.theme.DangerRed
import com.attendai.mobile.ui.theme.InkDark
import com.attendai.mobile.ui.theme.SlateMuted
import com.attendai.mobile.ui.theme.SuccessBg
import com.attendai.mobile.ui.theme.SuccessBorder
import com.attendai.mobile.ui.theme.SuccessGreen
import com.attendai.mobile.ui.theme.TerracottaBorder
import com.attendai.mobile.ui.theme.TerracottaPrimary
import com.attendai.mobile.ui.theme.TerracottaSoft
import com.attendai.mobile.ui.theme.TerracottaText
import com.attendai.mobile.ui.theme.WarmPaper
import com.attendai.mobile.ui.theme.WarmSand
import com.attendai.mobile.viewmodel.AppUiState
import com.attendai.mobile.viewmodel.AttendAiViewModel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.util.Locale

private const val BURST_FRAMES = 6
private const val FRAME_INTERVAL_MS = 380L

@Composable
fun VerifyCheckInScreen(
    state: AppUiState,
    viewModel: AttendAiViewModel,
    onGoEnroll: () -> Unit,
    isStudentRole: Boolean = false,
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var hasCameraPermission by remember {
        mutableStateOf(
            ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) ==
                PackageManager.PERMISSION_GRANTED
        )
    }
    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        hasCameraPermission = granted
    }

    var rollInput by remember { mutableStateOf("") }
    var imageCapture by remember { mutableStateOf<ImageCapture?>(null) }
    var capturing by remember { mutableStateOf(false) }
    var submitting by remember { mutableStateOf(false) }
    var progress by remember { mutableFloatStateOf(0f) }
    var statusBanner by remember { mutableStateOf<String?>(null) }

    val selectedClass = state.classes.firstOrNull { it.id == state.selectedClassId }
    val selectedStudent = state.students.firstOrNull { it.id == state.selectedStudentId }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(WarmPaper)
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        // Security Badges
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            StatusPill(
                text = "1:1 Strict Match",
                bgColor = TerracottaSoft,
                textColor = TerracottaText,
            )
            StatusPill(
                text = String.format(
                    Locale.US,
                    "FPR < 0.5%% (Thresh %.2f)",
                    state.metrics?.configuredThreshold ?: 0.45,
                ),
                bgColor = SuccessBg,
                textColor = SuccessGreen,
            )
        }

        if (state.classes.isEmpty()) {
            AttendAiCard(containerColor = TerracottaSoft, borderColor = TerracottaBorder) {
                Text(
                    text = "No classes found yet",
                    fontWeight = FontWeight.SemiBold,
                    color = InkDark,
                )
                Text(
                    text = if (isStudentRole) {
                        "Ask your teacher to create a class and enroll your face profile first."
                    } else {
                        "Create a class and enroll a student with face photos on the Enroll tab first."
                    },
                    fontSize = 13.sp,
                    color = SlateMuted,
                )
                if (!isStudentRole) {
                    Button(
                        onClick = onGoEnroll,
                        colors = ButtonDefaults.buttonColors(containerColor = TerracottaPrimary),
                    ) {
                        Text("Go to Enroll")
                    }
                }
            }
        }

        val targetSessionId = state.activeSessionIdFor1To1 ?: state.classSummary?.latestSession?.id
        if (!targetSessionId.isNullOrBlank()) {
            AttendAiCard(containerColor = TerracottaSoft, borderColor = TerracottaBorder) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "Linking 1:1 check-in to active class session",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = TerracottaText,
                    )
                    if (state.activeSessionIdFor1To1 != null) {
                        OutlinedButton(onClick = { viewModel.clearSessionTargetFor1To1() }) {
                            Text("Auto", fontSize = 11.sp)
                        }
                    }
                }
            }
        }

        // Identity Claim Card
        AttendAiCard {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = "Claimed Student Identity",
                    fontWeight = FontWeight.SemiBold,
                    fontSize = 15.sp,
                    color = InkDark,
                )
                OutlinedButton(
                    onClick = { viewModel.refreshAll() },
                    enabled = !capturing && !submitting,
                ) {
                    Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.size(4.dp))
                    Text("Sync", fontSize = 12.sp)
                }
            }

            DropdownSelector(
                label = "Class",
                items = state.classes,
                selectedItem = selectedClass,
                itemLabel = { "${it.name} (${it.studentCount} students)" },
                onSelect = { viewModel.selectClass(it.id) },
                placeholder = "No class available",
            )

            DropdownSelector(
                label = "Claimed Student (1:1)",
                items = state.students,
                selectedItem = selectedStudent,
                itemLabel = { "${it.rollNumber} — ${it.fullName} (${it.embeddingCount} emb)" },
                onSelect = {
                    rollInput = ""
                    viewModel.selectStudent(it.id)
                },
                placeholder = "No active students in class",
            )

            OutlinedTextField(
                value = rollInput,
                onValueChange = { rollInput = it },
                label = { Text("Or enter Roll Number manually") },
                placeholder = { Text("e.g. 24CS101") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
        }

        // Active Challenge Prompt Banner
        val chal = state.activeChallenge
        if (chal != null) {
            AttendAiCard(containerColor = TerracottaSoft, borderColor = TerracottaBorder) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "CHALLENGE: ${chal.challengeType.replace('_', ' ').uppercase(Locale.US)}",
                        fontWeight = FontWeight.Bold,
                        fontSize = 12.sp,
                        color = TerracottaText,
                    )
                    StatusPill(
                        text = if (state.challengeConsumed) "Token Consumed" else "Single-Use Token",
                        bgColor = if (state.challengeConsumed) WarmSand else Color.White,
                        textColor = if (state.challengeConsumed) SlateMuted else TerracottaText,
                    )
                }
                Text(
                    text = chal.instruction,
                    fontWeight = FontWeight.SemiBold,
                    fontSize = 14.sp,
                    color = InkDark,
                )
            }
        }

        // Front Camera Viewport
        AttendAiCard {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Icon(Icons.Default.Security, contentDescription = null, tint = TerracottaPrimary, modifier = Modifier.size(18.dp))
                Text(
                    text = "Front Camera 1:1 & Active Liveness",
                    fontWeight = FontWeight.SemiBold,
                    fontSize = 15.sp,
                    color = InkDark,
                )
            }

            if (!hasCameraPermission) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .aspectRatio(3f / 4f)
                        .clip(RoundedCornerShape(14.dp))
                        .background(InkDark),
                    contentAlignment = Alignment.Center,
                ) {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                        modifier = Modifier.padding(24.dp),
                    ) {
                        Icon(
                            Icons.Default.CameraAlt,
                            contentDescription = null,
                            tint = Color(0xFFFB923C),
                            modifier = Modifier.size(44.dp),
                        )
                        Text(
                            text = "Camera permission is required for 1:1 mobile biometric verification.",
                            color = WarmPaper,
                            fontSize = 13.sp,
                        )
                        Button(
                            onClick = { permissionLauncher.launch(Manifest.permission.CAMERA) },
                            colors = ButtonDefaults.buttonColors(containerColor = TerracottaPrimary),
                        ) {
                            Text("Grant Camera Permission")
                        }
                    }
                }
            } else {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .aspectRatio(3f / 4f)
                        .clip(RoundedCornerShape(14.dp))
                        .background(InkDark),
                ) {
                    CameraXPreviewWithOverlay(
                        lensFacing = CameraSelector.LENS_FACING_FRONT,
                        onImageCaptureReady = { imageCapture = it },
                        onCameraError = { viewModel.setError(it) },
                        modifier = Modifier.fillMaxSize(),
                    )
                    if (capturing || submitting) {
                        Column(
                            modifier = Modifier
                                .align(Alignment.BottomCenter)
                                .fillMaxWidth()
                                .padding(12.dp)
                                .background(InkDark.copy(alpha = 0.85f), RoundedCornerShape(10.dp))
                                .padding(12.dp),
                            verticalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            Text(
                                text = statusBanner ?: "Processing...",
                                color = Color.White,
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Medium,
                            )
                            LinearProgressIndicator(
                                progress = { progress },
                                color = TerracottaPrimary,
                                modifier = Modifier.fillMaxWidth(),
                            )
                        }
                    }
                }
            }

            Button(
                onClick = {
                    val cap = imageCapture
                    if (!hasCameraPermission || cap == null) {
                        viewModel.setError("Camera is not ready yet.")
                        return@Button
                    }
                    if (state.selectedClassId.isBlank()) {
                        viewModel.setError("Select a class first.")
                        return@Button
                    }
                    if (state.selectedStudentId.isBlank() && rollInput.isBlank()) {
                        viewModel.setError("Select a student or enter a roll number.")
                        return@Button
                    }

                    scope.launch {
                        val executor = ContextCompat.getMainExecutor(context)
                        try {
                            viewModel.clearMessages()
                            capturing = true
                            progress = 0.08f
                            statusBanner = "Requesting single-use active challenge..."

                            val issued = viewModel.requestActiveChallenge(
                                classId = state.selectedClassId,
                                studentId = state.selectedStudentId.ifBlank { null },
                            )
                            statusBanner = issued.instruction
                            delay(850)

                            val frames = mutableListOf<ByteArray>()
                            for (i in 0 until BURST_FRAMES) {
                                statusBanner = "Capturing frame ${i + 1} / $BURST_FRAMES (${issued.challengeType.replace('_', ' ')})..."
                                val jpeg = captureUprightJpegBytes(cap, executor)
                                frames.add(jpeg)
                                progress = 0.15f + 0.70f * ((i + 1).toFloat() / BURST_FRAMES.toFloat())
                                if (i < BURST_FRAMES - 1) {
                                    delay(FRAME_INTERVAL_MS)
                                }
                            }

                            capturing = false
                            submitting = true
                            progress = 0.92f
                            statusBanner = "Running 1:1 ArcFace & anti-spoof verification..."

                            viewModel.submitVerificationFrames(
                                classId = state.selectedClassId,
                                studentId = state.selectedStudentId.ifBlank { null },
                                rollNumber = rollInput.ifBlank { null },
                                challengeId = issued.challengeId,
                                sessionId = state.activeSessionIdFor1To1 ?: state.classSummary?.latestSession?.id,
                                framesJpeg = frames,
                            )
                            progress = 1f
                        } catch (e: Exception) {
                            viewModel.setError(ApiClientFactory.extractErrorMessage(e))
                        } finally {
                            capturing = false
                            submitting = false
                            statusBanner = null
                        }
                    }
                },
                enabled = hasCameraPermission && !capturing && !submitting,
                colors = ButtonDefaults.buttonColors(containerColor = TerracottaPrimary),
                modifier = Modifier
                    .fillMaxWidth()
                    .height(50.dp),
            ) {
                Text(
                    text = when {
                        capturing -> "Capturing Liveness Burst..."
                        submitting -> "Verifying Identity..."
                        else -> "Verify Identity & Mark Present"
                    },
                    fontWeight = FontWeight.SemiBold,
                )
            }
        }

        if (state.errorMessage != null) {
            AttendAiCard(containerColor = DangerBg, borderColor = DangerBorder) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Icon(Icons.Default.ErrorOutline, contentDescription = null, tint = DangerRed)
                    Text(text = state.errorMessage, color = DangerRed, fontSize = 13.sp)
                }
            }
        }

        // Verification Verdict Card
        val res = state.verificationResult
        if (res != null) {
            val isOk = res.verified
            AttendAiCard(
                containerColor = if (isOk) SuccessBg else DangerBg,
                borderColor = if (isOk) SuccessBorder else DangerBorder,
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        Icon(
                            imageVector = if (isOk) Icons.Default.CheckCircle else Icons.Default.ErrorOutline,
                            contentDescription = null,
                            tint = if (isOk) SuccessGreen else DangerRed,
                        )
                        Text(
                            text = res.decision,
                            fontWeight = FontWeight.Bold,
                            fontSize = 16.sp,
                            color = if (isOk) SuccessGreen else DangerRed,
                        )
                    }
                    StatusPill(
                        text = if (res.attendanceMarked) "Marked PRESENT" else "Not Marked",
                        bgColor = Color.White,
                        textColor = if (isOk) SuccessGreen else DangerRed,
                    )
                }

                Text(
                    text = "${res.fullName} (${res.rollNumber}) • ${res.processingMs.toInt()} ms",
                    fontSize = 13.sp,
                    color = InkDark,
                    fontWeight = FontWeight.Medium,
                )

                if (!res.rejectionReason.isNullOrBlank()) {
                    Text(
                        text = res.rejectionReason,
                        fontSize = 13.sp,
                        color = DangerRed,
                        fontWeight = FontWeight.Medium,
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    MetricBox(
                        title = "1:1 Match",
                        value = String.format(Locale.US, "%.3f / %.2f", res.matchScore, res.thresholdUsed),
                        modifier = Modifier.weight(1f),
                    )
                    MetricBox(
                        title = "Liveness",
                        value = String.format(
                            Locale.US,
                            "%.2f (%s)",
                            res.livenessScore,
                            if (res.livenessPassed) "PASS" else "FAIL",
                        ),
                        modifier = Modifier.weight(1f),
                    )
                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    MetricBox(
                        title = "Face Quality",
                        value = String.format(Locale.US, "%.3f", res.faceQualityScore),
                        modifier = Modifier.weight(1f),
                    )
                    MetricBox(
                        title = "Frames",
                        value = "${res.validFaceFrames} / ${res.framesAnalyzed}",
                        modifier = Modifier.weight(1f),
                    )
                }
            }
        }
    }
}

@Composable
private fun MetricBox(
    title: String,
    value: String,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .background(Color.White, RoundedCornerShape(10.dp))
            .padding(10.dp),
    ) {
        Text(text = title, fontSize = 11.sp, color = SlateMuted)
        Text(
            text = value,
            fontSize = 14.sp,
            fontWeight = FontWeight.Bold,
            fontFamily = FontFamily.Monospace,
            color = InkDark,
        )
    }
}

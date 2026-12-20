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
import androidx.compose.material.icons.filled.Cameraswitch
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Face
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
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
import com.attendai.mobile.viewmodel.AppUiState
import com.attendai.mobile.viewmodel.AttendAiViewModel
import kotlinx.coroutines.launch
import java.util.Locale

@Composable
fun ClassPhotoScreen(
    state: AppUiState,
    viewModel: AttendAiViewModel,
    onVerifyRemainingStudent: (studentId: String, sessionId: String) -> Unit,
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
    ) { granted -> hasCameraPermission = granted }

    var lensFacing by remember { mutableIntStateOf(CameraSelector.LENS_FACING_BACK) }
    var imageCapture by remember { mutableStateOf<ImageCapture?>(null) }
    var processing by remember { mutableStateOf(false) }

    val selectedClass = state.classes.firstOrNull { it.id == state.selectedClassId }
    val sessionDetail = state.lastClassroomPhotoSession

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(WarmPaper)
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        AttendAiCard(containerColor = TerracottaSoft, borderColor = TerracottaBorder) {
            Text(
                text = "Teacher Classroom Photo Attendance",
                fontWeight = FontWeight.Bold,
                fontSize = 15.sp,
                color = InkDark,
            )
            Text(
                text = "Snap a photo of the classroom. Every student identified is marked PRESENT immediately; remaining students stay UNVERIFIED and must mark attendance individually via 1:1 front-camera scan.",
                fontSize = 12.sp,
                color = SlateMuted,
            )
        }

        AttendAiCard {
            DropdownSelector(
                label = "Target Class",
                items = state.classes,
                selectedItem = selectedClass,
                itemLabel = { "${it.name} (${it.studentCount} students)" },
                onSelect = { viewModel.selectClass(it.id) },
                placeholder = "No classes available",
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = "Classroom Camera",
                    fontWeight = FontWeight.SemiBold,
                    fontSize = 14.sp,
                    color = InkDark,
                )
                OutlinedButton(
                    onClick = {
                        lensFacing = if (lensFacing == CameraSelector.LENS_FACING_BACK) {
                            CameraSelector.LENS_FACING_FRONT
                        } else {
                            CameraSelector.LENS_FACING_BACK
                        }
                    },
                    enabled = !processing,
                ) {
                    Icon(Icons.Default.Cameraswitch, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.size(4.dp))
                    Text(if (lensFacing == CameraSelector.LENS_FACING_BACK) "Rear" else "Front", fontSize = 12.sp)
                }
            }

            if (!hasCameraPermission) {
                Button(
                    onClick = { permissionLauncher.launch(Manifest.permission.CAMERA) },
                    colors = ButtonDefaults.buttonColors(containerColor = TerracottaPrimary),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text("Grant Camera Permission")
                }
            } else {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .aspectRatio(4f / 3f)
                        .clip(RoundedCornerShape(12.dp))
                        .background(InkDark),
                ) {
                    CameraXPreviewWithOverlay(
                        lensFacing = lensFacing,
                        onImageCaptureReady = { imageCapture = it },
                        onCameraError = { viewModel.setError(it) },
                        showOvalGuide = false,
                        modifier = Modifier.fillMaxSize(),
                    )
                }

                Button(
                    onClick = {
                        val cap = imageCapture
                        if (cap == null || state.selectedClassId.isBlank()) {
                            viewModel.setError("Select a class and ensure camera is ready.")
                            return@Button
                        }
                        scope.launch {
                            try {
                                viewModel.clearMessages()
                                processing = true
                                val jpeg = captureUprightJpegBytes(
                                    imageCapture = cap,
                                    executor = ContextCompat.getMainExecutor(context),
                                    maxDimension = 1600,
                                    jpegQuality = 92,
                                )
                                viewModel.submitClassroomPhoto(
                                    classId = state.selectedClassId,
                                    photosJpeg = listOf(jpeg),
                                )
                            } catch (e: Exception) {
                                viewModel.setError(ApiClientFactory.extractErrorMessage(e))
                            } finally {
                                processing = false
                            }
                        }
                    },
                    enabled = !processing && state.selectedClassId.isNotBlank(),
                    colors = ButtonDefaults.buttonColors(containerColor = TerracottaPrimary),
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(50.dp),
                ) {
                    if (processing) {
                        CircularProgressIndicator(
                            color = Color.White,
                            strokeWidth = 2.dp,
                            modifier = Modifier.size(20.dp),
                        )
                        Spacer(Modifier.size(8.dp))
                        Text("Detecting & Matching Faces...")
                    } else {
                        Icon(Icons.Default.CameraAlt, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.size(8.dp))
                        Text("Capture Class Photo & Mark Present", fontWeight = FontWeight.SemiBold)
                    }
                }
            }
        }

        if (state.errorMessage != null) {
            AttendAiCard(containerColor = DangerBg, borderColor = DangerBorder) {
                Text(state.errorMessage, color = DangerRed, fontSize = 13.sp)
            }
        }

        if (sessionDetail != null) {
            val presentRecs = sessionDetail.records.filter { it.status == "PRESENT" }
            val remainingRecs = sessionDetail.records.filter { it.status != "PRESENT" }

            AttendAiCard(containerColor = SuccessBg, borderColor = SuccessBorder) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        Icon(Icons.Default.CheckCircle, contentDescription = null, tint = SuccessGreen)
                        Text(
                            text = "${presentRecs.size} Marked PRESENT",
                            fontWeight = FontWeight.Bold,
                            color = SuccessGreen,
                            fontSize = 15.sp,
                        )
                    }
                    StatusPill(
                        text = "${remainingRecs.size} Remaining",
                        bgColor = Color.White,
                        textColor = TerracottaText,
                    )
                }

                if (presentRecs.isNotEmpty()) {
                    presentRecs.forEach { rec ->
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .background(Color.White, RoundedCornerShape(8.dp))
                                .padding(horizontal = 10.dp, vertical = 8.dp),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(
                                text = "${rec.rollNumber} — ${rec.fullName}",
                                fontSize = 13.sp,
                                fontWeight = FontWeight.Medium,
                                color = InkDark,
                            )
                            Text(
                                text = rec.matchScore?.let { String.format(Locale.US, "%.2f", it) } ?: "OK",
                                fontSize = 12.sp,
                                fontFamily = FontFamily.Monospace,
                                color = SuccessGreen,
                                fontWeight = FontWeight.Bold,
                            )
                        }
                    }
                }
            }

            if (remainingRecs.isNotEmpty()) {
                AttendAiCard {
                    Text(
                        text = "Remaining Students (Must Mark Individually)",
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 14.sp,
                        color = InkDark,
                    )
                    remainingRecs.forEach { rec ->
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .background(WarmPaper, RoundedCornerShape(10.dp))
                                .padding(10.dp),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    text = "${rec.rollNumber} — ${rec.fullName}",
                                    fontWeight = FontWeight.SemiBold,
                                    fontSize = 13.sp,
                                    color = InkDark,
                                )
                                Text(
                                    text = "${rec.status} • ${rec.verificationMethod}",
                                    fontSize = 11.sp,
                                    color = SlateMuted,
                                )
                            }
                            OutlinedButton(
                                onClick = {
                                    onVerifyRemainingStudent(rec.studentId, sessionDetail.id)
                                },
                            ) {
                                Icon(Icons.Default.Face, contentDescription = null, modifier = Modifier.size(15.dp))
                                Spacer(Modifier.size(4.dp))
                                Text("1:1 Scan", fontSize = 12.sp)
                            }
                        }
                    }
                }
            }
        }
    }
}

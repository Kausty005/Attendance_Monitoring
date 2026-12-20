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
import androidx.compose.material.icons.filled.AddAPhoto
import androidx.compose.material.icons.filled.Cameraswitch
import androidx.compose.material.icons.filled.PersonAdd
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import com.attendai.mobile.camera.captureUprightJpegBytes
import com.attendai.mobile.data.remote.ApiClientFactory
import com.attendai.mobile.ui.components.AttendAiCard
import com.attendai.mobile.ui.components.CameraXPreviewWithOverlay
import com.attendai.mobile.ui.components.DropdownSelector
import com.attendai.mobile.ui.theme.DangerBg
import com.attendai.mobile.ui.theme.DangerBorder
import com.attendai.mobile.ui.theme.DangerRed
import com.attendai.mobile.ui.theme.InkDark
import com.attendai.mobile.ui.theme.SlateMuted
import com.attendai.mobile.ui.theme.SuccessBg
import com.attendai.mobile.ui.theme.SuccessBorder
import com.attendai.mobile.ui.theme.SuccessGreen
import com.attendai.mobile.ui.theme.TerracottaPrimary
import com.attendai.mobile.ui.theme.WarmPaper
import com.attendai.mobile.viewmodel.AppUiState
import com.attendai.mobile.viewmodel.AttendAiViewModel
import kotlinx.coroutines.launch

@Composable
fun EnrollStudentScreen(
    state: AppUiState,
    viewModel: AttendAiViewModel,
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

    var newClassName by remember { mutableStateOf("") }
    var newAcademicYear by remember { mutableStateOf("2026-27") }
    var rollNumber by remember { mutableStateOf("") }
    var fullName by remember { mutableStateOf("") }
    var consentObtained by remember { mutableStateOf(true) }

    var lensFacing by remember { mutableIntStateOf(CameraSelector.LENS_FACING_FRONT) }
    var imageCapture by remember { mutableStateOf<ImageCapture?>(null) }
    val capturedPhotos = remember { mutableStateListOf<ByteArray>() }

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
        if (state.infoMessage != null) {
            AttendAiCard(containerColor = SuccessBg, borderColor = SuccessBorder) {
                Text(state.infoMessage, color = SuccessGreen, fontSize = 13.sp, fontWeight = FontWeight.Medium)
            }
        }
        if (state.errorMessage != null) {
            AttendAiCard(containerColor = DangerBg, borderColor = DangerBorder) {
                Text(state.errorMessage, color = DangerRed, fontSize = 13.sp)
            }
        }

        // Quick Create Class
        AttendAiCard {
            Text(
                text = "1. Classroom Setup",
                fontWeight = FontWeight.SemiBold,
                fontSize = 15.sp,
                color = InkDark,
            )
            DropdownSelector(
                label = "Active Class",
                items = state.classes,
                selectedItem = selectedClass,
                itemLabel = { "${it.name} (${it.academicYear})" },
                onSelect = { viewModel.selectClass(it.id) },
                placeholder = "No classes yet",
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                OutlinedTextField(
                    value = newClassName,
                    onValueChange = { newClassName = it },
                    label = { Text("New Class Name") },
                    placeholder = { Text("CS-401") },
                    singleLine = true,
                    modifier = Modifier.weight(1.4f),
                )
                OutlinedTextField(
                    value = newAcademicYear,
                    onValueChange = { newAcademicYear = it },
                    label = { Text("Year") },
                    singleLine = true,
                    modifier = Modifier.weight(1f),
                )
            }
            OutlinedButton(
                onClick = {
                    viewModel.createClass(newClassName, newAcademicYear)
                    newClassName = ""
                },
                enabled = !state.isBusy && newClassName.trim().length >= 2,
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text("Create Class")
            }
        }

        // Reference Face Capture Card
        AttendAiCard {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = "2. Capture Reference Face Photos (${capturedPhotos.size}/3)",
                    fontWeight = FontWeight.SemiBold,
                    fontSize = 15.sp,
                    color = InkDark,
                )
                OutlinedButton(
                    onClick = {
                        lensFacing = if (lensFacing == CameraSelector.LENS_FACING_FRONT) {
                            CameraSelector.LENS_FACING_BACK
                        } else {
                            CameraSelector.LENS_FACING_FRONT
                        }
                    },
                ) {
                    Icon(Icons.Default.Cameraswitch, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.size(4.dp))
                    Text(if (lensFacing == CameraSelector.LENS_FACING_FRONT) "Front" else "Back", fontSize = 12.sp)
                }
            }

            if (!hasCameraPermission) {
                Button(
                    onClick = { permissionLauncher.launch(Manifest.permission.CAMERA) },
                    colors = ButtonDefaults.buttonColors(containerColor = TerracottaPrimary),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text("Grant Camera Permission to Capture Photos")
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
                        modifier = Modifier.fillMaxSize(),
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Button(
                        onClick = {
                            val cap = imageCapture ?: return@Button
                            scope.launch {
                                try {
                                    val jpeg = captureUprightJpegBytes(
                                        cap,
                                        ContextCompat.getMainExecutor(context),
                                    )
                                    capturedPhotos.add(jpeg)
                                } catch (e: Exception) {
                                    viewModel.setError(ApiClientFactory.extractErrorMessage(e))
                                }
                            }
                        },
                        enabled = !state.isBusy && capturedPhotos.size < 3,
                        colors = ButtonDefaults.buttonColors(containerColor = TerracottaPrimary),
                        modifier = Modifier.weight(1f),
                    ) {
                        Icon(Icons.Default.AddAPhoto, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.size(6.dp))
                        Text("Snap Photo")
                    }
                    OutlinedButton(
                        onClick = { capturedPhotos.clear() },
                        enabled = capturedPhotos.isNotEmpty() && !state.isBusy,
                    ) {
                        Text("Clear")
                    }
                }
            }
        }

        // Create New Student + Enroll
        AttendAiCard {
            Text(
                text = "3A. Add & Enroll New Student",
                fontWeight = FontWeight.SemiBold,
                fontSize = 15.sp,
                color = InkDark,
            )
            OutlinedTextField(
                value = rollNumber,
                onValueChange = { rollNumber = it },
                label = { Text("Roll Number") },
                placeholder = { Text("24CS101") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = fullName,
                onValueChange = { fullName = it },
                label = { Text("Full Name") },
                placeholder = { Text("Rohan Deshmukh") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = "Biometric Consent Obtained",
                    fontSize = 13.sp,
                    color = SlateMuted,
                )
                Switch(
                    checked = consentObtained,
                    onCheckedChange = { consentObtained = it },
                )
            }
            Button(
                onClick = {
                    val photos = capturedPhotos.toList()
                    viewModel.createStudentAndEnroll(
                        classId = state.selectedClassId,
                        rollNumber = rollNumber,
                        fullName = fullName,
                        consentObtained = consentObtained,
                        referencePhotos = photos,
                    )
                    rollNumber = ""
                    fullName = ""
                    capturedPhotos.clear()
                },
                enabled = !state.isBusy &&
                    state.selectedClassId.isNotBlank() &&
                    rollNumber.isNotBlank() &&
                    fullName.trim().length >= 2,
                colors = ButtonDefaults.buttonColors(containerColor = InkDark),
                modifier = Modifier
                    .fillMaxWidth()
                    .height(48.dp),
            ) {
                Icon(Icons.Default.PersonAdd, contentDescription = null, modifier = Modifier.size(18.dp))
                Spacer(Modifier.size(8.dp))
                Text("Save Student & Enroll Embeddings")
            }
        }

        // Or Enroll Photos for Existing Student
        if (state.students.isNotEmpty()) {
            AttendAiCard {
                Text(
                    text = "3B. Add Photos to Existing Student",
                    fontWeight = FontWeight.SemiBold,
                    fontSize = 15.sp,
                    color = InkDark,
                )
                DropdownSelector(
                    label = "Existing Student",
                    items = state.students,
                    selectedItem = selectedStudent,
                    itemLabel = { "${it.rollNumber} — ${it.fullName} (${it.embeddingCount} emb)" },
                    onSelect = { viewModel.selectStudent(it.id) },
                )
                OutlinedButton(
                    onClick = {
                        val sid = selectedStudent?.id ?: return@OutlinedButton
                        val photos = capturedPhotos.toList()
                        viewModel.uploadPhotosForExistingStudent(sid, consentObtained, photos)
                        capturedPhotos.clear()
                    },
                    enabled = !state.isBusy && selectedStudent != null && capturedPhotos.isNotEmpty(),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text("Upload ${capturedPhotos.size} Captured Photo(s)")
                }
            }
        }
    }
}

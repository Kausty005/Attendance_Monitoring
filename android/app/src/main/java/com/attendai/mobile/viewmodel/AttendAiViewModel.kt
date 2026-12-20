package com.attendai.mobile.viewmodel

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.attendai.mobile.data.local.SessionStore
import com.attendai.mobile.data.model.AttendanceSessionDetailOut
import com.attendai.mobile.data.model.BiometricMetricsResponse
import com.attendai.mobile.data.model.ChallengeCreateRequest
import com.attendai.mobile.data.model.ChallengeResponse
import com.attendai.mobile.data.model.ClassAttendanceSummaryOut
import com.attendai.mobile.data.model.ClassroomCreate
import com.attendai.mobile.data.model.ClassroomOut
import com.attendai.mobile.data.model.DashboardMetricsOut
import com.attendai.mobile.data.model.LoginRequest
import com.attendai.mobile.data.model.StudentCreate
import com.attendai.mobile.data.model.StudentOut
import com.attendai.mobile.data.model.VerificationLogItem
import com.attendai.mobile.data.model.Verify1To1Response
import com.attendai.mobile.data.remote.ApiClientFactory
import com.attendai.mobile.data.remote.AttendAiApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody

data class AppUiState(
    val baseUrl: String = "",
    val isAuthenticated: Boolean = false,
    val userName: String = "",
    val userEmail: String = "",
    val userRole: String = "",
    val isBusy: Boolean = false,
    val healthStatus: String? = null,
    val errorMessage: String? = null,
    val infoMessage: String? = null,

    val classes: List<ClassroomOut> = emptyList(),
    val selectedClassId: String = "",
    val students: List<StudentOut> = emptyList(),
    val selectedStudentId: String = "",

    val activeChallenge: ChallengeResponse? = null,
    val challengeConsumed: Boolean = false,
    val activeSessionIdFor1To1: String? = null,
    val verificationResult: Verify1To1Response? = null,

    val lastClassroomPhotoSession: AttendanceSessionDetailOut? = null,
    val dashboard: DashboardMetricsOut? = null,
    val classSummary: ClassAttendanceSummaryOut? = null,

    val metrics: BiometricMetricsResponse? = null,
    val logs: List<VerificationLogItem> = emptyList(),
)

class AttendAiViewModel(application: Application) : AndroidViewModel(application) {
    private val sessionStore = SessionStore(application)
    private var api: AttendAiApi

    private val _uiState = MutableStateFlow(AppUiState())
    val uiState: StateFlow<AppUiState> = _uiState.asStateFlow()

    init {
        val stored = sessionStore.load()
        api = ApiClientFactory.create(stored.baseUrl) { sessionStore.load().accessToken }
        _uiState.value = AppUiState(
            baseUrl = stored.baseUrl,
            isAuthenticated = stored.isAuthenticated,
            userName = stored.userName.orEmpty(),
            userEmail = stored.userEmail.orEmpty(),
            userRole = stored.userRole.orEmpty(),
        )
        if (stored.isAuthenticated) {
            refreshAll()
        }
    }

    fun updateBaseUrl(url: String) {
        val normalized = SessionStore.normalizeUrl(url)
        sessionStore.saveBaseUrl(normalized)
        api = ApiClientFactory.create(normalized) { sessionStore.load().accessToken }
        _uiState.update { it.copy(baseUrl = normalized, healthStatus = null, errorMessage = null) }
    }

    fun clearMessages() {
        _uiState.update { it.copy(errorMessage = null, infoMessage = null) }
    }

    fun testConnection(urlInput: String) {
        updateBaseUrl(urlInput)
        viewModelScope.launch {
            _uiState.update { it.copy(isBusy = true, errorMessage = null, healthStatus = null) }
            try {
                val res = api.health()
                _uiState.update {
                    it.copy(
                        isBusy = false,
                        healthStatus = "Connected: ${res.service} (${res.status})",
                    )
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isBusy = false,
                        errorMessage = "Cannot reach ${_uiState.value.baseUrl}: ${ApiClientFactory.extractErrorMessage(e)}",
                    )
                }
            }
        }
    }

    fun login(urlInput: String, email: String, password: String) {
        updateBaseUrl(urlInput)
        viewModelScope.launch {
            _uiState.update { it.copy(isBusy = true, errorMessage = null, infoMessage = null) }
            try {
                val res = api.login(LoginRequest(email.trim(), password))
                sessionStore.saveAuth(
                    token = res.accessToken,
                    name = res.user.name,
                    email = res.user.email,
                    role = res.user.role,
                )
                _uiState.update {
                    it.copy(
                        isBusy = false,
                        isAuthenticated = true,
                        userName = res.user.name,
                        userEmail = res.user.email,
                        userRole = res.user.role,
                    )
                }
                refreshAll()
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isBusy = false,
                        errorMessage = ApiClientFactory.extractErrorMessage(e),
                    )
                }
            }
        }
    }

    fun logout() {
        sessionStore.clearAuth()
        _uiState.update {
            AppUiState(baseUrl = it.baseUrl)
        }
    }

    fun refreshAll() {
        viewModelScope.launch {
            _uiState.update { it.copy(isBusy = true, errorMessage = null) }
            try {
                val classList = api.getClasses()
                val currentClassId = _uiState.value.selectedClassId
                val effectiveClassId = if (classList.any { it.id == currentClassId }) {
                    currentClassId
                } else {
                    classList.firstOrNull()?.id.orEmpty()
                }
                val studentList = if (effectiveClassId.isNotEmpty()) {
                    api.getStudents(classId = effectiveClassId, statusFilter = "active")
                } else {
                    emptyList()
                }
                val currentStudentId = _uiState.value.selectedStudentId
                val effectiveStudentId = if (studentList.any { it.id == currentStudentId }) {
                    currentStudentId
                } else {
                    studentList.firstOrNull()?.id.orEmpty()
                }
                val metrics = api.getVerifyMetrics()
                val logs = api.getVerifyLogs(
                    classId = effectiveClassId.ifEmpty { null },
                    limit = 25,
                )
                val dashboard = try {
                    api.getDashboard()
                } catch (_: Exception) {
                    null
                }
                val classSummary = if (effectiveClassId.isNotEmpty()) {
                    try {
                        api.getClassSummary(effectiveClassId)
                    } catch (_: Exception) {
                        null
                    }
                } else {
                    null
                }
                _uiState.update {
                    it.copy(
                        isBusy = false,
                        classes = classList,
                        selectedClassId = effectiveClassId,
                        students = studentList,
                        selectedStudentId = effectiveStudentId,
                        dashboard = dashboard,
                        classSummary = classSummary,
                        metrics = metrics,
                        logs = logs,
                    )
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isBusy = false,
                        errorMessage = ApiClientFactory.extractErrorMessage(e),
                    )
                }
            }
        }
    }

    fun selectClass(classId: String) {
        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    selectedClassId = classId,
                    selectedStudentId = "",
                    activeChallenge = null,
                    challengeConsumed = false,
                    verificationResult = null,
                )
            }
            try {
                val studentList = api.getStudents(classId = classId, statusFilter = "active")
                val logs = api.getVerifyLogs(classId = classId, limit = 25)
                val summary = try {
                    api.getClassSummary(classId)
                } catch (_: Exception) {
                    null
                }
                _uiState.update {
                    it.copy(
                        students = studentList,
                        selectedStudentId = studentList.firstOrNull()?.id.orEmpty(),
                        activeSessionIdFor1To1 = null,
                        lastClassroomPhotoSession = null,
                        classSummary = summary,
                        logs = logs,
                    )
                }
            } catch (e: Exception) {
                _uiState.update { it.copy(errorMessage = ApiClientFactory.extractErrorMessage(e)) }
            }
        }
    }

    fun selectStudent(studentId: String) {
        _uiState.update {
            it.copy(
                selectedStudentId = studentId,
                verificationResult = null,
            )
        }
    }

    fun prepareIndividualCheckIn(studentId: String, sessionId: String? = null) {
        _uiState.update {
            it.copy(
                selectedStudentId = studentId,
                activeSessionIdFor1To1 = sessionId,
                verificationResult = null,
                errorMessage = null,
            )
        }
    }

    fun clearSessionTargetFor1To1() {
        _uiState.update { it.copy(activeSessionIdFor1To1 = null) }
    }

    suspend fun requestActiveChallenge(
        classId: String,
        studentId: String?,
    ): ChallengeResponse {
        val chal = api.createChallenge(
            ChallengeCreateRequest(
                studentId = studentId?.ifBlank { null },
                classId = classId.ifBlank { null },
                mode = "active",
            )
        )
        _uiState.update {
            it.copy(
                activeChallenge = chal,
                challengeConsumed = false,
                errorMessage = null,
            )
        }
        return chal
    }

    suspend fun submitVerificationFrames(
        classId: String,
        studentId: String?,
        rollNumber: String?,
        challengeId: String,
        sessionId: String?,
        framesJpeg: List<ByteArray>,
    ): Verify1To1Response {
        val textPlain = "text/plain".toMediaType()
        val jpegType = "image/jpeg".toMediaType()

        val classPart = classId.takeIf { it.isNotBlank() }?.toRequestBody(textPlain)
        val rollPart = rollNumber?.trim()?.takeIf { it.isNotEmpty() }?.toRequestBody(textPlain)
        val studentPart = if (rollPart == null) {
            studentId?.takeIf { it.isNotBlank() }?.toRequestBody(textPlain)
        } else {
            null
        }
        val challengePart = challengeId.toRequestBody(textPlain)
        val sessionPart = sessionId?.takeIf { it.isNotBlank() }?.toRequestBody(textPlain)
        val mirroredPart = "false".toRequestBody(textPlain)

        val frameParts = framesJpeg.mapIndexed { idx, bytes ->
            val body = bytes.toRequestBody(jpegType)
            MultipartBody.Part.createFormData("frames", "selfie_$idx.jpg", body)
        }

        val res = api.verify1To1(
            classId = classPart,
            studentId = studentPart,
            rollNumber = rollPart,
            challengeId = challengePart,
            sessionId = sessionPart,
            mirrored = mirroredPart,
            frames = frameParts,
        )
        _uiState.update {
            it.copy(
                challengeConsumed = true,
                verificationResult = res,
                errorMessage = null,
            )
        }
        refreshTelemetry()
        return res
    }

    suspend fun submitClassroomPhoto(
        classId: String,
        photosJpeg: List<ByteArray>,
    ): AttendanceSessionDetailOut {
        val textPlain = "text/plain".toMediaType()
        val jpegType = "image/jpeg".toMediaType()
        val classPart = classId.toRequestBody(textPlain)
        val photoParts = photosJpeg.mapIndexed { idx, bytes ->
            MultipartBody.Part.createFormData(
                "photos",
                "classroom_$idx.jpg",
                bytes.toRequestBody(jpegType),
            )
        }
        val detail = api.captureClassroomPhoto(classPart, photoParts)
        _uiState.update {
            it.copy(
                lastClassroomPhotoSession = detail,
                activeSessionIdFor1To1 = detail.id,
                errorMessage = null,
            )
        }
        refreshTelemetry()
        return detail
    }

    fun refreshTelemetry() {
        viewModelScope.launch {
            try {
                val classId = _uiState.value.selectedClassId.ifEmpty { null }
                val metrics = api.getVerifyMetrics()
                val logs = api.getVerifyLogs(classId = classId, limit = 25)
                val dashboard = try {
                    api.getDashboard()
                } catch (_: Exception) {
                    _uiState.value.dashboard
                }
                val summary = if (classId != null) {
                    try {
                        api.getClassSummary(classId)
                    } catch (_: Exception) {
                        _uiState.value.classSummary
                    }
                } else {
                    _uiState.value.classSummary
                }
                _uiState.update {
                    it.copy(
                        metrics = metrics,
                        logs = logs,
                        dashboard = dashboard,
                        classSummary = summary,
                    )
                }
            } catch (_: Exception) {
            }
        }
    }

    fun createClass(name: String, academicYear: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isBusy = true, errorMessage = null, infoMessage = null) }
            try {
                val created = api.createClass(
                    ClassroomCreate(
                        name = name.trim(),
                        academicYear = academicYear.trim(),
                    )
                )
                val all = api.getClasses()
                _uiState.update {
                    it.copy(
                        isBusy = false,
                        classes = all,
                        selectedClassId = created.id,
                        students = emptyList(),
                        selectedStudentId = "",
                        infoMessage = "Created class '${created.name}'.",
                    )
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(isBusy = false, errorMessage = ApiClientFactory.extractErrorMessage(e))
                }
            }
        }
    }

    fun createStudentAndEnroll(
        classId: String,
        rollNumber: String,
        fullName: String,
        consentObtained: Boolean,
        referencePhotos: List<ByteArray>,
    ) {
        viewModelScope.launch {
            _uiState.update { it.copy(isBusy = true, errorMessage = null, infoMessage = null) }
            try {
                val created = api.createStudent(
                    StudentCreate(
                        rollNumber = rollNumber.trim(),
                        fullName = fullName.trim(),
                        classId = classId,
                        consentObtained = consentObtained,
                    )
                )
                var enrolledMsg = "Added ${created.fullName} (${created.rollNumber})."
                if (referencePhotos.isNotEmpty() && consentObtained) {
                    val textPlain = "text/plain".toMediaType()
                    val jpegType = "image/jpeg".toMediaType()
                    val parts = referencePhotos.mapIndexed { idx, bytes ->
                        MultipartBody.Part.createFormData(
                            "files",
                            "ref_$idx.jpg",
                            bytes.toRequestBody(jpegType),
                        )
                    }
                    val uploadRes = api.uploadReferenceImages(
                        studentId = created.id,
                        consentConfirmed = "true".toRequestBody(textPlain),
                        files = parts,
                    )
                    enrolledMsg = uploadRes.message
                }
                val studentList = api.getStudents(classId = classId, statusFilter = "active")
                _uiState.update {
                    it.copy(
                        isBusy = false,
                        students = studentList,
                        selectedStudentId = created.id,
                        infoMessage = enrolledMsg,
                    )
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(isBusy = false, errorMessage = ApiClientFactory.extractErrorMessage(e))
                }
            }
        }
    }

    fun uploadPhotosForExistingStudent(
        studentId: String,
        consentConfirmed: Boolean,
        referencePhotos: List<ByteArray>,
    ) {
        viewModelScope.launch {
            _uiState.update { it.copy(isBusy = true, errorMessage = null, infoMessage = null) }
            try {
                val textPlain = "text/plain".toMediaType()
                val jpegType = "image/jpeg".toMediaType()
                val parts = referencePhotos.mapIndexed { idx, bytes ->
                    MultipartBody.Part.createFormData(
                        "files",
                        "ref_$idx.jpg",
                        bytes.toRequestBody(jpegType),
                    )
                }
                val res = api.uploadReferenceImages(
                    studentId = studentId,
                    consentConfirmed = consentConfirmed.toString().toRequestBody(textPlain),
                    files = parts,
                )
                val classId = _uiState.value.selectedClassId
                val studentList = if (classId.isNotEmpty()) {
                    api.getStudents(classId = classId, statusFilter = "active")
                } else {
                    _uiState.value.students
                }
                _uiState.update {
                    it.copy(
                        isBusy = false,
                        students = studentList,
                        infoMessage = res.message,
                    )
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(isBusy = false, errorMessage = ApiClientFactory.extractErrorMessage(e))
                }
            }
        }
    }

    fun setError(message: String) {
        _uiState.update { it.copy(errorMessage = message) }
    }
}

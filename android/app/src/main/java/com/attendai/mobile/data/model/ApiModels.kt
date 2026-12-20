package com.attendai.mobile.data.model

import com.google.gson.annotations.SerializedName

data class LoginRequest(
    val email: String,
    val password: String,
)

data class UserOut(
    val id: String,
    val name: String,
    val email: String,
    val role: String,
)

data class LoginResponse(
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String,
    val user: UserOut,
)

data class HealthResponse(
    val status: String,
    val service: String,
)

data class ClassroomOut(
    val id: String,
    val name: String,
    @SerializedName("academic_year") val academicYear: String,
    val rows: Int,
    val columns: Int,
    @SerializedName("student_count") val studentCount: Int = 0,
)

data class ClassroomCreate(
    val name: String,
    @SerializedName("academic_year") val academicYear: String,
    val rows: Int = 6,
    val columns: Int = 6,
)

data class StudentOut(
    val id: String,
    @SerializedName("roll_number") val rollNumber: String,
    @SerializedName("full_name") val fullName: String,
    @SerializedName("class_id") val classId: String,
    @SerializedName("class_name") val className: String? = null,
    val status: String,
    @SerializedName("consent_obtained") val consentObtained: Boolean,
    @SerializedName("embedding_count") val embeddingCount: Int = 0,
    @SerializedName("reference_image_count") val referenceImageCount: Int = 0,
    @SerializedName("created_at") val createdAt: String = "",
)

data class StudentCreate(
    @SerializedName("roll_number") val rollNumber: String,
    @SerializedName("full_name") val fullName: String,
    @SerializedName("class_id") val classId: String,
    @SerializedName("consent_obtained") val consentObtained: Boolean = true,
)

data class ReferenceUploadResponse(
    @SerializedName("student_id") val studentId: String,
    @SerializedName("embeddings_created") val embeddingsCreated: Int,
    val message: String,
)

data class ChallengeCreateRequest(
    @SerializedName("student_id") val studentId: String? = null,
    @SerializedName("class_id") val classId: String? = null,
    val mode: String = "active",
)

data class ChallengeResponse(
    @SerializedName("challenge_id") val challengeId: String,
    @SerializedName("challenge_type") val challengeType: String,
    val instruction: String,
    @SerializedName("expires_at") val expiresAt: String,
    @SerializedName("ttl_seconds") val ttlSeconds: Int,
)

data class Verify1To1Response(
    @SerializedName("log_id") val logId: String,
    @SerializedName("session_id") val sessionId: String? = null,
    @SerializedName("student_id") val studentId: String,
    @SerializedName("roll_number") val rollNumber: String,
    @SerializedName("full_name") val fullName: String,
    val decision: String,
    val verified: Boolean,
    @SerializedName("match_score") val matchScore: Double,
    @SerializedName("max_template_score") val maxTemplateScore: Double,
    @SerializedName("mean_template_score") val meanTemplateScore: Double,
    @SerializedName("threshold_used") val thresholdUsed: Double,
    @SerializedName("target_fpr") val targetFpr: Double,
    @SerializedName("liveness_passed") val livenessPassed: Boolean,
    @SerializedName("liveness_score") val livenessScore: Double,
    @SerializedName("challenge_type") val challengeType: String,
    @SerializedName("face_quality_score") val faceQualityScore: Double,
    @SerializedName("frames_analyzed") val framesAnalyzed: Int,
    @SerializedName("valid_face_frames") val validFaceFrames: Int,
    @SerializedName("processing_ms") val processingMs: Double,
    @SerializedName("attendance_marked") val attendanceMarked: Boolean,
    @SerializedName("rejection_reason") val rejectionReason: String? = null,
)

data class VerificationLogItem(
    val id: String,
    @SerializedName("student_id") val studentId: String,
    @SerializedName("roll_number") val rollNumber: String,
    @SerializedName("full_name") val fullName: String,
    @SerializedName("class_id") val classId: String,
    @SerializedName("class_name") val className: String,
    @SerializedName("session_id") val sessionId: String? = null,
    val decision: String,
    val verified: Boolean,
    @SerializedName("match_score") val matchScore: Double,
    @SerializedName("threshold_used") val thresholdUsed: Double,
    @SerializedName("liveness_passed") val livenessPassed: Boolean,
    @SerializedName("liveness_score") val livenessScore: Double,
    @SerializedName("challenge_type") val challengeType: String,
    @SerializedName("face_quality_score") val faceQualityScore: Double,
    @SerializedName("frames_analyzed") val framesAnalyzed: Int,
    @SerializedName("processing_ms") val processingMs: Double,
    @SerializedName("rejection_reason") val rejectionReason: String? = null,
    @SerializedName("created_at") val createdAt: String,
)

data class CalibrationReport(
    val dataset: String,
    @SerializedName("pairs_evaluated") val pairsEvaluated: Int,
    @SerializedName("roc_auc") val rocAuc: Double,
    val eer: Double,
    @SerializedName("configured_threshold") val configuredThreshold: Double,
    @SerializedName("configured_threshold_fpr") val configuredThresholdFpr: Double,
    @SerializedName("configured_threshold_tpr") val configuredThresholdTpr: Double,
    @SerializedName("passes_target_fpr") val passesTargetFpr: Boolean,
)

data class BiometricMetricsResponse(
    @SerializedName("total_attempts") val totalAttempts: Int,
    @SerializedName("verified_count") val verifiedCount: Int,
    @SerializedName("rejected_mismatch_count") val rejectedMismatchCount: Int,
    @SerializedName("rejected_spoof_count") val rejectedSpoofCount: Int,
    @SerializedName("rejected_quality_count") val rejectedQualityCount: Int,
    @SerializedName("spoof_block_rate") val spoofBlockRate: Double,
    @SerializedName("avg_match_score_verified") val avgMatchScoreVerified: Double? = null,
    @SerializedName("avg_liveness_score") val avgLivenessScore: Double? = null,
    @SerializedName("configured_threshold") val configuredThreshold: Double,
    @SerializedName("target_fpr") val targetFpr: Double,
    @SerializedName("calibration_report") val calibrationReport: CalibrationReport? = null,
)

data class AttendanceSessionSummaryOut(
    val id: String,
    @SerializedName("class_id") val classId: String,
    @SerializedName("class_name") val className: String,
    @SerializedName("teacher_id") val teacherId: String,
    @SerializedName("teacher_name") val teacherName: String,
    @SerializedName("capture_timestamp") val captureTimestamp: String,
    @SerializedName("processing_status") val processingStatus: String,
    @SerializedName("processing_progress") val processingProgress: Int,
    @SerializedName("processing_stage") val processingStage: String? = null,
    @SerializedName("approval_status") val approvalStatus: String,
    @SerializedName("total_students") val totalStudents: Int,
    @SerializedName("present_count") val presentCount: Int,
    @SerializedName("unverified_count") val unverifiedCount: Int,
    @SerializedName("absent_count") val absentCount: Int,
    @SerializedName("unknown_faces_count") val unknownFacesCount: Int = 0,
    @SerializedName("processing_duration_sec") val processingDurationSec: Double? = null,
)

data class AttendanceRecordOut(
    val id: String,
    @SerializedName("session_id") val sessionId: String,
    @SerializedName("student_id") val studentId: String,
    @SerializedName("roll_number") val rollNumber: String,
    @SerializedName("full_name") val fullName: String,
    val status: String,
    @SerializedName("match_score") val matchScore: Double? = null,
    @SerializedName("detection_confidence") val detectionConfidence: Double? = null,
    @SerializedName("face_quality_score") val faceQualityScore: Double? = null,
    @SerializedName("frame_observations") val frameObservations: Int = 0,
    @SerializedName("verification_method") val verificationMethod: String,
    @SerializedName("liveness_passed") val livenessPassed: Boolean? = null,
    @SerializedName("liveness_score") val livenessScore: Double? = null,
    @SerializedName("evidence_summary") val evidenceSummary: String? = null,
)

data class AttendanceSessionDetailOut(
    val id: String,
    @SerializedName("class_id") val classId: String,
    @SerializedName("class_name") val className: String,
    @SerializedName("teacher_name") val teacherName: String,
    @SerializedName("capture_timestamp") val captureTimestamp: String,
    @SerializedName("processing_status") val processingStatus: String,
    @SerializedName("total_students") val totalStudents: Int,
    @SerializedName("present_count") val presentCount: Int,
    @SerializedName("unverified_count") val unverifiedCount: Int,
    @SerializedName("absent_count") val absentCount: Int,
    @SerializedName("unknown_faces_count") val unknownFacesCount: Int = 0,
    @SerializedName("processing_duration_sec") val processingDurationSec: Double? = null,
    val records: List<AttendanceRecordOut> = emptyList(),
)

data class DashboardMetricsOut(
    @SerializedName("total_students") val totalStudents: Int,
    @SerializedName("present_today") val presentToday: Int,
    @SerializedName("absent_confirmed_today") val absentConfirmedToday: Int,
    @SerializedName("unverified_today") val unverifiedToday: Int,
    @SerializedName("overall_attendance_percentage") val overallAttendancePercentage: Double,
    @SerializedName("recent_sessions") val recentSessions: List<AttendanceSessionSummaryOut> = emptyList(),
    @SerializedName("classes_overview") val classesOverview: List<ClassroomOut> = emptyList(),
)

data class StudentAttendanceStatOut(
    @SerializedName("student_id") val studentId: String,
    @SerializedName("roll_number") val rollNumber: String,
    @SerializedName("full_name") val fullName: String,
    @SerializedName("embedding_count") val embeddingCount: Int = 0,
    @SerializedName("sessions_total") val sessionsTotal: Int = 0,
    @SerializedName("sessions_present") val sessionsPresent: Int = 0,
    @SerializedName("sessions_unverified") val sessionsUnverified: Int = 0,
    @SerializedName("sessions_absent") val sessionsAbsent: Int = 0,
    @SerializedName("attendance_percentage") val attendancePercentage: Double = 0.0,
    @SerializedName("latest_status") val latestStatus: String? = null,
    @SerializedName("latest_verification_method") val latestVerificationMethod: String? = null,
)

data class ClassAttendanceSummaryOut(
    @SerializedName("class_id") val classId: String,
    @SerializedName("class_name") val className: String,
    @SerializedName("academic_year") val academicYear: String,
    @SerializedName("total_students") val totalStudents: Int,
    @SerializedName("total_sessions") val totalSessions: Int,
    @SerializedName("overall_attendance_percentage") val overallAttendancePercentage: Double,
    @SerializedName("present_today") val presentToday: Int,
    @SerializedName("unverified_today") val unverifiedToday: Int,
    @SerializedName("absent_today") val absentToday: Int,
    @SerializedName("latest_session") val latestSession: AttendanceSessionSummaryOut? = null,
    val students: List<StudentAttendanceStatOut> = emptyList(),
)

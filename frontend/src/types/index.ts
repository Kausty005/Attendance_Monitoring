export type UserRole = 'admin' | 'teacher' | 'student'

export interface User {
  id: string
  name: string
  email: string
  role: UserRole
}

export interface LoginResponse {
  access_token: string
  token_type: string
  user: User
}

export interface Classroom {
  id: string
  name: string
  academic_year: string
  rows: number
  columns: number
  camera_calibration: CameraCalibration | null
  student_count: number
}

export interface CameraCalibration {
  homography_points?: Array<{ x: number; y: number }>
  roi?: { x: number; y: number; width: number; height: number }
  notes?: string
}

export type StudentStatus = 'active' | 'inactive'

export interface Student {
  id: string
  roll_number: string
  full_name: string
  class_id: string
  class_name?: string
  status: StudentStatus
  consent_obtained: boolean
  embedding_count: number
  reference_image_count: number
  created_at: string
}

export interface StudentAttendanceHistoryItem {
  session_id: string
  capture_timestamp: string
  class_name: string
  status: AttendanceStatus
  match_score: number | null
  verification_method: string
}

export interface SeatAssignment {
  id?: string
  student_id: string | null
  student_name?: string | null
  roll_number?: string | null
  row_number: number
  seat_number: number
}

export interface SeatingConfig {
  class_id: string
  class_name: string
  rows: number
  columns: number
  camera_calibration: CameraCalibration | null
  seats: SeatAssignment[]
}

export type ProcessingStatus =
  | 'queued'
  | 'processing'
  | 'completed'
  | 'failed'

export type ApprovalStatus = 'pending_review' | 'approved'

export type AttendanceStatus = 'PRESENT' | 'UNVERIFIED' | 'ABSENT'

export interface DetectionOverlayBox {
  track_id: number
  bbox: [number, number, number, number] // normalized 0..1 [x1, y1, x2, y2]
  student_id: string | null
  student_name: string | null
  roll_number: string | null
  detection_confidence: number
  similarity_score: number | null
  face_quality_score: number
  status: 'matched' | 'uncertain' | 'unknown' | 'duplicate'
  seat_label: string | null
  seat_match: boolean | null
}

export interface AttendanceRecord {
  id: string
  session_id: string
  student_id: string
  roll_number: string
  full_name: string
  status: AttendanceStatus
  match_score: number | null
  detection_confidence: number | null
  face_quality_score: number | null
  frame_observations: number
  verification_method: string
  seat_expected: string | null
  seat_observed: string | null
  seat_consistent: boolean | null
  duplicate_warning: boolean
  liveness_passed?: boolean | null
  liveness_score?: number | null
  liveness_challenge?: string | null
  evidence_summary: string | null
  face_crop_url: string | null
  reviewed_by: string | null
  reviewed_at: string | null
}

export interface UnknownFaceCluster {
  track_id: number
  detection_confidence: number
  face_quality_score: number
  best_candidate_name: string | null
  best_candidate_similarity: number | null
  bbox: [number, number, number, number]
  crop_url: string | null
  seat_observed: string | null
}

export interface AttendanceSessionSummary {
  id: string
  class_id: string
  class_name: string
  teacher_id: string
  teacher_name: string
  capture_timestamp: string
  processing_status: ProcessingStatus
  processing_progress: number
  processing_stage: string | null
  error_message: string | null
  approval_status: ApprovalStatus
  total_students: number
  present_count: number
  unverified_count: number
  absent_count: number
  unknown_faces_count: number
  duplicate_warnings_count: number
  processing_duration_sec: number | null
}

export interface AttendanceSessionDetail extends AttendanceSessionSummary {
  preview_frame_url: string | null
  detections: DetectionOverlayBox[]
  records: AttendanceRecord[]
  unknown_faces: UnknownFaceCluster[]
}

export interface DashboardMetrics {
  total_students: number
  present_today: number
  absent_confirmed_today: number
  unverified_today: number
  overall_attendance_percentage: number
  recent_sessions: AttendanceSessionSummary[]
  attendance_trends: Array<{
    date: string
    present_rate: number
    present: number
    unverified: number
    absent: number
  }>
  classes_overview: Classroom[]
}

export interface StudentAttendanceStat {
  student_id: string
  roll_number: string
  full_name: string
  embedding_count: number
  sessions_total: number
  sessions_present: number
  sessions_unverified: number
  sessions_absent: number
  attendance_percentage: number
  latest_status: AttendanceStatus | null
  latest_verification_method: string | null
}

export interface ClassAttendanceSummary {
  class_id: string
  class_name: string
  academic_year: string
  total_students: number
  total_sessions: number
  overall_attendance_percentage: number
  present_today: number
  unverified_today: number
  absent_today: number
  latest_session: AttendanceSessionSummary | null
  students: StudentAttendanceStat[]
}

export interface LivenessChallengeResponse {
  challenge_id: string
  challenge_type: 'turn_left' | 'turn_right' | 'nod' | 'blink' | 'passive'
  instruction: string
  expires_at: string
  ttl_seconds: number
}

export interface Verify1To1Response {
  log_id: string
  session_id: string | null
  student_id: string
  roll_number: string
  full_name: string
  decision: 'VERIFIED' | 'REJECTED_MISMATCH' | 'REJECTED_SPOOF' | 'REJECTED_QUALITY'
  verified: boolean
  match_score: number
  max_template_score: number
  mean_template_score: number
  threshold_used: number
  target_fpr: number
  liveness_passed: boolean
  liveness_score: number
  challenge_type: string
  liveness_details: Record<string, unknown>
  face_quality_score: number
  frames_analyzed: number
  valid_face_frames: number
  processing_ms: number
  attendance_marked: boolean
  rejection_reason: string | null
}

export interface VerificationLogItem {
  id: string
  student_id: string
  roll_number: string
  full_name: string
  class_id: string
  class_name: string
  session_id: string | null
  decision: 'VERIFIED' | 'REJECTED_MISMATCH' | 'REJECTED_SPOOF' | 'REJECTED_QUALITY'
  verified: boolean
  match_score: number
  threshold_used: number
  liveness_passed: boolean
  liveness_score: number
  challenge_type: string
  face_quality_score: number
  frames_analyzed: number
  processing_ms: number
  rejection_reason: string | null
  created_at: string
}

export interface CalibrationReport {
  dataset: string
  pairs_evaluated: number
  genuine_pairs: number
  impostor_pairs: number
  detection_rate: number
  roc_auc: number
  eer: number
  target_fpr: number
  recommended_threshold: number
  achieved_fpr_at_recommended: number
  achieved_tpr_at_recommended: number
  achieved_frr_at_recommended: number
  configured_threshold: number
  configured_threshold_fpr: number
  configured_threshold_tpr: number
  passes_target_fpr: boolean
  generated_at: string
}

export interface BiometricMetricsResponse {
  total_attempts: number
  verified_count: number
  rejected_mismatch_count: number
  rejected_spoof_count: number
  rejected_quality_count: number
  spoof_block_rate: number
  avg_match_score_verified: number | null
  avg_liveness_score: number | null
  configured_threshold: number
  target_fpr: number
  calibration_report: CalibrationReport | null
}

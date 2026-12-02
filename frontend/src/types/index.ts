export type UserRole = 'admin' | 'teacher'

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

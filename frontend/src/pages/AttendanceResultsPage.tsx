import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import {
  XCircle,
  HelpCircle,
  AlertTriangle,
  ShieldCheck,
  Eye,
  ArrowLeft,
  UserCheck,
  UserX,
} from 'lucide-react'
import { apiRequest, getStoredToken } from '@/lib/api'
import { formatDateTime } from '@/lib/utils'
import type { AttendanceSessionDetail, AttendanceStatus } from '@/types'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'

export function AttendanceResultsPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [showOverlay, setShowOverlay] = useState(true)
  const [filterStatus, setFilterStatus] = useState<string>('all')

  const sessionQuery = useQuery({
    queryKey: ['attendance-session', sessionId],
    enabled: Boolean(sessionId),
    queryFn: () =>
      apiRequest<AttendanceSessionDetail>(`/attendance/${sessionId}`),
  })

  const reviewMutation = useMutation({
    mutationFn: ({
      recordId,
      status,
    }: {
      recordId: string
      status: AttendanceStatus
    }) =>
      apiRequest(`/attendance/${recordId}/review`, {
        method: 'PATCH',
        body: { status },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['attendance-session', sessionId],
      })
      queryClient.invalidateQueries({ queryKey: ['dashboard-metrics'] })
    },
  })

  const approveMutation = useMutation({
    mutationFn: () =>
      apiRequest(`/attendance/${sessionId}/approve`, {
        method: 'POST',
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['attendance-session', sessionId],
      })
      queryClient.invalidateQueries({ queryKey: ['dashboard-metrics'] })
    },
  })

  if (sessionQuery.isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-96 w-full" />
      </div>
    )
  }

  const session = sessionQuery.data
  if (!session) {
    return (
      <Card>
        <CardContent className="py-12 text-center">
          <AlertTriangle className="mx-auto h-9 w-9 text-[#B45309] mb-2" />
          <p className="text-base font-semibold text-[#141413]">
            Session not found
          </p>
          <Button
            variant="secondary"
            className="mt-4"
            onClick={() => navigate('/')}
          >
            Back to Dashboard
          </Button>
        </CardContent>
      </Card>
    )
  }

  const token = getStoredToken()
  const authImageUrl = (url: string | null) => {
    if (!url) return null
    if (!token) return url
    const sep = url.includes('?') ? '&' : '?'
    return `${url}${sep}token=${encodeURIComponent(token)}`
  }

  const filteredRecords = session.records.filter((r) =>
    filterStatus === 'all' ? true : r.status === filterStatus
  )

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className="space-y-6"
    >
      {/* Top Bar */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <button
            type="button"
            onClick={() => navigate('/')}
            className="mb-1 inline-flex items-center gap-1 text-xs font-medium text-[#5C5852] hover:text-[#141413] cursor-pointer"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Dashboard
          </button>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold tracking-tight text-[#141413]">
              {session.class_name} — Recognition Review
            </h1>
            <Badge
              variant={
                session.approval_status === 'approved' ? 'success' : 'warning'
              }
            >
              {session.approval_status === 'approved'
                ? 'Approved'
                : 'Pending Teacher Approval'}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-[#5C5852]">
            Captured {formatDateTime(session.capture_timestamp)}
            {session.processing_duration_sec !== null &&
              ` · Processed in ${session.processing_duration_sec.toFixed(1)}s`}
          </p>
        </div>

        <Button
          variant="primary"
          size="lg"
          disabled={
            session.approval_status === 'approved' || approveMutation.isPending
          }
          onClick={() => approveMutation.mutate()}
        >
          <ShieldCheck className="h-4 w-4" />
          {session.approval_status === 'approved'
            ? 'Session Approved'
            : approveMutation.isPending
            ? 'Approving...'
            : 'Approve Attendance Session'}
        </Button>
      </div>

      {/* Summary Counts */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-[#5C5852]">Present</p>
            <p className="mt-1 text-2xl font-bold tabular-nums text-[#15803D]">
              {session.present_count}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-[#5C5852]">Unverified</p>
            <p className="mt-1 text-2xl font-bold tabular-nums text-[#B45309]">
              {session.unverified_count}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-[#5C5852]">Absent</p>
            <p className="mt-1 text-2xl font-bold tabular-nums text-[#B91C1C]">
              {session.absent_count}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-[#5C5852]">Unknown Faces</p>
            <p className="mt-1 text-2xl font-bold tabular-nums text-[#141413]">
              {session.unknown_faces_count}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-[#5C5852]">Duplicate Alerts</p>
            <p className="mt-1 text-2xl font-bold tabular-nums text-[#C2410C]">
              {session.duplicate_warnings_count}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Classroom Preview + Face Detection Overlay */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle>Classroom Frame &amp; Detection Overlay</CardTitle>
            <CardDescription>
              SCRFD bounding boxes &amp; ArcFace identity matching on best
              selected frame
            </CardDescription>
          </div>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setShowOverlay((v) => !v)}
          >
            <Eye className="h-4 w-4" />
            {showOverlay ? 'Hide Overlay' : 'Show Overlay'}
          </Button>
        </CardHeader>
        <CardContent>
          {session.preview_frame_url ? (
            <div className="relative mx-auto max-w-4xl overflow-hidden rounded-xl border border-[#E6DDD1] bg-[#141413]">
              <img
                src={authImageUrl(session.preview_frame_url) || ''}
                alt="Classroom best frame"
                className="w-full h-auto block"
              />
              {showOverlay &&
                session.detections.map((det) => {
                  const [x1, y1, x2, y2] = det.bbox
                  const color =
                    det.status === 'matched'
                      ? '#16A34A'
                      : det.status === 'duplicate'
                      ? '#EA580C'
                      : det.status === 'uncertain'
                      ? '#D97706'
                      : '#DC2626'
                  return (
                    <div
                      key={det.track_id}
                      style={{
                        left: `${x1 * 100}%`,
                        top: `${y1 * 100}%`,
                        width: `${(x2 - x1) * 100}%`,
                        height: `${(y2 - y1) * 100}%`,
                        borderColor: color,
                      }}
                      className="absolute border-2 rounded-xs pointer-events-none"
                    >
                      <span
                        style={{ backgroundColor: color }}
                        className="absolute -top-5 left-0 whitespace-nowrap rounded-xs px-1.5 py-0.5 text-[10px] font-semibold text-white"
                      >
                        {det.student_name
                          ? `${det.student_name} (${(
                              (det.similarity_score ?? 0) * 100
                            ).toFixed(0)}%)`
                          : `Unknown #${det.track_id}`}
                      </span>
                    </div>
                  )
                })}
            </div>
          ) : (
            <div className="rounded-lg border border-dashed border-[#D6CBBF] bg-[#FAF7F2] py-10 text-center text-sm text-[#5C5852]">
              Preview frame unavailable.
            </div>
          )}
        </CardContent>
      </Card>

      {/* Per-student Recognition Evidence Table */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Student Attendance &amp; Evidence</CardTitle>
            <CardDescription>
              Unrecognized students remain Unverified until you confirm or mark
              absent.
            </CardDescription>
          </div>
          <div className="flex flex-wrap gap-2">
            {['all', 'PRESENT', 'UNVERIFIED', 'ABSENT'].map((st) => (
              <Button
                key={st}
                size="sm"
                variant={filterStatus === st ? 'dark' : 'secondary'}
                onClick={() => setFilterStatus(st)}
              >
                {st === 'all' ? 'All' : st}
              </Button>
            ))}
          </div>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[#E6DDD1] text-xs font-semibold uppercase tracking-wider text-[#5C5852]">
                  <th className="py-3 pr-4">Student</th>
                  <th className="py-3 pr-4">Status</th>
                  <th className="py-3 pr-4">Similarity (ArcFace)</th>
                  <th className="py-3 pr-4">Detection / Quality</th>
                  <th className="py-3 pr-4">Seating Check</th>
                  <th className="py-3 pr-4">Evidence</th>
                  <th className="py-3 text-right">Review</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EFE7DC]">
                {filteredRecords.map((rec) => (
                  <tr key={rec.id} className="hover:bg-[#FAF7F2]">
                    <td className="py-3 pr-4">
                      <p className="font-semibold text-[#141413]">
                        {rec.full_name}
                      </p>
                      <p className="text-xs font-mono text-[#5C5852]">
                        {rec.roll_number}
                      </p>
                    </td>
                    <td className="py-3 pr-4">
                      <div className="flex items-center gap-1.5">
                        <Badge
                          variant={
                            rec.status === 'PRESENT'
                              ? 'success'
                              : rec.status === 'ABSENT'
                              ? 'danger'
                              : 'warning'
                          }
                        >
                          {rec.status}
                        </Badge>
                        {rec.duplicate_warning && (
                          <Badge variant="orange">Duplicate</Badge>
                        )}
                      </div>
                    </td>
                    <td className="py-3 pr-4 font-mono text-xs tabular-nums text-[#141413]">
                      {rec.match_score !== null
                        ? `${(rec.match_score * 100).toFixed(1)}%`
                        : '—'}
                    </td>
                    <td className="py-3 pr-4 text-xs text-[#5C5852] tabular-nums">
                      <div>
                        Det:{' '}
                        {rec.detection_confidence !== null
                          ? `${(rec.detection_confidence * 100).toFixed(0)}%`
                          : '—'}
                      </div>
                      <div>
                        Qual:{' '}
                        {rec.face_quality_score !== null
                          ? `${(rec.face_quality_score * 100).toFixed(0)}%`
                          : '—'}{' '}
                        ({rec.frame_observations}f)
                      </div>
                    </td>
                    <td className="py-3 pr-4 text-xs">
                      {rec.seat_expected ? (
                        <Badge
                          variant={
                            rec.seat_consistent === true
                              ? 'success'
                              : rec.seat_consistent === false
                              ? 'warning'
                              : 'muted'
                          }
                        >
                          Exp {rec.seat_expected}
                          {rec.seat_observed
                            ? ` · Obs ${rec.seat_observed}`
                            : ''}
                        </Badge>
                      ) : (
                        <span className="text-[#78716C]">Unassigned</span>
                      )}
                    </td>
                    <td className="py-3 pr-4 text-xs text-[#5C5852] max-w-xs">
                      {rec.evidence_summary || rec.verification_method}
                    </td>
                    <td className="py-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <Button
                          variant="success"
                          size="sm"
                          disabled={reviewMutation.isPending}
                          onClick={() =>
                            reviewMutation.mutate({
                              recordId: rec.id,
                              status: 'PRESENT',
                            })
                          }
                          title="Confirm Present"
                        >
                          <UserCheck className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          variant="warning"
                          size="sm"
                          disabled={reviewMutation.isPending}
                          onClick={() =>
                            reviewMutation.mutate({
                              recordId: rec.id,
                              status: 'UNVERIFIED',
                            })
                          }
                          title="Mark Unverified"
                        >
                          <HelpCircle className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          variant="danger"
                          size="sm"
                          disabled={reviewMutation.isPending}
                          onClick={() =>
                            reviewMutation.mutate({
                              recordId: rec.id,
                              status: 'ABSENT',
                            })
                          }
                          title="Confirm Absent"
                        >
                          <UserX className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {/* Unknown Faces Panel */}
      {session.unknown_faces.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <XCircle className="h-5 w-5 text-[#B91C1C]" />
              Unmatched / Unknown Face Tracks ({session.unknown_faces.length})
            </CardTitle>
            <CardDescription>
              Faces detected in classroom video that did not meet the calibrated
              ArcFace similarity threshold.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {session.unknown_faces.map((uf) => (
              <div
                key={uf.track_id}
                className="flex items-center gap-3 rounded-xl border border-[#E6DDD1] bg-[#FAF7F2] p-3"
              >
                {uf.crop_url ? (
                  <img
                    src={authImageUrl(uf.crop_url) || ''}
                    alt={`Unknown #${uf.track_id}`}
                    className="h-14 w-14 rounded-lg object-cover border border-[#D6CBBF]"
                  />
                ) : (
                  <div className="flex h-14 w-14 items-center justify-center rounded-lg bg-[#EFE7DC] text-xs font-semibold text-[#5C5852]">
                    #{uf.track_id}
                  </div>
                )}
                <div className="min-w-0 text-xs">
                  <p className="font-semibold text-[#141413]">
                    Track #{uf.track_id}
                  </p>
                  <p className="text-[#5C5852] tabular-nums">
                    Quality: {(uf.face_quality_score * 100).toFixed(0)}%
                  </p>
                  {uf.best_candidate_name && (
                    <p className="truncate font-medium text-[#B45309]">
                      Closest: {uf.best_candidate_name} (
                      {((uf.best_candidate_similarity ?? 0) * 100).toFixed(0)}%)
                    </p>
                  )}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </motion.div>
  )
}

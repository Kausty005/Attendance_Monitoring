import React, { useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import {
  Camera,
  CheckCircle2,
  ShieldCheck,
  ShieldAlert,
  AlertCircle,
  RotateCcw,
  ScanFace,
  Smartphone,
  Upload,
  Sparkles,
  Activity,
  Lock,
} from 'lucide-react'
import { apiRequest } from '@/lib/api'
import { formatDateTime } from '@/lib/utils'
import type {
  BiometricMetricsResponse,
  Classroom,
  LivenessChallengeResponse,
  Student,
  VerificationLogItem,
  Verify1To1Response,
} from '@/types'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'

const BURST_FRAMES = 6
const FRAME_INTERVAL_MS = 420

export function VerifyCheckInPage() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const queryClient = useQueryClient()

  const videoRef = useRef<HTMLVideoElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)

  const [selectedClassId, setSelectedClassId] = useState(
    () => searchParams.get('classId') || ''
  )
  const [selectedStudentId, setSelectedStudentId] = useState(
    () => searchParams.get('studentId') || ''
  )
  const [linkedSessionId, setLinkedSessionId] = useState(
    () => searchParams.get('sessionId') || ''
  )
  const [rollNumberInput, setRollNumberInput] = useState('')

  const [cameraActive, setCameraActive] = useState(false)
  const [capturing, setCapturing] = useState(false)
  const [captureProgress, setCaptureProgress] = useState(0)
  const [submitting, setSubmitting] = useState(false)

  const [activeChallenge, setActiveChallenge] =
    useState<LivenessChallengeResponse | null>(null)
  const [challengeConsumed, setChallengeConsumed] = useState(false)
  const [result, setResult] = useState<Verify1To1Response | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const classesQuery = useQuery({
    queryKey: ['classes'],
    queryFn: () => apiRequest<Classroom[]>('/classes'),
  })

  const effectiveClassId = selectedClassId || classesQuery.data?.[0]?.id || ''

  const studentsQuery = useQuery({
    queryKey: ['students', effectiveClassId],
    enabled: Boolean(effectiveClassId),
    queryFn: () =>
      apiRequest<Student[]>(
        `/students?class_id=${encodeURIComponent(effectiveClassId)}&status_filter=active`
      ),
  })

  const effectiveStudentId =
    selectedStudentId || studentsQuery.data?.[0]?.id || ''

  const metricsQuery = useQuery({
    queryKey: ['verify-metrics'],
    queryFn: () => apiRequest<BiometricMetricsResponse>('/verify/metrics'),
  })

  const logsQuery = useQuery({
    queryKey: ['verify-logs', effectiveClassId],
    queryFn: () =>
      apiRequest<VerificationLogItem[]>(
        `/verify/logs?limit=12${effectiveClassId ? `&class_id=${encodeURIComponent(effectiveClassId)}` : ''}`
      ),
  })

  useEffect(() => {
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop())
        streamRef.current = null
      }
    }
  }, [])

  const stopCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop())
      streamRef.current = null
    }
    setCameraActive(false)
  }

  const startFrontCamera = async () => {
    setErrorMsg(null)
    if (!navigator.mediaDevices?.getUserMedia) {
      setErrorMsg(
        'Camera API is unavailable here. Use HTTPS/localhost or upload selfie burst images below.'
      )
      return
    }
    try {
      stopCamera()
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: 'user' },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      })
      streamRef.current = stream
      if (videoRef.current) {
        videoRef.current.srcObject = stream
        await videoRef.current.play()
      }
      setCameraActive(true)
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : 'Could not open front camera. Check browser permissions.'
      )
    }
  }

  const requestChallenge = async (): Promise<LivenessChallengeResponse> => {
    const chal = await apiRequest<LivenessChallengeResponse>('/verify/challenge', {
      method: 'POST',
      body: {
        student_id: effectiveStudentId || null,
        class_id: effectiveClassId || null,
        mode: 'active',
      },
    })
    setActiveChallenge(chal)
    setChallengeConsumed(false)
    return chal
  }

  const captureFrameBlob = (videoEl: HTMLVideoElement): Promise<Blob | null> => {
    return new Promise((resolve) => {
      const vw = videoEl.videoWidth || 640
      const vh = videoEl.videoHeight || 480
      const canvas = document.createElement('canvas')
      canvas.width = vw
      canvas.height = vh
      const ctx = canvas.getContext('2d')
      if (!ctx) {
        resolve(null)
        return
      }
      // Mirror horizontally to match the front-camera preview orientation
      ctx.translate(vw, 0)
      ctx.scale(-1, 1)
      ctx.drawImage(videoEl, 0, 0, vw, vh)
      canvas.toBlob((blob) => resolve(blob), 'image/jpeg', 0.92)
    })
  }

  const handleRunLiveVerification = async () => {
    setErrorMsg(null)
    setResult(null)

    if (!effectiveClassId) {
      setErrorMsg('Please select a class.')
      return
    }
    if (!effectiveStudentId && !rollNumberInput.trim()) {
      setErrorMsg('Select a student or enter a roll number for 1:1 matching.')
      return
    }
    if (!cameraActive || !videoRef.current) {
      setErrorMsg('Activate the front camera before starting 1:1 verification.')
      return
    }

    try {
      setCapturing(true)
      setCaptureProgress(5)

      const chal = await requestChallenge()
      // Give the user a short moment to read the liveness instruction
      await new Promise((r) => setTimeout(r, 700))

      const capturedBlobs: Blob[] = []
      for (let i = 0; i < BURST_FRAMES; i++) {
        const blob = await captureFrameBlob(videoRef.current)
        if (blob) capturedBlobs.push(blob)
        setCaptureProgress(Math.round(((i + 1) / BURST_FRAMES) * 85))
        if (i < BURST_FRAMES - 1) {
          await new Promise((r) => setTimeout(r, FRAME_INTERVAL_MS))
        }
      }

      setCapturing(false)
      setSubmitting(true)
      setCaptureProgress(95)

      const formData = new FormData()
      formData.append('class_id', effectiveClassId)
      if (rollNumberInput.trim()) {
        formData.append('roll_number', rollNumberInput.trim())
      } else {
        formData.append('student_id', effectiveStudentId)
      }
      formData.append('challenge_id', chal.challenge_id)
      if (linkedSessionId) {
        formData.append('session_id', linkedSessionId)
      }
      formData.append('mirrored', 'true')
      capturedBlobs.forEach((b, idx) => {
        formData.append('frames', b, `selfie_${idx}.jpg`)
      })

      const res = await apiRequest<Verify1To1Response>('/verify/1to1', {
        method: 'POST',
        body: formData,
        isFormData: true,
      })

      setChallengeConsumed(true)
      setResult(res)
      setCaptureProgress(100)
      queryClient.invalidateQueries({ queryKey: ['verify-metrics'] })
      queryClient.invalidateQueries({ queryKey: ['verify-logs'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-metrics'] })
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : '1:1 verification failed.'
      )
    } finally {
      setCapturing(false)
      setSubmitting(false)
    }
  }

  const handleFallbackUpload = async (
    e: React.ChangeEvent<HTMLInputElement>
  ) => {
    const files = e.target.files
    if (!files || files.length === 0) return
    setErrorMsg(null)
    setResult(null)

    if (!effectiveClassId || (!effectiveStudentId && !rollNumberInput.trim())) {
      setErrorMsg('Select class and student/roll number before uploading.')
      e.target.value = ''
      return
    }

    try {
      setSubmitting(true)
      const chal =
        activeChallenge && !challengeConsumed
          ? activeChallenge
          : await requestChallenge()

      const formData = new FormData()
      formData.append('class_id', effectiveClassId)
      if (rollNumberInput.trim()) {
        formData.append('roll_number', rollNumberInput.trim())
      } else {
        formData.append('student_id', effectiveStudentId)
      }
      formData.append('challenge_id', chal.challenge_id)
      if (linkedSessionId) {
        formData.append('session_id', linkedSessionId)
      }
      formData.append('mirrored', 'false')

      if (files.length === 1 && files[0].type.startsWith('video/')) {
        formData.append('video', files[0])
      } else {
        Array.from(files).forEach((f) => formData.append('frames', f))
      }

      const res = await apiRequest<Verify1To1Response>('/verify/1to1', {
        method: 'POST',
        body: formData,
        isFormData: true,
      })
      setChallengeConsumed(true)
      setResult(res)
      queryClient.invalidateQueries({ queryKey: ['verify-metrics'] })
      queryClient.invalidateQueries({ queryKey: ['verify-logs'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-metrics'] })
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'Upload verification failed.'
      )
    } finally {
      setSubmitting(false)
      e.target.value = ''
    }
  }

  const metrics = metricsQuery.data
  const cal = metrics?.calibration_report

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#141413]">
            1:1 Mobile Biometric Check-In
          </h1>
          <p className="mt-1 text-sm text-[#5C5852]">
            Smartphone front-camera 1:1 ArcFace verification with active & passive
            liveness detection (Target FPR &lt; 0.5%).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="orange" className="gap-1.5">
            <Lock className="h-3 w-3" />
            1:1 Strict Match
          </Badge>
          <Badge variant="success" className="gap-1.5">
            <ShieldCheck className="h-3 w-3" />
            FPR &lt; 0.5% (Thresh {(metrics?.configured_threshold ?? 0.45).toFixed(2)})
          </Badge>
        </div>
      </div>

      {errorMsg && (
        <div className="flex items-start gap-2.5 rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Column: Mobile Camera & Identity Claim */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Smartphone className="h-5 w-5 text-[#EA580C]" />
              Live 1:1 Identity & Liveness Capture
            </CardTitle>
            <CardDescription>
              Claim an enrolled student identity and complete the real-time liveness
              prompt to prevent proxy attendance.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {/* Claimed Identity Controls */}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-[#5C5852]">
                  Class
                </label>
                <Select
                  value={effectiveClassId}
                  onChange={(e) => {
                    setSelectedClassId(e.target.value)
                    setSelectedStudentId('')
                  }}
                >
                  {(classesQuery.data || []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </Select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-[#5C5852]">
                  Claimed Student (1:1)
                </label>
                <Select
                  value={effectiveStudentId}
                  onChange={(e) => {
                    setSelectedStudentId(e.target.value)
                    setRollNumberInput('')
                  }}
                >
                  {(studentsQuery.data || []).map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.roll_number} — {s.full_name}
                    </option>
                  ))}
                </Select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-[#5C5852]">
                  Or Roll Number
                </label>
                <Input
                  placeholder="e.g. 24CS101"
                  value={rollNumberInput}
                  onChange={(e) => setRollNumberInput(e.target.value)}
                />
              </div>
            </div>

            {/* Liveness Challenge Mode + Prompt Banner */}
            {linkedSessionId && (
              <div className="flex items-center justify-between gap-2 rounded-lg border border-[#FED7AA] bg-[#FFF4EC] px-3 py-2 text-xs font-medium text-[#9A3412]">
                <span>Linking 1:1 check-in to active classroom session</span>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setLinkedSessionId('')}
                >
                  Auto
                </Button>
              </div>
            )}
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#E6DDD1] bg-[#FAF7F2] px-3 py-2">
              <div className="flex items-center gap-2 text-xs font-medium text-[#5C5852]">
                <Sparkles className="h-4 w-4 text-[#EA580C]" />
                <span>Active Liveness Enforced (Single-Use Anti-Replay Token)</span>
              </div>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  setErrorMsg(null)
                  requestChallenge().catch((err) =>
                    setErrorMsg(
                      err instanceof Error ? err.message : 'Failed to issue challenge.'
                    )
                  )
                }}
                disabled={capturing || submitting}
              >
                New Challenge
              </Button>
            </div>

            {activeChallenge && (
              <motion.div
                initial={{ opacity: 0, y: -4 }}
                animate={{ opacity: 1, y: 0 }}
                className="rounded-xl border border-[#FED7AA] bg-[#FFF4EC] px-4 py-3 text-sm text-[#9A3412]"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold uppercase tracking-wide text-xs">
                    Challenge: {activeChallenge.challenge_type.replace('_', ' ')}
                  </span>
                  <Badge variant={challengeConsumed ? 'default' : 'orange'}>
                    {challengeConsumed ? 'Token Consumed' : 'Single-Use Token'}
                  </Badge>
                </div>
                <p className="mt-1 font-medium text-[#141413]">
                  {activeChallenge.instruction}
                </p>
              </motion.div>
            )}

            {/* Front Camera Viewport */}
            <div className="relative mx-auto aspect-[4/3] max-w-md overflow-hidden rounded-xl border border-[#E6DDD1] bg-[#141413]">
              <video
                ref={videoRef}
                playsInline
                muted
                className={`h-full w-full object-cover -scale-x-100 ${
                  cameraActive ? 'block' : 'hidden'
                }`}
              />
              {!cameraActive && (
                <div className="flex h-full flex-col items-center justify-center p-6 text-center text-[#FAF7F2]">
                  <ScanFace className="mb-3 h-12 w-12 text-[#FB923C]" />
                  <p className="text-sm font-medium">
                    Front Camera Ready for 1:1 Verification
                  </p>
                  <p className="mt-1 text-xs text-[#D6CEC2]">
                    Tap &ldquo;Start Front Camera&rdquo; below, center your face in
                    the oval, and follow the liveness prompt.
                  </p>
                </div>
              )}

              {/* Oval Face Alignment Guide */}
              {cameraActive && (
                <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
                  <div className="h-56 w-44 rounded-[999px] border-2 border-dashed border-[#FB923C]/80 shadow-[0_0_0_9999px_rgba(20,20,19,0.28)]" />
                </div>
              )}

              {capturing && (
                <div className="absolute inset-x-4 bottom-4 rounded-lg bg-[#141413]/85 px-3 py-2 text-xs text-white backdrop-blur-xs">
                  <div className="mb-1 flex justify-between">
                    <span>Capturing liveness burst...</span>
                    <span className="font-mono">{captureProgress}%</span>
                  </div>
                  <Progress value={captureProgress} />
                </div>
              )}
            </div>

            {/* Action Buttons */}
            <div className="flex flex-wrap items-center justify-center gap-2.5">
              {!cameraActive ? (
                <Button
                  size="lg"
                  variant="secondary"
                  onClick={startFrontCamera}
                >
                  <Camera className="h-4 w-4" />
                  Start Front Camera
                </Button>
              ) : (
                <>
                  <Button
                    size="lg"
                    variant="primary"
                    onClick={handleRunLiveVerification}
                    disabled={capturing || submitting}
                  >
                    <ScanFace className="h-4 w-4" />
                    {capturing
                      ? 'Capturing...'
                      : submitting
                      ? 'Verifying...'
                      : 'Verify Identity & Mark Present'}
                  </Button>
                  <Button
                    size="lg"
                    variant="ghost"
                    onClick={stopCamera}
                    disabled={capturing || submitting}
                  >
                    <RotateCcw className="h-4 w-4" />
                    Stop Camera
                  </Button>
                </>
              )}

              <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-[#E6DDD1] bg-white px-3.5 py-2.5 text-sm font-medium text-[#141413] hover:bg-[#FAF7F2]">
                <Upload className="h-4 w-4 text-[#EA580C]" />
                <span>Upload Selfie Frames / Video</span>
                <input
                  type="file"
                  accept="image/*,video/*"
                  multiple
                  className="hidden"
                  onChange={handleFallbackUpload}
                  disabled={capturing || submitting}
                />
              </label>
            </div>
          </CardContent>
        </Card>

        {/* Right Column: Verdict Telemetry & FPR Calibration */}
        <div className="space-y-6 lg:col-span-5">
          {/* Verification Result Card */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Activity className="h-5 w-5 text-[#EA580C]" />
                Verification Verdict
              </CardTitle>
              <CardDescription>
                Real-time 1:1 ArcFace cosine similarity & anti-spoof telemetry.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {!result ? (
                <div className="rounded-lg border border-dashed border-[#E6DDD1] bg-[#FAF7F2] p-6 text-center text-sm text-[#5C5852]">
                  Run a 1:1 check-in to inspect similarity score, liveness verdict,
                  and attendance status.
                </div>
              ) : (
                <div className="space-y-4">
                  <div
                    className={`flex items-start gap-3 rounded-xl border p-3.5 ${
                      result.verified
                        ? 'border-[#BBF7D0] bg-[#ECFDF5] text-[#166534]'
                        : 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]'
                    }`}
                  >
                    {result.verified ? (
                      <CheckCircle2 className="h-5 w-5 shrink-0 mt-0.5" />
                    ) : (
                      <ShieldAlert className="h-5 w-5 shrink-0 mt-0.5" />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold">{result.decision}</span>
                        <Badge variant={result.verified ? 'success' : 'danger'}>
                          {result.attendance_marked
                            ? 'Marked PRESENT'
                            : 'Not Marked'}
                        </Badge>
                      </div>
                      <p className="mt-0.5 text-xs">
                        {result.full_name} ({result.roll_number}) •{' '}
                        {result.processing_ms.toFixed(0)} ms
                      </p>
                      {result.rejection_reason && (
                        <p className="mt-1.5 text-xs font-medium">
                          {result.rejection_reason}
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-2.5 text-xs">
                    <div className="rounded-lg border border-[#E6DDD1] bg-[#FAF7F2] p-2.5">
                      <span className="text-[#5C5852]">1:1 Match Score</span>
                      <p className="mt-0.5 font-mono text-base font-bold text-[#141413]">
                        {result.match_score.toFixed(4)}
                      </p>
                      <span className="text-[11px] text-[#5C5852]">
                        Threshold: {result.threshold_used.toFixed(2)}
                      </span>
                    </div>

                    <div className="rounded-lg border border-[#E6DDD1] bg-[#FAF7F2] p-2.5">
                      <span className="text-[#5C5852]">Liveness Score</span>
                      <p className="mt-0.5 font-mono text-base font-bold text-[#141413]">
                        {result.liveness_score.toFixed(3)}
                      </p>
                      <span className="text-[11px] text-[#5C5852]">
                        {result.liveness_passed ? 'Passed' : 'Blocked'} (
                        {result.challenge_type})
                      </span>
                    </div>

                    <div className="rounded-lg border border-[#E6DDD1] bg-[#FAF7F2] p-2.5">
                      <span className="text-[#5C5852]">Face Quality</span>
                      <p className="mt-0.5 font-mono text-sm font-semibold text-[#141413]">
                        {result.face_quality_score.toFixed(3)}
                      </p>
                    </div>

                    <div className="rounded-lg border border-[#E6DDD1] bg-[#FAF7F2] p-2.5">
                      <span className="text-[#5C5852]">Valid Frames</span>
                      <p className="mt-0.5 font-mono text-sm font-semibold text-[#141413]">
                        {result.valid_face_frames} / {result.frames_analyzed}
                      </p>
                    </div>
                  </div>

                  {result.session_id && (
                    <Button
                      variant="secondary"
                      className="w-full"
                      onClick={() => navigate(`/attendance/${result.session_id}`)}
                    >
                      Open Attendance Session Record
                    </Button>
                  )}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Biometric Security & FPR Calibration Card */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <ShieldCheck className="h-4 w-4 text-[#15803D]" />
                FPR & Anti-Spoof Telemetry
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="rounded-lg bg-[#FAF7F2] p-2 border border-[#E6DDD1]">
                  <p className="text-[#5C5852]">Attempts</p>
                  <p className="font-mono text-base font-bold text-[#141413]">
                    {metrics?.total_attempts ?? 0}
                  </p>
                </div>
                <div className="rounded-lg bg-[#ECFDF5] p-2 border border-[#BBF7D0]">
                  <p className="text-[#166534]">Verified</p>
                  <p className="font-mono text-base font-bold text-[#166534]">
                    {metrics?.verified_count ?? 0}
                  </p>
                </div>
                <div className="rounded-lg bg-[#FEF2F2] p-2 border border-[#FECACA]">
                  <p className="text-[#991B1B]">Spoofs Blocked</p>
                  <p className="font-mono text-base font-bold text-[#991B1B]">
                    {metrics?.rejected_spoof_count ?? 0}
                  </p>
                </div>
              </div>

              {cal ? (
                <div className="rounded-lg border border-[#E6DDD1] bg-[#FAF7F2] p-3 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#141413]">
                      Benchmark Calibration ({cal.dataset.toUpperCase()})
                    </span>
                    <Badge variant={cal.passes_target_fpr ? 'success' : 'warning'}>
                      FPR {(cal.configured_threshold_fpr * 100).toFixed(2)}%
                    </Badge>
                  </div>
                  <p className="text-[#5C5852]">
                    ROC-AUC: <span className="font-mono font-semibold">{cal.roc_auc}</span>{' '}
                    • EER: <span className="font-mono font-semibold">{(cal.eer * 100).toFixed(2)}%</span>{' '}
                    • TPR: <span className="font-mono font-semibold">{(cal.configured_threshold_tpr * 100).toFixed(1)}%</span>
                  </p>
                  <p className="text-[#5C5852]">
                    Evaluated {cal.pairs_evaluated} pairs @ threshold{' '}
                    <span className="font-mono">{cal.configured_threshold}</span>
                  </p>
                </div>
              ) : (
                <p className="text-[#5C5852]">
                  Run <code className="font-mono">python scripts/evaluate_fpr.py</code>{' '}
                  to generate ROC &amp; &lt;0.5% FPR calibration metrics.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Recent 1:1 Verification Audit Log */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Recent 1:1 Verification Attempts</CardTitle>
          <CardDescription>
            Audit log of mobile 1:1 identity checks, similarity scores, and blocked spoofs.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!logsQuery.data || logsQuery.data.length === 0 ? (
            <p className="text-sm text-[#5C5852]">No 1:1 check-in attempts logged yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#E6DDD1] text-[#5C5852]">
                    <th className="py-2 pr-3 font-semibold">Student</th>
                    <th className="py-2 pr-3 font-semibold">Decision</th>
                    <th className="py-2 pr-3 font-semibold">1:1 Similarity</th>
                    <th className="py-2 pr-3 font-semibold">Liveness</th>
                    <th className="py-2 pr-3 font-semibold">Challenge</th>
                    <th className="py-2 font-semibold">Time</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F3ECE3]">
                  {logsQuery.data.map((log) => (
                    <tr key={log.id}>
                      <td className="py-2.5 pr-3 font-medium text-[#141413]">
                        {log.roll_number} — {log.full_name}
                      </td>
                      <td className="py-2.5 pr-3">
                        <Badge
                          variant={
                            log.verified
                              ? 'success'
                              : log.decision === 'REJECTED_SPOOF'
                              ? 'danger'
                              : 'warning'
                          }
                        >
                          {log.decision}
                        </Badge>
                      </td>
                      <td className="py-2.5 pr-3 font-mono">
                        {log.match_score.toFixed(3)} / {log.threshold_used.toFixed(2)}
                      </td>
                      <td className="py-2.5 pr-3 font-mono">
                        {log.liveness_score.toFixed(2)} (
                        {log.liveness_passed ? 'PASS' : 'FAIL'})
                      </td>
                      <td className="py-2.5 pr-3">{log.challenge_type}</td>
                      <td className="py-2.5 text-[#5C5852]">
                        {formatDateTime(log.created_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

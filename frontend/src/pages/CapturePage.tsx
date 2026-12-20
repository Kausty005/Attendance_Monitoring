import React, { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import {
  Video,
  Camera,
  RotateCcw,
  Upload,
  CheckCircle2,
  AlertCircle,
  Sun,
  Smartphone,
  ShieldCheck,
  Sparkles,
  FileVideo,
  ScanFace,
  ImagePlus,
} from 'lucide-react'
import { apiRequest } from '@/lib/api'
import type {
  AttendanceSessionDetail,
  AttendanceSessionSummary,
  Classroom,
} from '@/types'
import { Button } from '@/components/ui/button'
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

const MIN_RECORD_SEC = 5
const MAX_RECORD_SEC = 10

export function CapturePage() {
  const navigate = useNavigate()
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const previewRef = useRef<HTMLVideoElement | null>(null)
  const mediaStreamRef = useRef<MediaStream | null>(null)
  const recorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const timerRef = useRef<number | null>(null)

  const [captureMode, setCaptureMode] = useState<'photo' | 'video'>('photo')
  const [selectedClassId, setSelectedClassId] = useState('')
  const [cameraActive, setCameraActive] = useState(false)
  const [resolutionLabel, setResolutionLabel] = useState<string | null>(null)
  const [recording, setRecording] = useState(false)
  const [elapsedSec, setElapsedSec] = useState(0)
  const [recordedBlob, setRecordedBlob] = useState<Blob | null>(null)
  const [recordedUrl, setRecordedUrl] = useState<string | null>(null)
  const [uploading, setUploading] = useState(false)
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [photoResult, setPhotoResult] = useState<AttendanceSessionDetail | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const classesQuery = useQuery({
    queryKey: ['classes'],
    queryFn: () => apiRequest<Classroom[]>('/classes'),
  })

  useEffect(() => {
    if (!selectedClassId && classesQuery.data && classesQuery.data.length > 0) {
      setSelectedClassId(classesQuery.data[0].id)
    }
  }, [classesQuery.data, selectedClassId])

  const statusQuery = useQuery({
    queryKey: ['capture-status', sessionId],
    enabled: Boolean(sessionId),
    refetchInterval: (query) => {
      const status = query.state.data?.processing_status
      if (status === 'completed' || status === 'failed') return false
      return 750
    },
    queryFn: () =>
      apiRequest<AttendanceSessionSummary>(`/capture/${sessionId}/status`),
  })

  useEffect(() => {
    if (statusQuery.data?.processing_status === 'completed' && sessionId) {
      const t = window.setTimeout(() => {
        navigate(`/attendance/${sessionId}`)
      }, 250)
      return () => window.clearTimeout(t)
    }
  }, [statusQuery.data?.processing_status, sessionId, navigate])

  useEffect(() => {
    return () => {
      stopCameraStream()
      if (recordedUrl) URL.revokeObjectURL(recordedUrl)
      if (timerRef.current) window.clearInterval(timerRef.current)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const stopCameraStream = () => {
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((t) => t.stop())
      mediaStreamRef.current = null
    }
    setCameraActive(false)
  }

  const startCamera = async () => {
    setErrorMsg(null)
    if (!navigator.mediaDevices?.getUserMedia) {
      setErrorMsg(
        'Camera API is unavailable in this browser context. Use HTTPS or upload a recorded classroom video.'
      )
      return
    }

    const constraintsCascade: MediaStreamConstraints[] = [
      {
        video: {
          facingMode: { ideal: 'environment' },
          width: { ideal: 3840 },
          height: { ideal: 2160 },
        },
        audio: false,
      },
      {
        video: {
          facingMode: { ideal: 'environment' },
          width: { ideal: 1920 },
          height: { ideal: 1080 },
        },
        audio: false,
      },
      {
        video: {
          facingMode: { ideal: 'environment' },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      },
      { video: true, audio: false },
    ]

    let stream: MediaStream | null = null
    for (const constraints of constraintsCascade) {
      try {
        stream = await navigator.mediaDevices.getUserMedia(constraints)
        break
      } catch {
        // try next fallback resolution
      }
    }

    if (!stream) {
      setErrorMsg(
        'Camera permission denied or no camera detected. You can still upload a 5–10s classroom video file.'
      )
      return
    }

    mediaStreamRef.current = stream
    const track = stream.getVideoTracks()[0]
    const settings = track?.getSettings()
    if (settings?.width && settings?.height) {
      setResolutionLabel(`${settings.width}x${settings.height}`)
    } else {
      setResolutionLabel('Active Camera')
    }

    if (videoRef.current) {
      videoRef.current.srcObject = stream
      await videoRef.current.play()
    }
    setCameraActive(true)
  }

  const startRecording = () => {
    if (!mediaStreamRef.current) return
    setErrorMsg(null)
    chunksRef.current = []

    const mimeCandidates = [
      'video/webm;codecs=vp9',
      'video/webm;codecs=vp8',
      'video/webm',
      'video/mp4',
    ]
    const supportedMime = mimeCandidates.find((m) =>
      MediaRecorder.isTypeSupported(m)
    )

    const recorder = new MediaRecorder(
      mediaStreamRef.current,
      supportedMime ? { mimeType: supportedMime } : undefined
    )
    recorderRef.current = recorder

    recorder.ondataavailable = (event) => {
      if (event.data && event.data.size > 0) {
        chunksRef.current.push(event.data)
      }
    }

    recorder.onstop = () => {
      const blob = new Blob(chunksRef.current, {
        type: supportedMime || 'video/webm',
      })
      if (recordedUrl) URL.revokeObjectURL(recordedUrl)
      const url = URL.createObjectURL(blob)
      setRecordedBlob(blob)
      setRecordedUrl(url)
      setRecording(false)
      stopCameraStream()
    }

    recorder.start(250)
    setRecording(true)
    setElapsedSec(0)

    const startedAt = Date.now()
    timerRef.current = window.setInterval(() => {
      const sec = Math.floor((Date.now() - startedAt) / 1000)
      setElapsedSec(sec)
      if (sec >= MAX_RECORD_SEC) {
        stopRecording()
      }
    }, 250)
  }

  const stopRecording = () => {
    if (timerRef.current) {
      window.clearInterval(timerRef.current)
      timerRef.current = null
    }
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      recorderRef.current.stop()
    }
  }

  const handleRetake = async () => {
    if (recordedUrl) URL.revokeObjectURL(recordedUrl)
    setRecordedBlob(null)
    setRecordedUrl(null)
    setElapsedSec(0)
    setSessionId(null)
    await startCamera()
  }

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setErrorMsg(null)
    stopCameraStream()
    if (recordedUrl) URL.revokeObjectURL(recordedUrl)
    setRecordedBlob(file)
    setRecordedUrl(URL.createObjectURL(file))
  }

  const handleUpload = async () => {
    if (!recordedBlob || !selectedClassId) return
    setErrorMsg(null)
    setUploading(true)
    try {
      const formData = new FormData()
      formData.append('class_id', selectedClassId)
      const ext = recordedBlob.type.includes('mp4') ? 'mp4' : 'webm'
      const filename =
        recordedBlob instanceof File
          ? recordedBlob.name
          : `classroom-capture.${ext}`
      formData.append('video', recordedBlob, filename)

      const res = await apiRequest<{ session_id: string }>('/capture/upload', {
        method: 'POST',
        body: formData,
        isFormData: true,
      })
      setSessionId(res.session_id)
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'Failed to upload video.'
      )
    } finally {
      setUploading(false)
    }
  }

  const submitClassroomPhotos = async (blobs: Blob[]) => {
    if (!selectedClassId || blobs.length === 0) return
    setErrorMsg(null)
    setPhotoResult(null)
    setUploading(true)
    try {
      const formData = new FormData()
      formData.append('class_id', selectedClassId)
      blobs.forEach((b, idx) => {
        const name = b instanceof File ? b.name : `classroom_${idx}.jpg`
        formData.append('photos', b, name)
      })
      const detail = await apiRequest<AttendanceSessionDetail>('/capture/photo', {
        method: 'POST',
        body: formData,
        isFormData: true,
      })
      setPhotoResult(detail)
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'Failed to analyze classroom photo.'
      )
    } finally {
      setUploading(false)
    }
  }

  const handleSnapClassroomPhoto = async () => {
    const videoEl = videoRef.current
    if (!videoEl) return
    const vw = videoEl.videoWidth || 1280
    const vh = videoEl.videoHeight || 720
    const canvas = document.createElement('canvas')
    canvas.width = vw
    canvas.height = vh
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    ctx.drawImage(videoEl, 0, 0, vw, vh)
    const blob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob((b) => resolve(b), 'image/jpeg', 0.92)
    )
    if (blob) {
      await submitClassroomPhotos([blob])
    }
  }

  const handlePhotoFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files
    if (!files || files.length === 0) return
    await submitClassroomPhotos(Array.from(files))
    e.target.value = ''
  }

  const classes = classesQuery.data || []
  const selectedClass = classes.find((c) => c.id === selectedClassId)
  const processing = statusQuery.data

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className="space-y-6"
    >
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#141413]">
            Classroom Attendance Capture
          </h1>
          <p className="mt-1 text-sm text-[#5C5852]">
            {captureMode === 'photo'
              ? 'Snap or upload a classroom photo to mark visible faces PRESENT immediately; remaining students can mark attendance individually via 1:1 scan.'
              : 'Record a 5–10 second landscape pan of the classroom for multi-frame AI recognition.'}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex rounded-lg border border-[#E6DDD1] bg-[#FAF7F2] p-1">
            <Button
              size="sm"
              variant={captureMode === 'photo' ? 'primary' : 'ghost'}
              onClick={() => setCaptureMode('photo')}
              disabled={recording || uploading}
            >
              <Camera className="h-3.5 w-3.5" />
              Class Photo
            </Button>
            <Button
              size="sm"
              variant={captureMode === 'video' ? 'primary' : 'ghost'}
              onClick={() => setCaptureMode('video')}
              disabled={recording || uploading}
            >
              <Video className="h-3.5 w-3.5" />
              5–10s Video
            </Button>
          </div>
          <Select
            value={selectedClassId}
            onChange={(e) => {
              setSelectedClassId(e.target.value)
              setPhotoResult(null)
            }}
            className="w-64"
            disabled={recording || Boolean(sessionId)}
          >
            {classes.length === 0 && (
              <option value="">No classes available</option>
            )}
            {classes.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.student_count} students)
              </option>
            ))}
          </Select>
        </div>
      </div>

      {errorMsg && (
        <div className="flex items-start gap-2.5 rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-4 text-sm text-[#B91C1C]">
          <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Processing Progress State */}
      {sessionId && (
        <Card className="border-[#FED7AA] bg-[#FFF4EC]/60">
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle className="flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-[#EA580C]" />
                AI Recognition Pipeline Running
              </CardTitle>
              <Badge
                variant={
                  processing?.processing_status === 'completed'
                    ? 'success'
                    : processing?.processing_status === 'failed'
                    ? 'danger'
                    : 'orange'
                }
              >
                {processing?.processing_status || 'queued'}
              </Badge>
            </div>
            <CardDescription>
              {processing?.processing_stage ||
                'Queued for video ingestion and frame quality selection...'}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Progress value={processing?.processing_progress ?? 10} />
            <div className="flex items-center justify-between text-xs text-[#5C5852]">
              <span className="tabular-nums">
                Progress: {processing?.processing_progress ?? 10}%
              </span>
              {processing?.processing_status === 'completed' && (
                <Button
                  size="sm"
                  variant="primary"
                  onClick={() => navigate(`/attendance/${sessionId}`)}
                >
                  Open Review Results
                </Button>
              )}
            </div>
            {processing?.error_message && (
              <p className="text-sm text-[#B91C1C]">
                {processing.error_message}
              </p>
            )}
          </CardContent>
        </Card>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Camera / Preview Viewport */}
        <Card className="lg:col-span-2 overflow-hidden">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Camera &amp; Video Preview</CardTitle>
              <CardDescription>
                {selectedClass
                  ? `${selectedClass.name} · ${selectedClass.student_count} registered students`
                  : 'Select a class to begin'}
              </CardDescription>
            </div>
            {resolutionLabel && (
              <Badge variant="dark">{resolutionLabel}</Badge>
            )}
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="relative aspect-video w-full overflow-hidden rounded-xl border border-[#E6DDD1] bg-[#141413] flex items-center justify-center">
              {recordedUrl ? (
                <video
                  ref={previewRef}
                  src={recordedUrl}
                  controls
                  className="h-full w-full object-contain"
                />
              ) : (
                <>
                  <video
                    ref={videoRef}
                    muted
                    playsInline
                    className={`h-full w-full object-cover ${
                      cameraActive ? 'block' : 'hidden'
                    }`}
                  />
                  {!cameraActive && (
                    <div className="flex flex-col items-center justify-center p-6 text-center bg-[#FAF7F2] w-full h-full">
                      <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-[#FFF4EC] border border-[#FED7AA]">
                        <Camera className="h-6 w-6 text-[#EA580C]" />
                      </div>
                      <p className="text-sm font-semibold text-[#141413]">
                        Camera is ready to initialize
                      </p>
                      <p className="mt-1 max-w-sm text-xs text-[#5C5852]">
                        AttendAI requests 4K when supported by your device and
                        gracefully falls back to 1080p/720p.
                      </p>
                      <div className="mt-4 flex flex-wrap justify-center gap-3">
                        <Button
                          variant="primary"
                          onClick={startCamera}
                          disabled={!selectedClassId}
                        >
                          <Camera className="h-4 w-4" />
                          Enable Camera
                        </Button>
                        {captureMode === 'photo' ? (
                          <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg border border-[#DED4C6] bg-white px-4 text-sm font-medium text-[#141413] hover:bg-[#F5EFE6]">
                            <ImagePlus className="h-4 w-4" />
                            Upload Classroom Photo(s)
                            <input
                              type="file"
                              accept="image/*"
                              multiple
                              onChange={handlePhotoFileSelect}
                              disabled={!selectedClassId || uploading}
                              className="hidden"
                            />
                          </label>
                        ) : (
                          <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg border border-[#DED4C6] bg-white px-4 text-sm font-medium text-[#141413] hover:bg-[#F5EFE6]">
                            <FileVideo className="h-4 w-4" />
                            Upload Video File
                            <input
                              type="file"
                              accept="video/mp4,video/webm,video/quicktime"
                              onChange={handleFileSelect}
                              className="hidden"
                            />
                          </label>
                        )}
                      </div>
                    </div>
                  )}
                </>
              )}

              {/* Recording Timer Overlay */}
              {recording && (
                <div className="absolute left-4 top-4 flex items-center gap-2 rounded-full bg-[#141413]/85 px-3 py-1.5 text-xs font-semibold text-white">
                  <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-[#EA580C]" />
                  <span className="tabular-nums">
                    REC {elapsedSec}s / {MAX_RECORD_SEC}s
                  </span>
                </div>
              )}
            </div>

            {/* Action Bar */}
            <div className="flex flex-wrap items-center justify-between gap-3">
              {cameraActive && !recordedUrl && (
                <div className="flex flex-wrap items-center gap-3">
                  {captureMode === 'photo' ? (
                    <>
                      <Button
                        variant="primary"
                        size="lg"
                        disabled={uploading || !selectedClassId}
                        onClick={handleSnapClassroomPhoto}
                      >
                        <Camera className="h-4 w-4" />
                        {uploading ? 'Analyzing Photo...' : 'Capture Photo & Mark Present'}
                      </Button>
                      <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg border border-[#DED4C6] bg-white px-4 text-sm font-medium text-[#141413] hover:bg-[#F5EFE6]">
                        <ImagePlus className="h-4 w-4" />
                        Upload Photo(s)
                        <input
                          type="file"
                          accept="image/*"
                          multiple
                          onChange={handlePhotoFileSelect}
                          disabled={!selectedClassId || uploading}
                          className="hidden"
                        />
                      </label>
                    </>
                  ) : !recording ? (
                    <Button
                      variant="primary"
                      size="lg"
                      onClick={startRecording}
                    >
                      <Video className="h-4 w-4" />
                      Record 5–10s Video
                    </Button>
                  ) : (
                    <Button
                      variant="dark"
                      size="lg"
                      disabled={elapsedSec < MIN_RECORD_SEC}
                      onClick={stopRecording}
                    >
                      Stop Recording{' '}
                      {elapsedSec < MIN_RECORD_SEC
                        ? `(min ${MIN_RECORD_SEC - elapsedSec}s)`
                        : ''}
                    </Button>
                  )}
                </div>
              )}

              {recordedUrl && !sessionId && (
                <div className="flex flex-wrap items-center gap-3">
                  <Button variant="secondary" onClick={handleRetake}>
                    <RotateCcw className="h-4 w-4" />
                    Retake
                  </Button>
                  <Button
                    variant="primary"
                    size="lg"
                    disabled={uploading || !selectedClassId}
                    onClick={handleUpload}
                  >
                    <Upload className="h-4 w-4" />
                    {uploading ? 'Uploading Video...' : 'Analyze Attendance'}
                  </Button>
                </div>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Guidance Sidebar */}
        <Card>
          <CardHeader>
            <CardTitle>Capture Guidelines</CardTitle>
            <CardDescription>
              Maximize accuracy across 100 seats
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-sm">
            <div className="flex items-start gap-3">
              <Smartphone className="h-5 w-5 text-[#EA580C] shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold text-[#141413]">
                  Landscape Orientation
                </p>
                <p className="text-xs text-[#5C5852]">
                  Hold your phone horizontally from the front podium so all rows
                  fit in frame.
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <Sun className="h-5 w-5 text-[#B45309] shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold text-[#141413]">
                  Lighting &amp; Focus
                </p>
                <p className="text-xs text-[#5C5852]">
                  Ensure overhead classroom lights are on and tap to focus on
                  mid-row students before panning slowly.
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <CheckCircle2 className="h-5 w-5 text-[#15803D] shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold text-[#141413]">
                  5–10 Second Steady Sweep
                </p>
                <p className="text-xs text-[#5C5852]">
                  Pan smoothly left-to-right. Multi-frame tracking fuses
                  observations across frames.
                </p>
              </div>
            </div>
            <div className="rounded-lg border border-[#E6DDD1] bg-[#FAF7F2] p-3 text-xs text-[#5C5852]">
              <div className="flex items-center gap-2 font-semibold text-[#141413] mb-1">
                <ShieldCheck className="h-4 w-4 text-[#15803D]" />
                Retention Policy
              </div>
              Raw classroom videos are processed asynchronously and purged per
              institutional retention rules.
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Instant Classroom Photo Result */}
      {photoResult && (
        <Card className="border-[#BBF7D0]">
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <CheckCircle2 className="h-5 w-5 text-[#15803D]" />
                Classroom Photo Processed — {photoResult.present_count} Marked PRESENT
              </CardTitle>
              <CardDescription>
                {photoResult.unverified_count} remaining student(s) can mark attendance individually via 1:1 front-camera scan.
              </CardDescription>
            </div>
            <Button
              variant="secondary"
              onClick={() => navigate(`/attendance/${photoResult.id}`)}
            >
              Open Full Session Review
            </Button>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wide text-[#15803D]">
                Identified &amp; Marked PRESENT ({photoResult.records.filter((r) => r.status === 'PRESENT').length})
              </p>
              {photoResult.records.filter((r) => r.status === 'PRESENT').length === 0 ? (
                <p className="text-xs text-[#5C5852]">No faces matched in this photo.</p>
              ) : (
                photoResult.records
                  .filter((r) => r.status === 'PRESENT')
                  .map((r) => (
                    <div
                      key={r.id}
                      className="flex items-center justify-between rounded-lg border border-[#BBF7D0] bg-[#ECFDF5] px-3 py-2 text-xs"
                    >
                      <span className="font-semibold text-[#141413]">
                        {r.roll_number} — {r.full_name}
                      </span>
                      <span className="font-mono text-[#15803D]">
                        {r.match_score != null ? r.match_score.toFixed(2) : 'OK'}
                      </span>
                    </div>
                  ))
              )}
            </div>

            <div className="space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wide text-[#B45309]">
                Remaining Students ({photoResult.records.filter((r) => r.status !== 'PRESENT').length})
              </p>
              {photoResult.records.filter((r) => r.status !== 'PRESENT').length === 0 ? (
                <p className="text-xs text-[#15803D]">All students are marked PRESENT.</p>
              ) : (
                photoResult.records
                  .filter((r) => r.status !== 'PRESENT')
                  .map((r) => {
                    const params = new URLSearchParams({
                      classId: photoResult.class_id,
                      studentId: r.student_id,
                      sessionId: photoResult.id,
                    })
                    return (
                      <div
                        key={r.id}
                        className="flex items-center justify-between rounded-lg border border-[#E6DDD1] bg-[#FAF7F2] px-3 py-2 text-xs"
                      >
                        <span className="font-medium text-[#141413]">
                          {r.roll_number} — {r.full_name}
                        </span>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => navigate(`/verify?${params.toString()}`)}
                        >
                          <ScanFace className="h-3.5 w-3.5" />
                          1:1 Scan
                        </Button>
                      </div>
                    )
                  })
              )}
            </div>
          </CardContent>
        </Card>
      )}
    </motion.div>
  )
}

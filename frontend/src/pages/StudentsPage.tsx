import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import {
  UserPlus,
  Search,
  Upload,
  Camera,
  History,
  Pencil,
  Trash2,
  CheckCircle2,
  AlertCircle,
  Plus,
  FileSpreadsheet,
} from 'lucide-react'
import { apiRequest } from '@/lib/api'
import { formatDateTime } from '@/lib/utils'
import type {
  Classroom,
  Student,
  StudentAttendanceHistoryItem,
} from '@/types'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog } from '@/components/ui/dialog'
import { Skeleton } from '@/components/ui/skeleton'

export function StudentsPage() {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [classFilter, setClassFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [bannerError, setBannerError] = useState<string | null>(null)
  const [bannerSuccess, setBannerSuccess] = useState<string | null>(null)

  // Modals
  const [showClassModal, setShowClassModal] = useState(false)
  const [className, setClassName] = useState('')
  const [academicYear, setAcademicYear] = useState('2026-27')

  const [showStudentModal, setShowStudentModal] = useState(false)
  const [editingStudent, setEditingStudent] = useState<Student | null>(null)
  const [rollNumber, setRollNumber] = useState('')
  const [fullName, setFullName] = useState('')
  const [studentClassId, setStudentClassId] = useState('')
  const [consentObtained, setConsentObtained] = useState(true)
  const [studentPhotoFiles, setStudentPhotoFiles] = useState<FileList | null>(null)
  const [modalError, setModalError] = useState<string | null>(null)

  const [refStudent, setRefStudent] = useState<Student | null>(null)
  const [refFiles, setRefFiles] = useState<FileList | null>(null)
  const [refConsent, setRefConsent] = useState(true)
  const [refModalError, setRefModalError] = useState<string | null>(null)

  const [historyStudent, setHistoryStudent] = useState<Student | null>(null)
  const [showCsvModal, setShowCsvModal] = useState(false)
  const [csvFile, setCsvFile] = useState<File | null>(null)
  const [csvClassId, setCsvClassId] = useState('')

  const classesQuery = useQuery({
    queryKey: ['classes'],
    queryFn: () => apiRequest<Classroom[]>('/classes'),
  })

  const studentsQuery = useQuery({
    queryKey: ['students', classFilter, statusFilter, search],
    queryFn: () => {
      const params = new URLSearchParams()
      if (classFilter !== 'all') params.set('class_id', classFilter)
      if (statusFilter !== 'all') params.set('status_filter', statusFilter)
      if (search.trim()) params.set('search', search.trim())
      const qs = params.toString()
      return apiRequest<Student[]>(`/students${qs ? `?${qs}` : ''}`)
    },
  })

  const historyQuery = useQuery({
    queryKey: ['student-history', historyStudent?.id],
    enabled: Boolean(historyStudent),
    queryFn: () =>
      apiRequest<StudentAttendanceHistoryItem[]>(
        `/students/${historyStudent!.id}/attendance-history`
      ),
  })

  const createClassMutation = useMutation({
    mutationFn: () =>
      apiRequest<Classroom>('/classes', {
        method: 'POST',
        body: {
          name: className.trim(),
          academic_year: academicYear.trim(),
          rows: 10,
          columns: 10,
        },
      }),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ['classes'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-metrics'] })
      setShowClassModal(false)
      setClassName('')
      setBannerSuccess(`Created class "${created.name}".`)
      setBannerError(null)
    },
    onError: (err: Error) => setBannerError(err.message),
  })

  const saveStudentMutation = useMutation({
    mutationFn: async () => {
      let saved: Student
      if (editingStudent) {
        saved = await apiRequest<Student>(`/students/${editingStudent.id}`, {
          method: 'PATCH',
          body: {
            roll_number: rollNumber.trim(),
            full_name: fullName.trim(),
            class_id: studentClassId,
            consent_obtained: consentObtained,
          },
        })
      } else {
        saved = await apiRequest<Student>('/students', {
          method: 'POST',
          body: {
            roll_number: rollNumber.trim(),
            full_name: fullName.trim(),
            class_id: studentClassId,
            consent_obtained: consentObtained,
          },
        })
      }

      if (studentPhotoFiles && studentPhotoFiles.length > 0) {
        const formData = new FormData()
        formData.append('consent_confirmed', String(consentObtained))
        Array.from(studentPhotoFiles).forEach((file) => {
          formData.append('files', file)
        })
        await apiRequest<{ embeddings_created: number; message: string }>(
          `/students/${saved.id}/reference-images`,
          {
            method: 'POST',
            body: formData,
            isFormData: true,
          }
        )
      }
      return saved
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['students'] })
      queryClient.invalidateQueries({ queryKey: ['classes'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-metrics'] })
      setShowStudentModal(false)
      setEditingStudent(null)
      setStudentPhotoFiles(null)
      setModalError(null)
      setBannerSuccess(
        editingStudent
          ? 'Student updated.'
          : studentPhotoFiles && studentPhotoFiles.length > 0
          ? 'Student added and face embeddings enrolled.'
          : 'Student added. Upload reference photos to enable face recognition.'
      )
      setBannerError(null)
    },
    onError: (err: Error) => {
      setModalError(err.message)
      setBannerError(err.message)
    },
  })

  const deactivateMutation = useMutation({
    mutationFn: (student: Student) =>
      apiRequest(`/students/${student.id}`, {
        method: 'PATCH',
        body: {
          status: student.status === 'active' ? 'inactive' : 'active',
        },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['students'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-metrics'] })
    },
    onError: (err: Error) => setBannerError(err.message),
  })

  const deleteMutation = useMutation({
    mutationFn: (studentId: string) =>
      apiRequest(`/students/${studentId}`, { method: 'DELETE' }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['students'] })
      queryClient.invalidateQueries({ queryKey: ['classes'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-metrics'] })
      setBannerSuccess('Student and associated biometric embeddings deleted.')
    },
    onError: (err: Error) => setBannerError(err.message),
  })

  const uploadRefMutation = useMutation({
    mutationFn: async () => {
      if (!refStudent || !refFiles || refFiles.length === 0) {
        throw new Error('Select at least one clear reference photo.')
      }
      const formData = new FormData()
      formData.append('consent_confirmed', String(refConsent))
      Array.from(refFiles).forEach((file) => {
        formData.append('files', file)
      })
      return apiRequest<{ embeddings_created: number; message: string }>(
        `/students/${refStudent.id}/reference-images`,
        {
          method: 'POST',
          body: formData,
          isFormData: true,
        }
      )
    },
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['students'] })
      setRefStudent(null)
      setRefFiles(null)
      setRefModalError(null)
      setBannerSuccess(res.message)
      setBannerError(null)
    },
    onError: (err: Error) => {
      setRefModalError(err.message)
      setBannerError(err.message)
    },
  })

  const csvImportMutation = useMutation({
    mutationFn: async () => {
      if (!csvFile || !csvClassId) {
        throw new Error('Select a target class and CSV file.')
      }
      const formData = new FormData()
      formData.append('class_id', csvClassId)
      formData.append('file', csvFile)
      return apiRequest<{ created: number; skipped: number; errors: string[] }>(
        '/students/bulk-import',
        {
          method: 'POST',
          body: formData,
          isFormData: true,
        }
      )
    },
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['students'] })
      queryClient.invalidateQueries({ queryKey: ['classes'] })
      setShowCsvModal(false)
      setCsvFile(null)
      setBannerSuccess(
        `CSV import complete: ${res.created} added, ${res.skipped} skipped.`
      )
      setBannerError(null)
    },
    onError: (err: Error) => setBannerError(err.message),
  })

  const classes = classesQuery.data || []
  const students = studentsQuery.data || []

  const openAddStudent = () => {
    setEditingStudent(null)
    setRollNumber('')
    setFullName('')
    setStudentClassId(classes[0]?.id || '')
    setConsentObtained(true)
    setStudentPhotoFiles(null)
    setModalError(null)
    setShowStudentModal(true)
  }

  const openEditStudent = (s: Student) => {
    setEditingStudent(s)
    setRollNumber(s.roll_number)
    setFullName(s.full_name)
    setStudentClassId(s.class_id)
    setConsentObtained(s.consent_obtained)
    setStudentPhotoFiles(null)
    setModalError(null)
    setShowStudentModal(true)
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className="space-y-6"
    >
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#141413]">
            Student Management
          </h1>
          <p className="mt-1 text-sm text-[#5C5852]">
            Manage student rosters, consented reference photos, and encrypted
            face enrollments.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            variant="secondary"
            onClick={() => setShowClassModal(true)}
          >
            <Plus className="h-4 w-4" />
            New Class
          </Button>
          <Button
            variant="secondary"
            onClick={() => {
              setCsvClassId(classes[0]?.id || '')
              setShowCsvModal(true)
            }}
            disabled={classes.length === 0}
          >
            <FileSpreadsheet className="h-4 w-4" />
            Bulk CSV
          </Button>
          <Button
            variant="primary"
            onClick={openAddStudent}
            disabled={classes.length === 0}
          >
            <UserPlus className="h-4 w-4" />
            Add Student
          </Button>
        </div>
      </div>

      {/* Feedback banners */}
      {bannerError && (
        <div className="flex items-center justify-between rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{bannerError}</span>
          </div>
          <button
            type="button"
            className="text-xs font-medium underline cursor-pointer"
            onClick={() => setBannerError(null)}
          >
            Dismiss
          </button>
        </div>
      )}
      {bannerSuccess && (
        <div className="flex items-center justify-between rounded-lg border border-[#BBF7D0] bg-[#ECFDF5] px-4 py-3 text-sm text-[#15803D]">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{bannerSuccess}</span>
          </div>
          <button
            type="button"
            className="text-xs font-medium underline cursor-pointer"
            onClick={() => setBannerSuccess(null)}
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <div className="relative sm:col-span-2">
              <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#78716C]" />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search by student name or roll number..."
                className="pl-9"
              />
            </div>
            <Select
              value={classFilter}
              onChange={(e) => setClassFilter(e.target.value)}
            >
              <option value="all">All Classes</option>
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.academic_year})
                </option>
              ))}
            </Select>
            <Select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="all">All Statuses</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* Roster Table */}
      <Card>
        <CardHeader>
          <CardTitle>Enrolled Students ({students.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {studentsQuery.isLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : students.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-[#D6CBBF] bg-[#FAF7F2]/60 py-12 text-center">
              <UserPlus className="h-8 w-8 text-[#78716C] mb-2" />
              <p className="text-sm font-medium text-[#141413]">
                {classes.length === 0
                  ? 'Create a class first to add students'
                  : 'No students match your current filter'}
              </p>
              <p className="mt-1 text-xs text-[#5C5852]">
                {classes.length === 0
                  ? 'Click "New Class" above to initialize your classroom.'
                  : 'Add individual students or import a CSV roster.'}
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-[#E6DDD1] text-xs font-semibold uppercase tracking-wider text-[#5C5852]">
                    <th className="py-3 pr-4">Roll No</th>
                    <th className="py-3 pr-4">Full Name</th>
                    <th className="py-3 pr-4">Class</th>
                    <th className="py-3 pr-4">Biometric Enrollment</th>
                    <th className="py-3 pr-4">Consent</th>
                    <th className="py-3 pr-4">Status</th>
                    <th className="py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFE7DC]">
                  {students.map((s) => (
                    <tr key={s.id} className="hover:bg-[#FAF7F2]">
                      <td className="py-3 pr-4 font-mono text-xs font-semibold text-[#C2410C]">
                        {s.roll_number}
                      </td>
                      <td className="py-3 pr-4 font-semibold text-[#141413]">
                        {s.full_name}
                      </td>
                      <td className="py-3 pr-4 text-[#5C5852]">
                        {s.class_name || '—'}
                      </td>
                      <td className="py-3 pr-4">
                        {s.embedding_count > 0 ? (
                          <Badge variant="success">
                            {s.embedding_count} encrypted vector
                            {s.embedding_count > 1 ? 's' : ''}
                          </Badge>
                        ) : (
                          <Badge variant="warning">Needs reference photo</Badge>
                        )}
                      </td>
                      <td className="py-3 pr-4">
                        <Badge variant={s.consent_obtained ? 'orange' : 'danger'}>
                          {s.consent_obtained ? 'Consented' : 'Missing'}
                        </Badge>
                      </td>
                      <td className="py-3 pr-4">
                        <button
                          type="button"
                          onClick={() => deactivateMutation.mutate(s)}
                          className="cursor-pointer"
                          title="Click to toggle active/inactive"
                        >
                          <Badge
                            variant={
                              s.status === 'active' ? 'success' : 'muted'
                            }
                          >
                            {s.status}
                          </Badge>
                        </button>
                      </td>
                      <td className="py-3 text-right">
                        <div className="inline-flex items-center gap-1">
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => {
                              setRefStudent(s)
                              setRefConsent(s.consent_obtained)
                              setRefModalError(null)
                            }}
                            title="Upload reference photos"
                          >
                            <Camera className="h-3.5 w-3.5" />
                            Photos
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => setHistoryStudent(s)}
                            title="Attendance history"
                          >
                            <History className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => openEditStudent(s)}
                            title="Edit student"
                          >
                            <Pencil className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => {
                              if (
                                window.confirm(
                                  `Delete ${s.full_name} and all biometric data permanently?`
                                )
                              ) {
                                deleteMutation.mutate(s.id)
                              }
                            }}
                            title="Delete student"
                            className="text-[#B91C1C] hover:bg-[#FEF2F2] hover:text-[#991B1B]"
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* New Class Dialog */}
      <Dialog
        open={showClassModal}
        onClose={() => setShowClassModal(false)}
        title="Create Classroom"
        description="Configure a new class cohort for attendance and seating."
      >
        <form
          onSubmit={(e: React.FormEvent) => {
            e.preventDefault()
            createClassMutation.mutate()
          }}
          className="space-y-4"
        >
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-[#5C5852]">
              Class Name
            </label>
            <Input
              required
              value={className}
              onChange={(e) => setClassName(e.target.value)}
              placeholder="e.g. CS-301 Machine Learning"
            />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-[#5C5852]">
              Academic Year
            </label>
            <Input
              required
              value={academicYear}
              onChange={(e) => setAcademicYear(e.target.value)}
              placeholder="2026-27"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="ghost"
              onClick={() => setShowClassModal(false)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              disabled={createClassMutation.isPending}
            >
              {createClassMutation.isPending ? 'Creating...' : 'Create Class'}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Add/Edit Student Dialog */}
      <Dialog
        open={showStudentModal}
        onClose={() => setShowStudentModal(false)}
        title={editingStudent ? 'Edit Student' : 'Add Student'}
        description="Student identity and class assignment."
      >
        <form
          onSubmit={(e: React.FormEvent) => {
            e.preventDefault()
            saveStudentMutation.mutate()
          }}
          className="space-y-4"
        >
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-[#5C5852]">
              Roll Number / Student ID
            </label>
            <Input
              required
              value={rollNumber}
              onChange={(e) => setRollNumber(e.target.value)}
              placeholder="e.g. 24CS001"
            />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-[#5C5852]">
              Full Name
            </label>
            <Input
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="e.g. Aarav Sharma"
            />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-[#5C5852]">Class</label>
            <Select
              required
              value={studentClassId}
              onChange={(e) => setStudentClassId(e.target.value)}
            >
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.academic_year})
                </option>
              ))}
            </Select>
          </div>
          <label className="flex items-center gap-2 text-xs text-[#5C5852] cursor-pointer">
            <input
              type="checkbox"
              checked={consentObtained}
              onChange={(e) => setConsentObtained(e.target.checked)}
              className="rounded border-[#D6CBBF] accent-[#EA580C]"
            />
            Student / guardian biometric consent obtained
          </label>
          <div className="space-y-1.5 rounded-lg border border-dashed border-[#D6CBBF] bg-[#FAF7F2] p-3">
            <label className="text-xs font-semibold text-[#141413] block">
              Reference Face Photos (Recommended for instant recognition)
            </label>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              onChange={(e) => setStudentPhotoFiles(e.target.files)}
              className="block w-full text-xs text-[#5C5852] file:mr-3 file:rounded-md file:border file:border-[#FED7AA] file:bg-[#FFF4EC] file:px-2.5 file:py-1 file:text-xs file:font-semibold file:text-[#C2410C] cursor-pointer"
            />
          </div>
          {modalError && (
            <div className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-2.5 text-xs text-[#B91C1C]">
              {modalError}
            </div>
          )}
          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="ghost"
              onClick={() => setShowStudentModal(false)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              disabled={saveStudentMutation.isPending}
            >
              {saveStudentMutation.isPending ? 'Saving...' : 'Save Student'}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Reference Photo Upload Dialog */}
      <Dialog
        open={Boolean(refStudent)}
        onClose={() => setRefStudent(null)}
        title={`Enroll Reference Photos — ${refStudent?.full_name || ''}`}
        description="Upload 1–5 clear frontal/semi-profile photos. Embeddings are encrypted at rest and never exposed to the browser."
      >
        <div className="space-y-4">
          <div className="rounded-xl border border-dashed border-[#D6CBBF] bg-[#FAF7F2] p-6 text-center">
            <Upload className="mx-auto h-7 w-7 text-[#EA580C] mb-2" />
            <p className="text-sm font-medium text-[#141413]">
              Select JPEG or PNG face photographs
            </p>
            <p className="mt-1 text-xs text-[#5C5852]">
              Multiple angles improve distant &amp; partially occluded recognition.
            </p>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              onChange={(e) => setRefFiles(e.target.files)}
              className="mt-4 block w-full text-xs text-[#5C5852] file:mr-4 file:rounded-lg file:border file:border-[#FED7AA] file:bg-[#FFF4EC] file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-[#C2410C] hover:file:bg-[#FFEDD5] cursor-pointer"
            />
          </div>
          <label className="flex items-center gap-2 text-xs text-[#5C5852] cursor-pointer">
            <input
              type="checkbox"
              checked={refConsent}
              onChange={(e) => setRefConsent(e.target.checked)}
              className="rounded border-[#D6CBBF] accent-[#EA580C]"
            />
            I confirm institutional &amp; student consent is on file for this
            enrollment.
          </label>
          {refModalError && (
            <div className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-2.5 text-xs text-[#B91C1C]">
              {refModalError}
            </div>
          )}
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setRefStudent(null)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              disabled={!refFiles || !refConsent || uploadRefMutation.isPending}
              onClick={() => uploadRefMutation.mutate()}
            >
              {uploadRefMutation.isPending
                ? 'Generating Embeddings...'
                : 'Generate Encrypted Embeddings'}
            </Button>
          </div>
        </div>
      </Dialog>

      {/* Bulk CSV Import Dialog */}
      <Dialog
        open={showCsvModal}
        onClose={() => setShowCsvModal(false)}
        title="Bulk Import Students (CSV)"
        description="Upload a CSV with columns: roll_number, full_name, consent_obtained (optional)."
      >
        <div className="space-y-4">
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-[#5C5852]">
              Target Class
            </label>
            <Select
              value={csvClassId}
              onChange={(e) => setCsvClassId(e.target.value)}
            >
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          </div>
          <input
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
            className="block w-full text-xs text-[#5C5852] file:mr-4 file:rounded-lg file:border file:border-[#FED7AA] file:bg-[#FFF4EC] file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-[#C2410C]"
          />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setShowCsvModal(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              disabled={!csvFile || !csvClassId || csvImportMutation.isPending}
              onClick={() => csvImportMutation.mutate()}
            >
              {csvImportMutation.isPending ? 'Importing...' : 'Import CSV'}
            </Button>
          </div>
        </div>
      </Dialog>

      {/* Student Attendance History Dialog */}
      <Dialog
        open={Boolean(historyStudent)}
        onClose={() => setHistoryStudent(null)}
        title={`Attendance History — ${historyStudent?.full_name || ''}`}
        description={`Roll No: ${historyStudent?.roll_number || ''}`}
        maxWidthClass="max-w-2xl"
      >
        {historyQuery.isLoading ? (
          <Skeleton className="h-40 w-full" />
        ) : (historyQuery.data || []).length === 0 ? (
          <p className="py-8 text-center text-sm text-[#5C5852]">
            No attendance sessions recorded for this student yet.
          </p>
        ) : (
          <div className="max-h-80 overflow-y-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[#E6DDD1] text-xs font-semibold text-[#5C5852]">
                  <th className="py-2 pr-3">Date</th>
                  <th className="py-2 pr-3">Class</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Similarity</th>
                  <th className="py-2">Method</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EFE7DC]">
                {(historyQuery.data || []).map((item) => (
                  <tr key={item.session_id}>
                    <td className="py-2 pr-3 text-[#5C5852]">
                      {formatDateTime(item.capture_timestamp)}
                    </td>
                    <td className="py-2 pr-3 text-[#141413]">{item.class_name}</td>
                    <td className="py-2 pr-3">
                      <Badge
                        variant={
                          item.status === 'PRESENT'
                            ? 'success'
                            : item.status === 'ABSENT'
                            ? 'danger'
                            : 'warning'
                        }
                      >
                        {item.status}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3 font-mono text-xs tabular-nums">
                      {item.match_score !== null
                        ? item.match_score.toFixed(3)
                        : '—'}
                    </td>
                    <td className="py-2 text-xs text-[#5C5852]">
                      {item.verification_method}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Dialog>
    </motion.div>
  )
}

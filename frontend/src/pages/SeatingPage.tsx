import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import {
  Grid3X3,
  Save,
  Info,
  Camera,
  UserCheck,
  CheckCircle2,
  AlertCircle,
} from 'lucide-react'
import { apiRequest } from '@/lib/api'
import type {
  CameraCalibration,
  Classroom,
  SeatAssignment,
  SeatingConfig,
  Student,
} from '@/types'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Dialog } from '@/components/ui/dialog'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

export function SeatingPage() {
  const queryClient = useQueryClient()
  const [selectedClassId, setSelectedClassId] = useState<string>('')
  const [rows, setRows] = useState(10)
  const [columns, setColumns] = useState(10)
  const [seats, setSeats] = useState<SeatAssignment[]>([])
  const [calibration, setCalibration] = useState<CameraCalibration>({
    roi: { x: 0.05, y: 0.1, width: 0.9, height: 0.85 },
    notes: 'Front podium landscape mount covering rows 1 to N',
  })
  const [activeSeat, setActiveSeat] = useState<{
    row: number
    col: number
  } | null>(null)
  const [statusMsg, setStatusMsg] = useState<string | null>(null)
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

  const seatingQuery = useQuery({
    queryKey: ['seating', selectedClassId],
    enabled: Boolean(selectedClassId),
    queryFn: () => apiRequest<SeatingConfig>(`/seating/${selectedClassId}`),
  })

  const studentsQuery = useQuery({
    queryKey: ['students', selectedClassId],
    enabled: Boolean(selectedClassId),
    queryFn: () =>
      apiRequest<Student[]>(`/students?class_id=${selectedClassId}&status_filter=active`),
  })

  useEffect(() => {
    if (seatingQuery.data) {
      setRows(seatingQuery.data.rows)
      setColumns(seatingQuery.data.columns)
      setSeats(seatingQuery.data.seats)
      if (seatingQuery.data.camera_calibration) {
        setCalibration(seatingQuery.data.camera_calibration)
      }
    }
  }, [seatingQuery.data])

  const saveMutation = useMutation({
    mutationFn: () =>
      apiRequest<SeatingConfig>(`/seating/${selectedClassId}`, {
        method: 'PUT',
        body: {
          rows,
          columns,
          camera_calibration: calibration,
          seats: seats
            .filter((s) => s.student_id)
            .map((s) => ({
              student_id: s.student_id,
              row_number: s.row_number,
              seat_number: s.seat_number,
            })),
        },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['seating', selectedClassId] })
      setStatusMsg('Seating arrangement and camera calibration saved.')
      setErrorMsg(null)
    },
    onError: (err: Error) => {
      setErrorMsg(err.message)
      setStatusMsg(null)
    },
  })

  const classes = classesQuery.data || []
  const students = studentsQuery.data || []

  const getSeat = (r: number, c: number): SeatAssignment | undefined =>
    seats.find((s) => s.row_number === r && s.seat_number === c)

  const assignStudentToSeat = (studentId: string | null) => {
    if (!activeSeat) return
    setSeats((prev) => {
      const filtered = prev.filter(
        (s) =>
          !(s.row_number === activeSeat.row && s.seat_number === activeSeat.col) &&
          (!studentId || s.student_id !== studentId)
      )
      if (!studentId) return filtered
      const student = students.find((st) => st.id === studentId)
      return [
        ...filtered,
        {
          row_number: activeSeat.row,
          seat_number: activeSeat.col,
          student_id: studentId,
          student_name: student?.full_name || null,
          roll_number: student?.roll_number || null,
        },
      ]
    })
    setActiveSeat(null)
  }

  const assignedIds = new Set(seats.map((s) => s.student_id).filter(Boolean))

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
            Classroom Seating &amp; Calibration
          </h1>
          <p className="mt-1 text-sm text-[#5C5852]">
            Configure seating grids and camera regions for supporting
            verification.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Select
            value={selectedClassId}
            onChange={(e) => setSelectedClassId(e.target.value)}
            className="w-56"
          >
            {classes.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </Select>
          <Button
            variant="primary"
            disabled={!selectedClassId || saveMutation.isPending}
            onClick={() => saveMutation.mutate()}
          >
            <Save className="h-4 w-4" />
            {saveMutation.isPending ? 'Saving...' : 'Save Layout'}
          </Button>
        </div>
      </div>

      {/* Policy Notice */}
      <div className="flex items-start gap-3 rounded-xl border border-[#FED7AA] bg-[#FFF4EC] p-4 text-sm text-[#9A3412]">
        <Info className="h-5 w-5 text-[#EA580C] shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold text-[#141413]">
            Supporting Evidence Only:
          </span>{' '}
          Seat coordinates help flag seating mismatches and disambiguate
          uncertain observations, but AttendAI never marks a student present
          based solely on an occupied seat.
        </div>
      </div>

      {statusMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-[#BBF7D0] bg-[#ECFDF5] px-4 py-3 text-sm text-[#15803D]">
          <CheckCircle2 className="h-4 w-4" />
          <span>{statusMsg}</span>
        </div>
      )}
      {errorMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
          <AlertCircle className="h-4 w-4" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Grid Controls & Camera Calibration */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Grid3X3 className="h-4 w-4 text-[#EA580C]" />
              Grid Dimensions
            </CardTitle>
            <CardDescription>Supports up to 100+ seats</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[#5C5852]">Rows</label>
                <Input
                  type="number"
                  min={1}
                  max={20}
                  value={rows}
                  onChange={(e) => setRows(Math.max(1, Number(e.target.value)))}
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[#5C5852]">Columns</label>
                <Input
                  type="number"
                  min={1}
                  max={20}
                  value={columns}
                  onChange={(e) =>
                    setColumns(Math.max(1, Number(e.target.value)))
                  }
                />
              </div>
            </div>
            <div className="flex items-center justify-between text-xs text-[#5C5852] pt-1">
              <span>Assigned seats: {assignedIds.size}</span>
              <span>
                Vacant seats: {Math.max(0, rows * columns - assignedIds.size)}
              </span>
            </div>
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Camera className="h-4 w-4 text-[#141413]" />
              Classroom Camera Calibration
            </CardTitle>
            <CardDescription>
              Normalized frame ROI (0.0 – 1.0) mapping classroom seating depth
            </CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="space-y-1">
              <label className="text-xs font-medium text-[#5C5852]">ROI X Start</label>
              <Input
                type="number"
                step="0.05"
                min={0}
                max={0.9}
                value={calibration.roi?.x ?? 0.05}
                onChange={(e) =>
                  setCalibration((c) => ({
                    ...c,
                    roi: {
                      x: Number(e.target.value),
                      y: c.roi?.y ?? 0.1,
                      width: c.roi?.width ?? 0.9,
                      height: c.roi?.height ?? 0.85,
                    },
                  }))
                }
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-[#5C5852]">ROI Y Start</label>
              <Input
                type="number"
                step="0.05"
                min={0}
                max={0.9}
                value={calibration.roi?.y ?? 0.1}
                onChange={(e) =>
                  setCalibration((c) => ({
                    ...c,
                    roi: {
                      x: c.roi?.x ?? 0.05,
                      y: Number(e.target.value),
                      width: c.roi?.width ?? 0.9,
                      height: c.roi?.height ?? 0.85,
                    },
                  }))
                }
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-[#5C5852]">ROI Width</label>
              <Input
                type="number"
                step="0.05"
                min={0.1}
                max={1}
                value={calibration.roi?.width ?? 0.9}
                onChange={(e) =>
                  setCalibration((c) => ({
                    ...c,
                    roi: {
                      x: c.roi?.x ?? 0.05,
                      y: c.roi?.y ?? 0.1,
                      width: Number(e.target.value),
                      height: c.roi?.height ?? 0.85,
                    },
                  }))
                }
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-[#5C5852]">ROI Height</label>
              <Input
                type="number"
                step="0.05"
                min={0.1}
                max={1}
                value={calibration.roi?.height ?? 0.85}
                onChange={(e) =>
                  setCalibration((c) => ({
                    ...c,
                    roi: {
                      x: c.roi?.x ?? 0.05,
                      y: c.roi?.y ?? 0.1,
                      width: c.roi?.width ?? 0.9,
                      height: Number(e.target.value),
                    },
                  }))
                }
              />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Visual Seating Grid */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>Interactive Classroom Grid</CardTitle>
              <CardDescription>
                Click any seat to assign or reassign a student. Front podium is
                at the top.
              </CardDescription>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <Badge variant="orange">Assigned</Badge>
              <Badge variant="muted">Vacant</Badge>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          {seatingQuery.isLoading ? (
            <Skeleton className="h-96 w-full" />
          ) : (
            <div className="space-y-4">
              <div className="mx-auto max-w-md rounded-lg border border-[#141413] bg-[#141413] py-1.5 text-center text-xs font-semibold tracking-widest uppercase text-white">
                Teacher Podium / Camera Position
              </div>

              <div className="overflow-x-auto pb-2">
                <div
                  className="grid gap-2 min-w-[640px]"
                  style={{
                    gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))`,
                  }}
                >
                  {Array.from({ length: rows }).map((_, rIdx) =>
                    Array.from({ length: columns }).map((__, cIdx) => {
                      const rowNum = rIdx + 1
                      const colNum = cIdx + 1
                      const seat = getSeat(rowNum, colNum)
                      const occupied = Boolean(seat?.student_id)
                      return (
                        <button
                          key={`${rowNum}-${colNum}`}
                          type="button"
                          onClick={() =>
                            setActiveSeat({ row: rowNum, col: colNum })
                          }
                          className={cn(
                            'flex flex-col items-start justify-between rounded-lg border p-2 text-left transition-colors cursor-pointer min-h-[68px]',
                            occupied
                              ? 'border-[#FED7AA] bg-[#FFF4EC] hover:bg-[#FFEDD5]'
                              : 'border-dashed border-[#D6CBBF] bg-[#FAF7F2]/70 hover:border-[#EA580C]/50 hover:bg-[#FAF7F2]'
                          )}
                        >
                          <span className="text-[10px] font-mono text-[#78716C]">
                            R{rowNum}-C{colNum}
                          </span>
                          {occupied ? (
                            <div className="w-full min-w-0">
                              <p className="truncate text-xs font-semibold text-[#141413]">
                                {seat?.student_name || 'Assigned'}
                              </p>
                              <p className="truncate text-[10px] font-mono text-[#C2410C]">
                                {seat?.roll_number}
                              </p>
                            </div>
                          ) : (
                            <span className="text-[11px] text-[#8C857B]">
                              Vacant
                            </span>
                          )}
                        </button>
                      )
                    })
                  )}
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Seat Assignment Dialog */}
      <Dialog
        open={Boolean(activeSeat)}
        onClose={() => setActiveSeat(null)}
        title={`Assign Seat R${activeSeat?.row}-C${activeSeat?.col}`}
        description="Select a student from the active class roster or mark seat vacant."
      >
        <div className="space-y-3">
          <Button
            variant="outline"
            className="w-full justify-start text-[#5C5852]"
            onClick={() => assignStudentToSeat(null)}
          >
            Clear Seat (Mark Vacant)
          </Button>
          <div className="max-h-72 overflow-y-auto space-y-1.5 pr-1">
            {students.length === 0 ? (
              <p className="py-6 text-center text-sm text-[#5C5852]">
                No active students found in this class.
              </p>
            ) : (
              students.map((st) => {
                const alreadyAssigned = assignedIds.has(st.id)
                return (
                  <button
                    key={st.id}
                    type="button"
                    onClick={() => assignStudentToSeat(st.id)}
                    className="flex w-full items-center justify-between rounded-lg border border-[#E6DDD1] bg-[#FAF7F2] px-3 py-2.5 text-left hover:border-[#EA580C] hover:bg-[#FFF4EC] cursor-pointer"
                  >
                    <div>
                      <p className="text-sm font-medium text-[#141413]">
                        {st.full_name}
                      </p>
                      <p className="text-xs font-mono text-[#5C5852]">
                        {st.roll_number}
                      </p>
                    </div>
                    {alreadyAssigned && (
                      <Badge variant="muted">
                        <UserCheck className="h-3 w-3" />
                        Seated
                      </Badge>
                    )}
                  </button>
                )
              })
            )}
          </div>
        </div>
      </Dialog>
    </motion.div>
  )
}

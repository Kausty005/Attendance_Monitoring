import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { Download, FileSpreadsheet, History, Search } from 'lucide-react'
import { apiRequest, getApiBaseUrl, getStoredToken } from '@/lib/api'
import { formatDateTime, formatPercent } from '@/lib/utils'
import type { AttendanceSessionSummary, Classroom } from '@/types'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'

export function HistoryPage() {
  const navigate = useNavigate()
  const [classId, setClassId] = useState('all')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [search, setSearch] = useState('')

  const classesQuery = useQuery({
    queryKey: ['classes'],
    queryFn: () => apiRequest<Classroom[]>('/classes'),
  })

  const sessionsQuery = useQuery({
    queryKey: ['attendance-history', classId, startDate, endDate, search],
    queryFn: () => {
      const params = new URLSearchParams()
      if (classId !== 'all') params.set('class_id', classId)
      if (startDate) params.set('start_date', startDate)
      if (endDate) params.set('end_date', endDate)
      if (search.trim()) params.set('search', search.trim())
      const qs = params.toString()
      return apiRequest<AttendanceSessionSummary[]>(
        `/reports/sessions${qs ? `?${qs}` : ''}`
      )
    },
  })

  const handleExport = async (format: 'csv' | 'xlsx') => {
    const params = new URLSearchParams({ format })
    if (classId !== 'all') params.set('class_id', classId)
    if (startDate) params.set('start_date', startDate)
    if (endDate) params.set('end_date', endDate)
    const token = getStoredToken()
    const res = await fetch(
      `${getApiBaseUrl()}/reports/attendance?${params.toString()}`,
      {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      }
    )
    if (!res.ok) return
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `attendai-report.${format}`
    a.click()
    URL.revokeObjectURL(url)
  }

  const classes = classesQuery.data || []
  const sessions = sessionsQuery.data || []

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
            Attendance History &amp; Reports
          </h1>
          <p className="mt-1 text-sm text-[#5C5852]">
            Search historical sessions and export verified attendance logs.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" onClick={() => handleExport('csv')}>
            <Download className="h-4 w-4" />
            Export CSV
          </Button>
          <Button variant="primary" onClick={() => handleExport('xlsx')}>
            <FileSpreadsheet className="h-4 w-4" />
            Export Excel
          </Button>
        </div>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#78716C]" />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search class or teacher..."
                className="pl-9"
              />
            </div>
            <Select
              value={classId}
              onChange={(e) => setClassId(e.target.value)}
            >
              <option value="all">All Classes</option>
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
            <Input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
            />
            <Input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
            />
          </div>
        </CardContent>
      </Card>

      {/* Sessions Table */}
      <Card>
        <CardHeader>
          <CardTitle>Recorded Sessions ({sessions.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {sessionsQuery.isLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : sessions.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-[#D6CBBF] bg-[#FAF7F2]/60 py-12 text-center">
              <History className="h-8 w-8 text-[#78716C] mb-2" />
              <p className="text-sm font-medium text-[#141413]">
                No sessions found for the selected filters
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-[#E6DDD1] text-xs font-semibold uppercase tracking-wider text-[#5C5852]">
                    <th className="py-3 pr-4">Date &amp; Time</th>
                    <th className="py-3 pr-4">Class</th>
                    <th className="py-3 pr-4">Teacher</th>
                    <th className="py-3 pr-4">Present</th>
                    <th className="py-3 pr-4">Unverified</th>
                    <th className="py-3 pr-4">Absent</th>
                    <th className="py-3 pr-4">Rate</th>
                    <th className="py-3 pr-4">Approval</th>
                    <th className="py-3 text-right">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFE7DC]">
                  {sessions.map((s) => {
                    const rate =
                      s.total_students > 0
                        ? (s.present_count / s.total_students) * 100
                        : 0
                    return (
                      <tr key={s.id} className="hover:bg-[#FAF7F2]">
                        <td className="py-3 pr-4 text-[#5C5852]">
                          {formatDateTime(s.capture_timestamp)}
                        </td>
                        <td className="py-3 pr-4 font-semibold text-[#141413]">
                          {s.class_name}
                        </td>
                        <td className="py-3 pr-4 text-[#5C5852]">
                          {s.teacher_name}
                        </td>
                        <td className="py-3 pr-4 font-semibold tabular-nums text-[#15803D]">
                          {s.present_count}
                        </td>
                        <td className="py-3 pr-4 font-semibold tabular-nums text-[#B45309]">
                          {s.unverified_count}
                        </td>
                        <td className="py-3 pr-4 font-semibold tabular-nums text-[#B91C1C]">
                          {s.absent_count}
                        </td>
                        <td className="py-3 pr-4 font-mono text-xs tabular-nums">
                          {formatPercent(rate)}
                        </td>
                        <td className="py-3 pr-4">
                          <Badge
                            variant={
                              s.approval_status === 'approved'
                                ? 'success'
                                : 'warning'
                            }
                          >
                            {s.approval_status}
                          </Badge>
                        </td>
                        <td className="py-3 text-right">
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => navigate(`/attendance/${s.id}`)}
                          >
                            Open
                          </Button>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </motion.div>
  )
}

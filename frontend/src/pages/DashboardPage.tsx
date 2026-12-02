import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  Users,
  UserCheck,
  UserX,
  HelpCircle,
  TrendingUp,
  Video,
  ArrowRight,
  Clock,
  GraduationCap,
  AlertTriangle,
  Grid3X3,
} from 'lucide-react'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts'
import { apiRequest } from '@/lib/api'
import { formatDateTime, formatPercent } from '@/lib/utils'
import type { DashboardMetrics } from '@/types'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'

export function DashboardPage() {
  const navigate = useNavigate()

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ['dashboard-metrics'],
    queryFn: () => apiRequest<DashboardMetrics>('/reports/dashboard'),
  })

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <Skeleton className="h-9 w-56" />
          <Skeleton className="h-11 w-44" />
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <Skeleton className="h-80 lg:col-span-2" />
          <Skeleton className="h-80" />
        </div>
      </div>
    )
  }

  if (isError || !data) {
    return (
      <Card className="border-[#FECACA]">
        <CardContent className="flex flex-col items-center justify-center py-12 text-center">
          <AlertTriangle className="h-10 w-10 text-[#B91C1C] mb-3" />
          <h2 className="text-lg font-semibold text-[#141413]">
            Failed to load dashboard
          </h2>
          <p className="mt-1 text-sm text-[#5C5852] max-w-md">
            {error instanceof Error
              ? error.message
              : 'Could not retrieve attendance metrics from the backend.'}
          </p>
          <Button variant="secondary" className="mt-4" onClick={() => refetch()}>
            Retry
          </Button>
        </CardContent>
      </Card>
    )
  }

  const kpis = [
    {
      label: 'Registered Students',
      value: data.total_students,
      icon: Users,
      iconColor: 'text-[#141413]',
      iconBg: 'bg-[#F3ECE3]',
    },
    {
      label: 'Present Today',
      value: data.present_today,
      icon: UserCheck,
      iconColor: 'text-[#15803D]',
      iconBg: 'bg-[#ECFDF5]',
    },
    {
      label: 'Absent Confirmed',
      value: data.absent_confirmed_today,
      icon: UserX,
      iconColor: 'text-[#B91C1C]',
      iconBg: 'bg-[#FEF2F2]',
    },
    {
      label: 'Unverified Students',
      value: data.unverified_today,
      icon: HelpCircle,
      iconColor: 'text-[#B45309]',
      iconBg: 'bg-[#FFFBEB]',
    },
    {
      label: 'Overall Attendance',
      value: formatPercent(data.overall_attendance_percentage),
      icon: TrendingUp,
      iconColor: 'text-[#C2410C]',
      iconBg: 'bg-[#FFF4EC]',
    },
  ]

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
            Attendance Overview
          </h1>
          <p className="mt-1 text-sm text-[#5C5852]">
            Monitor classroom recognition sessions, unverified cases, and daily
            trends.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            variant="secondary"
            onClick={() => navigate('/seating')}
          >
            <Grid3X3 className="h-4 w-4" />
            Seating Map
          </Button>
          <Button
            variant="primary"
            size="lg"
            onClick={() => navigate('/capture')}
            className="shrink-0"
          >
            <Video className="h-4 w-4" />
            Start Attendance
          </Button>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {kpis.map((kpi) => {
          const Icon = kpi.icon
          return (
            <Card key={kpi.label} className="hover:border-[#D6CBBF] transition-colors">
              <CardContent className="p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[#5C5852]">
                    {kpi.label}
                  </span>
                  <div className={`rounded-lg p-2 ${kpi.iconBg}`}>
                    <Icon className={`h-4 w-4 ${kpi.iconColor}`} />
                  </div>
                </div>
                <p className="mt-3 text-2xl font-bold tracking-tight tabular-nums text-[#141413]">
                  {kpi.value}
                </p>
              </CardContent>
            </Card>
          )
        })}
      </div>

      {/* Charts & Classes */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Attendance Trends</CardTitle>
            <CardDescription>
              Daily verified attendance rate across recorded sessions
            </CardDescription>
          </CardHeader>
          <CardContent>
            {data.attendance_trends.length === 0 ? (
              <div className="flex h-64 flex-col items-center justify-center rounded-lg border border-dashed border-[#D6CBBF] bg-[#FAF7F2]/60 text-center">
                <TrendingUp className="h-8 w-8 text-[#78716C] mb-2" />
                <p className="text-sm font-medium text-[#141413]">
                  No trend data yet
                </p>
                <p className="mt-1 text-xs text-[#5C5852]">
                  Complete and approve your first attendance capture to view
                  trends.
                </p>
              </div>
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.attendance_trends}>
                    <defs>
                      <linearGradient id="attendRateGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#EA580C" stopOpacity={0.22} />
                        <stop offset="95%" stopColor="#EA580C" stopOpacity={0.0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E6DDD1" />
                    <XAxis
                      dataKey="date"
                      stroke="#78716C"
                      fontSize={12}
                      tickLine={false}
                    />
                    <YAxis
                      stroke="#78716C"
                      fontSize={12}
                      domain={[0, 100]}
                      tickFormatter={(v) => `${v}%`}
                      tickLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#FFFFFF',
                        borderColor: '#E6DDD1',
                        borderRadius: '0.5rem',
                        color: '#141413',
                        boxShadow: '0 4px 12px rgba(20,20,19,0.08)',
                      }}
                      formatter={(val: unknown) => [
                        `${Number(val).toFixed(1)}%`,
                        'Attendance Rate',
                      ]}
                    />
                    <Area
                      type="monotone"
                      dataKey="present_rate"
                      stroke="#EA580C"
                      strokeWidth={2}
                      fillOpacity={1}
                      fill="url(#attendRateGrad)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Class Overview */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Classes Overview</CardTitle>
              <CardDescription>Active cohorts &amp; rosters</CardDescription>
            </div>
            <Link
              to="/students"
              className="text-xs font-semibold text-[#EA580C] hover:text-[#C2410C] hover:underline"
            >
              Manage
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.classes_overview.length === 0 ? (
              <div className="rounded-lg border border-dashed border-[#D6CBBF] bg-[#FAF7F2]/60 p-6 text-center">
                <GraduationCap className="mx-auto h-7 w-7 text-[#78716C] mb-2" />
                <p className="text-sm text-[#5C5852]">
                  No classes configured yet.
                </p>
                <Button
                  variant="secondary"
                  size="sm"
                  className="mt-3"
                  onClick={() => navigate('/students')}
                >
                  Set up classes
                </Button>
              </div>
            ) : (
              data.classes_overview.map((cls) => (
                <div
                  key={cls.id}
                  className="flex items-center justify-between rounded-lg border border-[#E6DDD1] bg-[#FAF7F2]/70 p-3"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-[#141413]">
                      {cls.name}
                    </p>
                    <p className="text-xs text-[#5C5852]">
                      {cls.academic_year} &middot; {cls.rows}x{cls.columns} seats
                    </p>
                  </div>
                  <Badge variant="orange">{cls.student_count} students</Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Recent Sessions */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle>Recent Attendance Sessions</CardTitle>
            <CardDescription>
              Review AI detections and approve pending classroom sessions
            </CardDescription>
          </div>
          <Link
            to="/history"
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#EA580C] hover:text-[#C2410C] hover:underline"
          >
            View all <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </CardHeader>
        <CardContent>
          {data.recent_sessions.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-[#D6CBBF] bg-[#FAF7F2]/60 py-10 text-center">
              <Clock className="h-8 w-8 text-[#78716C] mb-2" />
              <p className="text-sm font-medium text-[#141413]">
                No attendance sessions recorded yet
              </p>
              <p className="mt-1 text-xs text-[#5C5852]">
                Capture a 5–10 second classroom video to run AI recognition.
              </p>
              <Button
                variant="primary"
                size="sm"
                className="mt-4"
                onClick={() => navigate('/capture')}
              >
                <Video className="h-3.5 w-3.5" />
                Start First Capture
              </Button>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-[#E6DDD1] text-xs font-semibold uppercase tracking-wider text-[#5C5852]">
                    <th className="py-3 pr-4">Class</th>
                    <th className="py-3 pr-4">Captured</th>
                    <th className="py-3 pr-4">Processing</th>
                    <th className="py-3 pr-4">Present</th>
                    <th className="py-3 pr-4">Unverified</th>
                    <th className="py-3 pr-4">Absent</th>
                    <th className="py-3 pr-4">Approval</th>
                    <th className="py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFE7DC]">
                  {data.recent_sessions.map((session) => (
                    <tr key={session.id} className="hover:bg-[#FAF7F2]">
                      <td className="py-3 pr-4 font-semibold text-[#141413]">
                        {session.class_name}
                      </td>
                      <td className="py-3 pr-4 text-[#5C5852]">
                        {formatDateTime(session.capture_timestamp)}
                      </td>
                      <td className="py-3 pr-4">
                        <Badge
                          variant={
                            session.processing_status === 'completed'
                              ? 'success'
                              : session.processing_status === 'failed'
                              ? 'danger'
                              : 'orange'
                          }
                        >
                          {session.processing_status}
                        </Badge>
                      </td>
                      <td className="py-3 pr-4 font-semibold tabular-nums text-[#15803D]">
                        {session.present_count}
                      </td>
                      <td className="py-3 pr-4 font-semibold tabular-nums text-[#B45309]">
                        {session.unverified_count}
                      </td>
                      <td className="py-3 pr-4 font-semibold tabular-nums text-[#B91C1C]">
                        {session.absent_count}
                      </td>
                      <td className="py-3 pr-4">
                        <Badge
                          variant={
                            session.approval_status === 'approved'
                              ? 'success'
                              : 'warning'
                          }
                        >
                          {session.approval_status === 'approved'
                            ? 'Approved'
                            : 'Pending Review'}
                        </Badge>
                      </td>
                      <td className="py-3 text-right">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => navigate(`/attendance/${session.id}`)}
                        >
                          {session.approval_status === 'approved'
                            ? 'View'
                            : 'Review'}
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </motion.div>
  )
}

import { useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard,
  Users,
  Grid3X3,
  Video,
  History,
  LogOut,
  Menu,
  X,
  ScanFace,
  ShieldCheck,
} from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

const navItems = [
  { to: '/', label: 'Dashboard', shortLabel: 'Home', icon: LayoutDashboard, end: true, studentAllowed: true },
  { to: '/verify', label: '1:1 Check-In', shortLabel: '1:1 Scan', icon: ScanFace, studentAllowed: true },
  { to: '/capture', label: 'Classroom Capture', shortLabel: 'Capture', icon: Video, studentAllowed: false },
  { to: '/students', label: 'Students', shortLabel: 'Students', icon: Users, studentAllowed: false },
  { to: '/seating', label: 'Seating Map', shortLabel: 'Seating', icon: Grid3X3, studentAllowed: false },
  { to: '/history', label: 'History & Reports', shortLabel: 'History', icon: History, studentAllowed: false },
]

function getPageTitle(pathname: string): string {
  if (pathname === '/') return 'Overview'
  if (pathname.startsWith('/verify')) return '1:1 Mobile Biometric Check-In'
  if (pathname.startsWith('/capture')) return 'Classroom Capture'
  if (pathname.startsWith('/students')) return 'Student Directory'
  if (pathname.startsWith('/seating')) return 'Seating & Calibration'
  if (pathname.startsWith('/attendance')) return 'Session Verification'
  if (pathname.startsWith('/history')) return 'Attendance History'
  return 'AttendAI'
}

export function AppShell() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [mobileOpen, setMobileOpen] = useState(false)
  const isStudent = user?.role === 'student'
  const visibleNavItems = isStudent
    ? navItems.filter((item) => item.studentAllowed)
    : navItems

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-[#F3ECE3] border-r border-[#E6DDD1] px-4 py-5">
      <div className="space-y-6">
        {/* Brand */}
        <Link
          to="/"
          onClick={() => setMobileOpen(false)}
          className="flex items-center gap-3 px-2 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#EA580C]"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#141413] text-white">
            <ScanFace className="h-5 w-5 text-[#FB923C]" />
          </div>
          <div>
            <span className="text-base font-bold tracking-tight text-[#141413]">
              AttendAI
            </span>
            <p className="text-[11px] font-medium text-[#5C5852]">
              Academic Vision
            </p>
          </div>
        </Link>

        {/* Primary CTA */}
        <Button
          variant="primary"
          size="lg"
          className="w-full justify-start"
          onClick={() => {
            setMobileOpen(false)
            navigate(isStudent ? '/verify' : '/capture')
          }}
        >
          {isStudent ? <ScanFace className="h-4 w-4" /> : <Video className="h-4 w-4" />}
          {isStudent ? 'Mark My Attendance' : 'Start Attendance'}
        </Button>

        {/* Nav Links */}
        <nav aria-label="Primary navigation" className="space-y-1">
          {visibleNavItems.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#EA580C]',
                    isActive
                      ? 'bg-[#FFF4EC] text-[#C2410C] border border-[#FED7AA]'
                      : 'text-[#5C5852] border border-transparent hover:bg-[#EAE1D5] hover:text-[#141413]'
                  )
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            )
          })}
        </nav>
      </div>

      {/* User & Privacy Footer */}
      <div className="space-y-3 border-t border-[#E6DDD1] pt-4">
        <div className="flex items-center gap-2 rounded-lg border border-[#E6DDD1] bg-white/80 px-3 py-2 text-xs text-[#5C5852]">
          <ShieldCheck className="h-4 w-4 text-[#15803D] shrink-0" />
          <span>Encrypted Biometrics</span>
        </div>

        <div className="flex items-center justify-between gap-2 px-1">
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-[#141413]">
              {user?.name || 'Faculty'}
            </p>
            <div className="mt-0.5 flex items-center gap-1.5">
              <Badge
                variant={user?.role === 'admin' ? 'dark' : 'orange'}
                className="px-2 py-0 text-[10px] uppercase tracking-wider"
              >
                {user?.role || 'teacher'}
              </Badge>
            </div>
          </div>
          <Button
            variant="ghost"
            size="icon"
            onClick={handleLogout}
            title="Sign out"
            aria-label="Sign out"
          >
            <LogOut className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen bg-[#FAF7F2] text-[#141413] flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block lg:w-64 lg:shrink-0 lg:sticky lg:top-0 lg:h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-[#141413]/40"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 w-64 h-full">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-4 rounded-lg p-1.5 text-[#5C5852] hover:bg-[#EAE1D5] hover:text-[#141413]"
              aria-label="Close navigation"
            >
              <X className="h-4 w-4" />
            </button>
            {sidebarContent}
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0 pb-16 sm:pb-0">
        {/* Sticky Top Utility Bar (Desktop + Mobile) */}
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-[#E6DDD1] bg-[#FAF7F2]/95 px-4 sm:px-6 lg:px-8 backdrop-blur-xs">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg p-2 text-[#5C5852] hover:bg-[#EFE7DC] hover:text-[#141413] lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 text-sm">
              <span className="font-semibold text-[#141413] lg:hidden">
                AttendAI
              </span>
              <span className="text-[#CFC2B0] lg:hidden">/</span>
              <span className="font-medium text-[#5C5852]">
                {getPageTitle(location.pathname)}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {!isStudent && (
              <>
                <Button
                  size="sm"
                  variant="secondary"
                  className="hidden sm:inline-flex"
                  onClick={() => navigate('/students')}
                >
                  <Users className="h-3.5 w-3.5" />
                  Students
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  className="hidden sm:inline-flex"
                  onClick={() => navigate('/history')}
                >
                  <History className="h-3.5 w-3.5" />
                  Reports
                </Button>
              </>
            )}
            <Button
              size="sm"
              variant={isStudent ? 'primary' : 'secondary'}
              onClick={() => navigate('/verify')}
            >
              <ScanFace className="h-3.5 w-3.5" />
              1:1 Check-In
            </Button>
            {!isStudent && (
              <Button
                size="sm"
                variant="primary"
                onClick={() => navigate('/capture')}
              >
                <Video className="h-3.5 w-3.5" />
                Capture
              </Button>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>

        {/* Mobile Bottom Quick-Access Bar */}
        <nav
          aria-label="Mobile quick navigation"
          className="fixed bottom-0 inset-x-0 z-30 flex items-center justify-around border-t border-[#E6DDD1] bg-white/95 py-1.5 backdrop-blur-xs sm:hidden"
        >
          {visibleNavItems.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    'flex flex-col items-center gap-0.5 rounded-md px-2.5 py-1 text-[11px] font-medium',
                    isActive ? 'text-[#EA580C]' : 'text-[#5C5852]'
                  )
                }
              >
                <Icon className="h-4 w-4" />
                <span>{item.shortLabel}</span>
              </NavLink>
            )
          })}
        </nav>
      </div>
    </div>
  )
}

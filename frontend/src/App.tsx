import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AuthProvider } from '@/context/AuthContext'
import { ProtectedRoute } from '@/components/layout/ProtectedRoute'
import { AppShell } from '@/components/layout/AppShell'
import { LoginPage } from '@/pages/LoginPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { StudentsPage } from '@/pages/StudentsPage'
import { SeatingPage } from '@/pages/SeatingPage'
import { CapturePage } from '@/pages/CapturePage'
import { VerifyCheckInPage } from '@/pages/VerifyCheckInPage'
import { AttendanceResultsPage } from '@/pages/AttendanceResultsPage'
import { HistoryPage } from '@/pages/HistoryPage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: 1,
    },
  },
})

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<ProtectedRoute />}>
              <Route element={<AppShell />}>
                <Route path="/" element={<DashboardPage />} />
                <Route path="/students" element={<StudentsPage />} />
                <Route path="/seating" element={<SeatingPage />} />
                <Route path="/capture" element={<CapturePage />} />
                <Route path="/verify" element={<VerifyCheckInPage />} />
                <Route
                  path="/attendance/:sessionId"
                  element={<AttendanceResultsPage />}
                />
                <Route path="/history" element={<HistoryPage />} />
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  )
}

export default App

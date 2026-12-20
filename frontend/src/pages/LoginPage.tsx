import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ScanFace, Lock, Mail, AlertCircle, ArrowRight, ShieldCheck } from 'lucide-react'
import { useAuth } from '@/context/AuthContext'
import { ApiError } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      await login(email.trim(), password)
      const dest = email.trim().toLowerCase() === 'student@attendai.edu' ? '/verify' : '/'
      navigate(dest, { replace: true })
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail)
      } else {
        setError('Unable to reach AttendAI server. Please try again.')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#FAF7F2] flex flex-col items-center justify-center p-4">
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25 }}
        className="w-full max-w-md"
      >
        <div className="mb-7 flex flex-col items-center text-center">
          <div className="mb-3.5 flex h-12 w-12 items-center justify-center rounded-xl bg-[#141413] text-white shadow-sm">
            <ScanFace className="h-6 w-6 text-[#FB923C]" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-[#141413]">
            AttendAI
          </h1>
          <p className="mt-1 text-sm text-[#5C5852]">
            Institutional Classroom Attendance Platform
          </p>
        </div>

        <Card className="border-[#E6DDD1] bg-white">
          <CardHeader className="border-b border-[#F3ECE3] pb-4">
            <CardTitle>Sign in to your account</CardTitle>
            <CardDescription>
              Faculty, administrators, and student 1:1 self check-in.
            </CardDescription>
          </CardHeader>
          <CardContent className="pt-5">
            <form onSubmit={handleSubmit} className="space-y-4">
              {error && (
                <div className="flex items-start gap-2.5 rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-3 text-sm text-[#B91C1C]">
                  <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              <div className="space-y-1.5">
                <label
                  htmlFor="login-email"
                  className="text-xs font-semibold uppercase tracking-wide text-[#5C5852]"
                >
                  Institutional Email
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#78716C]" />
                  <Input
                    id="login-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="teacher@attendai.edu"
                    className="pl-9"
                    autoComplete="email"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="login-password"
                  className="text-xs font-semibold uppercase tracking-wide text-[#5C5852]"
                >
                  Password
                </label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#78716C]" />
                  <Input
                    id="login-password"
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    className="pl-9"
                    autoComplete="current-password"
                  />
                </div>
              </div>

              <Button
                type="submit"
                variant="primary"
                size="lg"
                className="w-full mt-2"
                disabled={loading}
              >
                {loading ? 'Signing in...' : 'Sign In'}
                {!loading && <ArrowRight className="h-4 w-4" />}
              </Button>

              <div className="grid grid-cols-3 gap-2 pt-1">
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setEmail('teacher@attendai.edu')
                    setPassword('Teacher@12345')
                  }}
                >
                  Teacher Demo
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setEmail('student@attendai.edu')
                    setPassword('Student@12345')
                  }}
                >
                  Student Demo
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setEmail('admin@attendai.edu')
                    setPassword('Admin@12345')
                  }}
                >
                  Admin Demo
                </Button>
              </div>
            </form>

            <div className="mt-5 rounded-lg border border-[#E6DDD1] bg-[#FAF7F2] p-3.5 text-xs text-[#5C5852]">
              <div className="flex items-center gap-1.5 font-semibold text-[#141413] mb-1">
                <ShieldCheck className="h-4 w-4 text-[#EA580C]" />
                Privacy &amp; Biometric Protection
              </div>
              <p className="leading-relaxed">
                Facial embeddings are encrypted at rest and never transmitted to
                client browsers. Unrecognized students remain Unverified until
                faculty review.
              </p>
            </div>
          </CardContent>
        </Card>
      </motion.div>
    </div>
  )
}

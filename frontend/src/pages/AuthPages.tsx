import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { zodResolver } from '@hookform/resolvers/zod'
import { Play } from 'lucide-react'
import { api } from '../services/api'
import { useAuthStore } from '../store/authStore'

const loginSchema = z.object({
  email: z.string().email('Enter a valid email'),
  password: z.string().min(1, 'Password is required'),
})

const registerSchema = z.object({
  full_name: z.string().min(2, 'Name must be at least 2 characters'),
  email: z.string().email('Enter a valid email'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
})

type LoginForm = z.infer<typeof loginSchema>
type RegisterForm = z.infer<typeof registerSchema>

export function DemoAutoEntry() {
  const navigate = useNavigate()
  const setAuth = useAuthStore((s) => s.setAuth)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    api
      .post('/auth/demo')
      .then((res) => {
        if (!active) return
        setAuth(res.data.access_token, res.data.refresh_token, res.data.user, true)
        navigate('/app/dashboard', { replace: true })
      })
      .catch(() => {
        if (active) setError('Backend server is unreachable on port 8000. Please start the FastAPI server.')
      })
    return () => {
      active = false
    }
  }, [navigate, setAuth])

  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--bg-canvas)] px-4">
      <div className="w-full max-w-sm rounded-2xl border border-zinc-200 bg-white p-7 text-center shadow-xs">
        <div className="mx-auto mb-3 flex h-9 w-9 items-center justify-center rounded-lg bg-[#111315] text-xs font-extrabold text-[var(--accent)]">
          NX
        </div>
        <h1 className="text-sm font-bold text-[#111315]">Launching Live Demo</h1>
        <p className="mt-1 text-xs text-zinc-500">
          {error ? error : 'Preparing Acme Engineering workspace — no sign-in required...'}
        </p>
        {error && (
          <Link to="/" className="mt-4 inline-block text-xs font-semibold text-[#111315] underline">
            Back to home
          </Link>
        )}
      </div>
    </div>
  )
}

export function LoginPage() {
  const navigate = useNavigate()
  const setAuth = useAuthStore((s) => s.setAuth)
  const [serverError, setServerError] = useState<string | null>(null)
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
  })

  const onSubmit = async (data: LoginForm) => {
    setServerError(null)
    try {
      const res = await api.post('/auth/login', data)
      setAuth(res.data.access_token, res.data.refresh_token, res.data.user, false)
      navigate('/app/dashboard')
    } catch (err: any) {
      setServerError(err.response?.data?.detail || 'Login failed')
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--bg-canvas)] px-4">
      <div className="w-full max-w-sm rounded-2xl border-2 border-[#111315] bg-white p-7 shadow-[4px_4px_0px_0px_#111315]">
        <Link to="/" className="mb-6 flex items-center gap-2 text-sm font-bold text-[#111315]">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#111315] text-[11px] font-extrabold text-[#9AF82A]">NX</span>
          NEXUS
        </Link>
        <h1 className="text-xl font-bold tracking-tight text-[#111315]">Sign in</h1>
        <p className="mt-1 text-xs text-zinc-500">Access your organization workspace</p>

        {serverError && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-5 space-y-3.5">
          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-700">Email</label>
            <input
              {...register('email')}
              type="email"
              placeholder="you@company.com"
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm text-[#111315] focus:border-[#111315] focus:outline-none"
            />
            {errors.email && <p className="mt-1 text-xs text-rose-600">{errors.email.message}</p>}
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-700">Password</label>
            <input
              {...register('password')}
              type="password"
              placeholder="••••••••"
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm text-[#111315] focus:border-[#111315] focus:outline-none"
            />
            {errors.password && <p className="mt-1 text-xs text-rose-600">{errors.password.message}</p>}
          </div>
          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-full bg-[#111315] py-2.5 text-xs font-semibold text-white hover:bg-zinc-800 disabled:opacity-50"
          >
            {isSubmitting ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        <div className="my-4 flex items-center gap-2 text-[11px] text-zinc-400">
          <div className="h-px flex-1 bg-zinc-200" />
          <span>OR</span>
          <div className="h-px flex-1 bg-zinc-200" />
        </div>

        <Link
          to="/demo"
          className="flex w-full items-center justify-center gap-2 rounded-full border-2 border-[#111315] bg-[var(--accent)]/30 py-2 text-xs font-bold text-[#111315] hover:bg-[var(--accent)]/50"
        >
          <Play className="h-3 w-3 fill-current" /> Run Live Demo (No Sign-in)
        </Link>

        <p className="mt-5 text-center text-xs text-zinc-500">
          Need an account?{' '}
          <Link to="/register" className="font-semibold text-[#111315] underline">Create one</Link>
        </p>
      </div>
    </div>
  )
}

export function RegisterPage() {
  const navigate = useNavigate()
  const setAuth = useAuthStore((s) => s.setAuth)
  const [serverError, setServerError] = useState<string | null>(null)
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
  })

  const onSubmit = async (data: RegisterForm) => {
    setServerError(null)
    try {
      const res = await api.post('/auth/register', data)
      setAuth(res.data.access_token, res.data.refresh_token, res.data.user, false)
      navigate('/app/dashboard')
    } catch (err: any) {
      setServerError(err.response?.data?.detail || 'Registration failed')
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--bg-canvas)] px-4">
      <div className="w-full max-w-sm rounded-2xl border-2 border-[#111315] bg-white p-7 shadow-[4px_4px_0px_0px_#111315]">
        <Link to="/" className="mb-6 flex items-center gap-2 text-sm font-bold text-[#111315]">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#111315] text-[11px] font-extrabold text-[#9AF82A]">NX</span>
          NEXUS
        </Link>
        <h1 className="text-xl font-bold tracking-tight text-[#111315]">Create account</h1>
        <p className="mt-1 text-xs text-zinc-500">Start your multi-tenant workspace</p>

        {serverError && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-5 space-y-3.5">
          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-700">Full Name</label>
            <input
              {...register('full_name')}
              placeholder="Alex Morgan"
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm text-[#111315] focus:border-[#111315] focus:outline-none"
            />
            {errors.full_name && <p className="mt-1 text-xs text-rose-600">{errors.full_name.message}</p>}
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-700">Email</label>
            <input
              {...register('email')}
              type="email"
              placeholder="alex@company.com"
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm text-[#111315] focus:border-[#111315] focus:outline-none"
            />
            {errors.email && <p className="mt-1 text-xs text-rose-600">{errors.email.message}</p>}
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-700">Password</label>
            <input
              {...register('password')}
              type="password"
              placeholder="At least 8 characters"
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm text-[#111315] focus:border-[#111315] focus:outline-none"
            />
            {errors.password && <p className="mt-1 text-xs text-rose-600">{errors.password.message}</p>}
          </div>
          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-full bg-[#111315] py-2.5 text-xs font-semibold text-white hover:bg-zinc-800 disabled:opacity-50"
          >
            {isSubmitting ? 'Creating account...' : 'Create Account'}
          </button>
        </form>

        <p className="mt-5 text-center text-xs text-zinc-500">
          Already have an account?{' '}
          <Link to="/login" className="font-semibold text-[#111315] underline">Sign in</Link>
        </p>
      </div>
    </div>
  )
}

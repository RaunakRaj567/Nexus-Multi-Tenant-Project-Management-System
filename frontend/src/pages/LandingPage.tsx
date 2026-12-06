import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, ArrowUpRight, Check, Layers, Lock, Play, ShieldCheck, Zap } from 'lucide-react'
import { PaletteSwitcher } from '../components/common/PaletteSwitcher'
import { api } from '../services/api'
import { useAuthStore } from '../store/authStore'

export function LandingPage() {
  const navigate = useNavigate()
  const setAuth = useAuthStore((s) => s.setAuth)
  const [launchingDemo, setLaunchingDemo] = useState(false)
  const [demoError, setDemoError] = useState<string | null>(null)

  const handleRunDemo = async () => {
    setLaunchingDemo(true)
    setDemoError(null)
    try {
      const res = await api.post('/auth/demo')
      setAuth(res.data.access_token, res.data.refresh_token, res.data.user, true)
      navigate('/app/dashboard')
    } catch {
      setDemoError('Could not reach backend API on port 8000. Start the backend server to run the live demo.')
    } finally {
      setLaunchingDemo(false)
    }
  }

  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[#111315]">
      {/* Navbar */}
      <header className="sticky top-0 z-30 border-b-2 border-[#111315] bg-[var(--bg-canvas)]/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#111315] text-xs font-extrabold text-[var(--accent)]">
              NX
            </div>
            <span className="text-sm font-bold tracking-tight text-[#111315]">NEXUS</span>
          </div>
          <nav className="hidden items-center gap-8 text-xs font-bold text-zinc-700 md:flex">
            <a href="#capabilities" className="hover:text-[#111315]">Capabilities</a>
            <a href="#preview" className="hover:text-[#111315]">Preview</a>
            <a href="#architecture" className="hover:text-[#111315]">Architecture</a>
            <Link to="/demo" className="hover:text-[#111315]">Live Demo</Link>
          </nav>
          <div className="flex items-center gap-2.5">
            <PaletteSwitcher />
            <Link
              to="/login"
              className="rounded-full px-3.5 py-1.5 text-xs font-bold text-zinc-800 hover:bg-white/60 hover:text-[#111315]"
            >
              Sign in
            </Link>
            <button
              onClick={handleRunDemo}
              disabled={launchingDemo}
              className="inline-flex items-center gap-2 rounded-full bg-[#111315] px-4 py-2 text-xs font-semibold text-white transition hover:bg-zinc-800 disabled:opacity-50"
            >
              <span>{launchingDemo ? 'Starting...' : 'Run Demo'}</span>
              <span className="flex h-4 w-4 items-center justify-center rounded-full bg-[var(--accent)] text-[#111315]">
                <ArrowRight className="h-2.5 w-2.5" />
              </span>
            </button>
          </div>
        </div>
      </header>

      {/* Hero with subtle aura */}
      <section className="relative overflow-hidden">
        <div
          className="pointer-events-none absolute -top-24 right-10 h-96 w-96 rounded-full opacity-65 blur-3xl"
          style={{ background: 'radial-gradient(circle, var(--accent) 0%, transparent 70%)' }}
        />
        <div className="mx-auto max-w-6xl px-6 pb-16 pt-16">
          <div className="flex items-center gap-2 text-[11px] font-bold uppercase tracking-widest text-zinc-600">
            <span className="h-2 w-2 rounded-full bg-[var(--accent-deep)]" />
            Multi-Tenant SaaS · RBAC · Real-Time Kanban · Audit Logs
          </div>

          <h1 className="mt-5 max-w-4xl text-4xl font-extrabold uppercase tracking-tight text-[#111315] sm:text-6xl sm:leading-[1.03]">
            BUILDING <span className="text-[var(--accent-deep)]">INTELLIGENT</span>
            <br />
            PROJECT EXECUTION.
          </h1>

          <p className="mt-5 max-w-xl text-sm font-medium leading-relaxed text-zinc-700 sm:text-base">
            Nexus isolates organization workspaces at the query layer, enforces 4-tier RBAC on every API and WebSocket,
            and lets teams collaborate in real time without compromising security.
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <button
              onClick={handleRunDemo}
              disabled={launchingDemo}
              className="inline-flex items-center gap-2.5 rounded-full bg-[#111315] px-6 py-3 text-xs font-bold text-white shadow-sm transition hover:bg-zinc-800 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5 fill-[var(--accent)] text-[var(--accent)]" />
              <span>{launchingDemo ? 'Provisioning Workspace...' : 'Run Live Demo (No Sign-in)'}</span>
            </button>
            <Link
              to="/register"
              className="inline-flex items-center gap-2 rounded-full border border-zinc-300 bg-white px-6 py-3 text-xs font-semibold text-[#111315] transition hover:bg-zinc-50"
            >
              Create Account <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {demoError && (
            <p className="mt-4 max-w-xl rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700">
              {demoError}
            </p>
          )}

          {/* Metric Strip */}
          <div className="mt-12 grid max-w-xl grid-cols-3 divide-x divide-zinc-200 border-t border-zinc-200 pt-6">
            <div className="pr-4">
              <p className="tabular-nums text-2xl font-extrabold text-[#111315]">4 Roles</p>
              <p className="mt-0.5 text-[11px] text-zinc-500">Owner · Admin · Manager · Member</p>
            </div>
            <div className="px-4">
              <p className="tabular-nums text-2xl font-extrabold text-[#111315]">19 Tables</p>
              <p className="mt-0.5 text-[11px] text-zinc-500">Tenant-scoped PostgreSQL</p>
            </div>
            <div className="pl-4">
              <p className="tabular-nums text-2xl font-extrabold text-[#111315]">Live WS</p>
              <p className="mt-0.5 text-[11px] text-zinc-500">Redis Pub/Sub & Kanban sync</p>
            </div>
          </div>
        </div>
      </section>

      {/* Interactive Preview Frame */}
      <section id="preview" className="mx-auto max-w-6xl px-6 pb-16">
        <div className="overflow-hidden rounded-2xl border-2 border-[#111315] bg-white shadow-[5px_5px_0px_0px_#111315]">
          <div className="flex items-center justify-between border-b-2 border-[#111315] bg-[#111315] px-5 py-3 text-xs text-zinc-300">
            <div className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-[var(--accent)]" />
              <span className="font-semibold text-white">Acme Engineering</span>
              <span className="text-zinc-500">/</span>
              <span>Platform v2.0 Migration</span>
            </div>
            <span className="rounded-full bg-[var(--accent)]/20 px-2.5 py-0.5 text-[10px] font-bold text-[var(--accent)]">
              LIVE KANBAN PREVIEW
            </span>
          </div>
          <div className="grid gap-4 p-5 sm:grid-cols-4">
            {[
              { col: 'To Do', dot: 'bg-zinc-400', title: 'Configure Alembic migration pipeline in CI', tag: 'LOW' },
              { col: 'In Progress', dot: 'bg-[#111315]', title: 'Optimize Kanban drag-and-drop rollback', tag: 'COLLAB' },
              { col: 'In Review', dot: 'bg-[var(--accent-deep)]', title: 'Add Redis Pub/Sub fan-out for WebSockets', tag: 'URGENT' },
              { col: 'Completed', dot: 'bg-emerald-600', title: 'Implement tenant-scoped repository guards', tag: 'DONE' },
            ].map((lane) => (
              <div key={lane.col} className="rounded-xl border-2 border-[#111315] bg-[var(--bg-canvas)] p-3">
                <div className="mb-2.5 flex items-center justify-between text-xs font-bold text-[#111315]">
                  <span className="flex items-center gap-1.5">
                    <span className={`h-2 w-2 rounded-full ${lane.dot}`} />
                    {lane.col}
                  </span>
                  <span className="tabular-nums text-zinc-600">1</span>
                </div>
                <div className="rounded-lg border-2 border-[#111315] bg-white p-3 shadow-[2px_2px_0px_0px_#111315]">
                  <span className="inline-block rounded bg-[var(--accent)]/30 px-1.5 py-0.5 text-[10px] font-bold text-[#111315]">
                    {lane.tag}
                  </span>
                  <p className="mt-2 text-xs font-bold leading-snug text-[#111315]">{lane.title}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Capabilities */}
      <section id="capabilities" className="border-t-2 border-[#111315] bg-[var(--bg-surface)] py-16">
        <div className="mx-auto max-w-6xl px-6">
          <div className="flex items-center gap-2 text-[11px] font-bold uppercase tracking-widest text-zinc-600">
            <span className="h-2 w-2 rounded-full bg-[var(--accent-deep)]" />
            WHAT NEXUS DELIVERS
          </div>
          <h2 className="mt-2 text-2xl font-extrabold uppercase tracking-tight text-[#111315] sm:text-3xl">
            ARCHITECTURE THAT <span className="text-[var(--accent-deep)]">SCALES.</span>
          </h2>

          <div className="mt-8 grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            {[
              { icon: Layers, title: 'Strict Multi-Tenancy', desc: 'Isolated workspaces with tenant-scoped SQLAlchemy queries and instant switching.' },
              { icon: ShieldCheck, title: '4-Tier RBAC Matrix', desc: 'Owner, Admin, Manager, and Member permissions enforced on every endpoint.' },
              { icon: Zap, title: 'Real-Time Kanban', desc: 'Drag-and-drop transitions, Collaboration mode, and Open-to-All tasks.' },
              { icon: Lock, title: 'Argon2id & JWT Rotation', desc: 'Rotating refresh tokens, reuse detection, magic-byte file checks, and audit logs.' },
            ].map((item) => (
              <div key={item.title} className="rounded-xl border-2 border-[#111315] bg-white p-5 shadow-[3px_3px_0px_0px_#111315] transition hover:-translate-y-0.5 hover:shadow-[4px_4px_0px_0px_var(--accent)]">
                <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-lg border-2 border-[#111315] bg-[var(--bg-surface)] text-[#111315]">
                  <item.icon className="h-4 w-4" />
                </div>
                <h3 className="text-sm font-extrabold text-[#111315]">{item.title}</h3>
                <p className="mt-1.5 text-xs font-medium leading-relaxed text-zinc-700">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Dark Feature Banner */}
      <section id="architecture" className="mx-auto max-w-6xl px-6 py-16">
        <div className="flex flex-col justify-between gap-8 rounded-2xl border-2 border-[#111315] bg-[#111315] p-8 text-white shadow-[5px_5px_0px_0px_var(--accent)] md:flex-row md:items-center md:p-10">
          <div className="max-w-xl">
            <div className="flex items-center gap-2 text-[11px] font-bold uppercase tracking-widest text-[var(--accent)]">
              <span className="h-2 w-2 rounded-full bg-[var(--accent)]" />
              INTERACTIVE DEMO MODE
            </div>
            <h2 className="mt-2 text-2xl font-extrabold uppercase tracking-tight sm:text-3xl">
              TEST EVERY ROLE WITH <span className="text-[var(--accent)]">ZERO SIGN-IN.</span>
            </h2>
            <p className="mt-2 text-xs leading-relaxed text-zinc-400">
              Switch between Owner, Admin, Manager, and Member in one click, create new workspaces, allocate tasks, and watch notifications update live.
            </p>
            <div className="mt-5 flex flex-wrap gap-4 text-xs text-zinc-300">
              <span className="flex items-center gap-1.5"><Check className="h-3.5 w-3.5 text-[var(--accent)]" /> FastAPI + PostgreSQL</span>
              <span className="flex items-center gap-1.5"><Check className="h-3.5 w-3.5 text-[var(--accent)]" /> Redis + Celery</span>
              <span className="flex items-center gap-1.5"><Check className="h-3.5 w-3.5 text-[var(--accent)]" /> React + TypeScript</span>
            </div>
          </div>
          <button
            onClick={handleRunDemo}
            disabled={launchingDemo}
            className="inline-flex shrink-0 items-center gap-2 rounded-full bg-[var(--accent)] px-6 py-3 text-xs font-extrabold text-[#111315] transition hover:opacity-90"
          >
            Launch Live Demo <ArrowUpRight className="h-4 w-4" />
          </button>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-zinc-200 bg-white py-6">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 text-xs text-zinc-500">
          <span>Nexus Multi-Tenant Project Management</span>
          <span>FastAPI · PostgreSQL · Redis · Celery · React</span>
        </div>
      </footer>
    </div>
  )
}

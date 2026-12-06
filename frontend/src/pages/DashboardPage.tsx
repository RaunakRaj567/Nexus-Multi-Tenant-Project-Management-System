import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Bar, BarChart, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../services/api'
import { useAuthStore } from '../store/authStore'
import { PALETTES, useThemeStore } from '../store/themeStore'
import type { AnalyticsOverview, Project } from '../types'

export function DashboardPage() {
  const { user, activeWorkspaceId } = useAuthStore()
  const palette = useThemeStore((s) => s.palette)
  const theme = PALETTES[palette]
  const statusColors: Record<string, string> = {
    TODO: '#a1a1aa',
    IN_PROGRESS: '#111315',
    IN_REVIEW: theme.accent,
    COMPLETED: theme.accentDeep,
  }

  const { data: overview, isLoading } = useQuery<AnalyticsOverview>({
    queryKey: ['analytics-overview', activeWorkspaceId],
    queryFn: async () => (await api.get(`/workspaces/${activeWorkspaceId}/analytics/overview`)).data,
    enabled: !!activeWorkspaceId,
  })

  const { data: taskStats } = useQuery<{ by_status: { status: string; count: number }[]; by_priority: { priority: string; count: number }[] }>({
    queryKey: ['analytics-tasks', activeWorkspaceId],
    queryFn: async () => (await api.get(`/workspaces/${activeWorkspaceId}/analytics/tasks`)).data,
    enabled: !!activeWorkspaceId,
  })

  const { data: projects = [] } = useQuery<Project[]>({
    queryKey: ['projects', activeWorkspaceId],
    queryFn: async () => (await api.get(`/workspaces/${activeWorkspaceId}/projects`)).data,
    enabled: !!activeWorkspaceId,
  })

  if (!activeWorkspaceId) {
    return (
      <div className="rounded-lg border border-zinc-200 bg-white p-8 text-center">
        <h2 className="text-base font-semibold text-zinc-950">Welcome, {user?.full_name}</h2>
        <p className="mt-1 text-xs text-zinc-500">Create a workspace from the sidebar to get started.</p>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2 text-[11px] font-bold uppercase tracking-widest text-zinc-600">
          <span className="h-2 w-2 rounded-full bg-[var(--accent-deep)]" />
          WORKSPACE OVERVIEW
        </div>
        <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-[#111315]">Dashboard</h1>
      </div>

      {/* KPI Strip */}
      {isLoading ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-22 animate-pulse rounded-xl border border-zinc-200 bg-white" />
          ))}
        </div>
      ) : (
        <div className="grid divide-y-2 divide-[#111315] overflow-hidden rounded-xl border-2 border-[#111315] bg-white shadow-[3px_3px_0px_0px_#111315] sm:grid-cols-2 sm:divide-x-2 sm:divide-y-0 lg:grid-cols-4">
          {[
            { label: 'Active Projects', value: overview?.active_projects ?? 0 },
            { label: 'Pending Tasks', value: overview?.pending_tasks ?? 0 },
            { label: 'Completed This Week', value: overview?.completed_this_week ?? 0 },
            { label: 'Overdue Tasks', value: overview?.overdue_tasks ?? 0 },
          ].map((kpi) => (
            <div key={kpi.label} className="p-4">
              <span className="text-[11px] font-bold uppercase tracking-wider text-zinc-600">{kpi.label}</span>
              <p className="tabular-nums mt-1.5 text-3xl font-extrabold tracking-tight text-[#111315]">{kpi.value}</p>
            </div>
          ))}
        </div>
      )}

      {/* Charts */}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-xl border-2 border-[#111315] bg-white p-4 shadow-[3px_3px_0px_0px_#111315]">
          <h2 className="mb-3 text-xs font-semibold text-zinc-900">Task Status Distribution</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={taskStats?.by_status ?? []}
                  dataKey="count"
                  nameKey="status"
                  cx="50%"
                  cy="50%"
                  innerRadius={45}
                  outerRadius={75}
                >
                  {(taskStats?.by_status ?? []).map((entry) => (
                    <Cell key={entry.status} fill={statusColors[entry.status] || '#111315'} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border-2 border-[#111315] bg-white p-4 shadow-[3px_3px_0px_0px_#111315]">
          <h2 className="mb-3 text-xs font-semibold text-zinc-900">Tasks by Priority</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={taskStats?.by_priority ?? []}>
                <XAxis dataKey="priority" stroke="#71717a" fontSize={11} />
                <YAxis stroke="#71717a" fontSize={11} allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" fill="#18181b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Projects Table */}
      <div className="overflow-hidden rounded-xl border-2 border-[#111315] bg-white shadow-[3px_3px_0px_0px_#111315]">
        <div className="flex items-center justify-between border-b border-zinc-200 px-4 py-3">
          <h2 className="text-xs font-semibold text-zinc-900">Active Projects</h2>
          <Link to="/app/projects" className="text-xs font-medium text-zinc-600 hover:text-zinc-950">
            View all →
          </Link>
        </div>
        {projects.length === 0 ? (
          <p className="py-8 text-center text-xs text-zinc-400">No projects yet. Create one in Projects.</p>
        ) : (
          <div className="divide-y divide-zinc-100">
            {projects.slice(0, 6).map((p) => (
              <Link
                key={p.id}
                to={`/app/projects/${p.id}`}
                className="flex items-center justify-between gap-4 px-4 py-3 transition hover:bg-zinc-50"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="truncate text-sm font-medium text-zinc-950">{p.name}</span>
                    <span className="rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 text-[10px] font-medium text-zinc-600">
                      {p.priority}
                    </span>
                  </div>
                  <p className="mt-0.5 truncate text-xs text-zinc-500">{p.description || 'No description'}</p>
                </div>
                <div className="w-36 shrink-0">
                  <div className="mb-1 flex justify-between text-[11px] text-zinc-500">
                    <span className="tabular-nums">{p.completed_task_count}/{p.task_count}</span>
                    <span className="tabular-nums">{p.progress_percent}%</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-zinc-100">
                    <div className="h-full bg-[var(--accent-deep)]" style={{ width: `${p.progress_percent}%` }} />
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

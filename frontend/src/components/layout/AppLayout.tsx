import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Bell,
  Building2,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Plus,
  Settings,
  Users,
} from 'lucide-react'
import { PaletteSwitcher } from '../common/PaletteSwitcher'
import { api } from '../../services/api'
import { useAuthStore } from '../../store/authStore'
import type { NotificationItem, Workspace, WorkspaceMember } from '../../types'

export function AppLayout() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { user, activeWorkspaceId, isDemo, setAuth, setActiveWorkspaceId, logout, refreshToken } = useAuthStore()
  const [showNotifs, setShowNotifs] = useState(false)
  const [showCreateWs, setShowCreateWs] = useState(false)
  const [wsName, setWsName] = useState('')

  const { data: workspaces = [] } = useQuery<Workspace[]>({
    queryKey: ['workspaces'],
    queryFn: async () => (await api.get('/workspaces')).data,
  })

  const { data: workspaceMembers = [] } = useQuery<WorkspaceMember[]>({
    queryKey: ['workspace-members', activeWorkspaceId],
    queryFn: async () => (await api.get(`/workspaces/${activeWorkspaceId}/members`)).data,
    enabled: !!activeWorkspaceId && isDemo,
  })

  const switchDemoUserMut = useMutation({
    mutationFn: async (userId: string) =>
      (await api.post('/auth/demo/switch-user', { user_id: userId, workspace_id: activeWorkspaceId })).data,
    onSuccess: (data) => {
      setAuth(data.access_token, data.refresh_token, data.user, true)
      queryClient.invalidateQueries()
    },
  })

  useEffect(() => {
    if (workspaces.length > 0 && (!activeWorkspaceId || !workspaces.some((w) => w.id === activeWorkspaceId))) {
      setActiveWorkspaceId(workspaces[0].id)
    }
  }, [workspaces, activeWorkspaceId, setActiveWorkspaceId])

  const { data: unreadData } = useQuery<{ unread_count: number }>({
    queryKey: ['notifications-unread'],
    queryFn: async () => (await api.get('/notifications/unread-count')).data,
    refetchInterval: 5000,
  })

  const { data: notifications = [] } = useQuery<NotificationItem[]>({
    queryKey: ['notifications'],
    queryFn: async () => (await api.get('/notifications')).data,
    enabled: showNotifs,
  })

  const createWorkspaceMut = useMutation({
    mutationFn: async (name: string) => (await api.post('/workspaces', { name })).data as Workspace,
    onSuccess: (ws) => {
      queryClient.invalidateQueries({ queryKey: ['workspaces'] })
      setActiveWorkspaceId(ws.id)
      setWsName('')
      setShowCreateWs(false)
    },
  })

  const markAllReadMut = useMutation({
    mutationFn: async () => api.post('/notifications/read-all'),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notifications'] })
      queryClient.invalidateQueries({ queryKey: ['notifications-unread'] })
    },
  })

  const handleLogout = async () => {
    try {
      if (refreshToken) {
        await api.post('/auth/logout', { refresh_token: refreshToken })
      }
    } finally {
      logout()
      navigate('/')
    }
  }

  const activeWorkspace = workspaces.find((w) => w.id === activeWorkspaceId)
  const canCreateWorkspace =
    workspaces.length === 0 || activeWorkspace?.role === 'ADMIN' || activeWorkspace?.role === 'OWNER'

  const navClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-bold transition ${
      isActive
        ? 'bg-[#111315] text-white'
        : 'text-zinc-700 hover:bg-[var(--bg-canvas)] hover:text-[#111315]'
    }`

  return (
    <div className="flex min-h-screen bg-[var(--bg-canvas)] text-[#111315]">
      {/* Sidebar */}
      <aside className="flex w-60 shrink-0 flex-col border-r-2 border-[#111315] bg-[var(--bg-surface)] p-3.5">
        <Link to="/app/dashboard" className="mb-5 flex items-center gap-2 px-1.5">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#111315] text-[11px] font-extrabold text-[var(--accent)]">
            NX
          </div>
          <span className="text-sm font-extrabold tracking-tight text-[#111315]">NEXUS</span>
          {isDemo && (
            <span className="ml-auto inline-flex items-center gap-1 rounded-full border border-[#111315] bg-[var(--accent)]/35 px-2 py-0.5 text-[10px] font-extrabold text-[#111315]">
              <span className="h-1.5 w-1.5 rounded-full bg-[#111315]" />
              DEMO
            </span>
          )}
        </Link>

        {/* Workspace Switcher */}
        <div className="mb-3 rounded-lg border border-zinc-200 bg-white p-2.5">
          <div className="mb-1.5 flex items-center justify-between text-[11px] font-medium text-zinc-500">
            <span className="flex items-center gap-1"><Building2 className="h-3 w-3" /> Workspace</span>
            {canCreateWorkspace && (
              <button
                onClick={() => setShowCreateWs(true)}
                className="inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[10px] font-medium text-zinc-700 hover:bg-zinc-100 hover:text-zinc-950"
                title="Create new workspace"
              >
                <Plus className="h-3 w-3" /> New
              </button>
            )}
          </div>
          {workspaces.length > 0 ? (
            <select
              value={activeWorkspaceId || ''}
              onChange={(e) => setActiveWorkspaceId(e.target.value)}
              className="w-full rounded border border-zinc-200 bg-zinc-50 px-2 py-1 text-xs font-medium text-zinc-900 focus:border-zinc-900 focus:outline-none"
            >
              {workspaces.map((ws) => (
                <option key={ws.id} value={ws.id}>
                  {ws.name} ({ws.role})
                </option>
              ))}
            </select>
          ) : (
            <button
              onClick={() => setShowCreateWs(true)}
              className="w-full rounded bg-zinc-950 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-zinc-800"
            >
              + Create Workspace
            </button>
          )}
        </div>

        {/* Demo Identity / Role Switcher */}
        {isDemo && workspaceMembers.length > 0 && (
          <div className="mb-5 rounded-lg border border-zinc-200 bg-white p-2.5">
            <div className="mb-1.5 flex items-center justify-between text-[11px] font-medium text-zinc-500">
              <span>Login As (Demo)</span>
              <span className="rounded bg-zinc-100 px-1.5 py-0.5 text-[10px] font-semibold text-zinc-700">
                {workspaceMembers.find((m) => m.user_id === user?.id)?.role || 'USER'}
              </span>
            </div>
            <select
              value={user?.id || ''}
              onChange={(e) => e.target.value && switchDemoUserMut.mutate(e.target.value)}
              disabled={switchDemoUserMut.isPending}
              className="w-full rounded border border-zinc-200 bg-zinc-50 px-2 py-1 text-xs font-medium text-zinc-900 focus:border-zinc-900 focus:outline-none"
            >
              {workspaceMembers.map((m) => (
                <option key={m.user_id} value={m.user_id}>
                  {m.full_name} ({m.role})
                </option>
              ))}
            </select>
          </div>
        )}

        <nav className="flex-1 space-y-0.5">
          <NavLink to="/app/dashboard" className={navClass}>
            <LayoutDashboard className="h-4 w-4" /> Dashboard
          </NavLink>
          <NavLink to="/app/projects" className={navClass}>
            <FolderKanban className="h-4 w-4" /> Projects
          </NavLink>
          <NavLink to="/app/members" className={navClass}>
            <Users className="h-4 w-4" /> Members & Invites
          </NavLink>
          <NavLink to="/app/settings" className={navClass}>
            <Settings className="h-4 w-4" /> Settings & Audit
          </NavLink>
        </nav>

        <div className="border-t border-zinc-200 pt-3">
          <div className="mb-2 flex items-center gap-2.5 px-1.5">
            <div className="flex h-7 w-7 items-center justify-center rounded-full border border-zinc-300 bg-white text-[11px] font-semibold text-zinc-700">
              {user?.full_name?.slice(0, 2).toUpperCase() || 'U'}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-medium text-zinc-900">{user?.full_name}</p>
              <p className="truncate text-[11px] text-zinc-500">{user?.email}</p>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-xs text-zinc-600 hover:bg-zinc-100 hover:text-zinc-950"
          >
            <LogOut className="h-3.5 w-3.5" /> {isDemo ? 'Exit Demo' : 'Sign out'}
          </button>
        </div>
      </aside>

      {/* Main content */}
      <div className="flex flex-1 flex-col">
        <header className="flex h-12 items-center justify-between border-b-2 border-[#111315] bg-[var(--bg-surface)]/95 px-6">
          <div className="flex items-center gap-2 text-xs text-zinc-600">
            <span className="font-bold text-[#111315]">
              {workspaces.find((w) => w.id === activeWorkspaceId)?.name || 'Workspace'}
            </span>
            {isDemo && (
              <span className="text-[11px] font-medium text-zinc-600">· Live Demo Session</span>
            )}
          </div>
          <div className="relative flex items-center gap-3">
            <PaletteSwitcher />
            <button
              onClick={() => setShowNotifs((v) => !v)}
              className="relative rounded-md p-1.5 text-zinc-600 hover:bg-zinc-100 hover:text-zinc-950"
              aria-label="Notifications"
            >
              <Bell className="h-4 w-4" />
              {(unreadData?.unread_count ?? 0) > 0 && (
                <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-zinc-950 px-1 text-[10px] font-semibold text-white">
                  {unreadData?.unread_count}
                </span>
              )}
            </button>
            {showNotifs && (
              <div className="absolute right-0 z-40 mt-2 w-80 rounded-lg border border-zinc-200 bg-white p-3 shadow-lg">
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-xs font-semibold text-zinc-950">Notifications</span>
                  <button
                    onClick={() => markAllReadMut.mutate()}
                    className="text-[11px] font-medium text-zinc-600 hover:text-zinc-950"
                  >
                    Mark all read
                  </button>
                </div>
                <div className="max-h-64 space-y-1.5 overflow-y-auto">
                  {notifications.length === 0 ? (
                    <p className="py-4 text-center text-xs text-zinc-400">No notifications yet</p>
                  ) : (
                    notifications.map((n) => (
                      <div
                        key={n.id}
                        className={`rounded-md border p-2.5 text-xs ${
                          n.is_read ? 'border-zinc-100 bg-zinc-50 text-zinc-500' : 'border-zinc-200 bg-white text-zinc-900'
                        }`}
                      >
                        <p className="font-medium">{n.title}</p>
                        <p className="mt-0.5 text-[11px] text-zinc-500">{n.message}</p>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 p-6">
          <Outlet />
        </main>
      </div>

      {/* Create Workspace Modal */}
      {showCreateWs && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/30 p-4 backdrop-blur-[1px]">
          <div className="w-full max-w-sm rounded-xl border border-zinc-200 bg-white p-5 shadow-xl">
            <h2 className="text-sm font-semibold text-zinc-950">Create Workspace</h2>
            <p className="mt-1 text-xs text-zinc-500">Isolated multi-tenant organization space.</p>
            <input
              value={wsName}
              onChange={(e) => setWsName(e.target.value)}
              placeholder="e.g. Acme Engineering"
              className="mt-3.5 w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-950 focus:border-zinc-950 focus:outline-none"
            />
            <div className="mt-4 flex justify-end gap-2">
              <button
                onClick={() => setShowCreateWs(false)}
                className="rounded-md px-3 py-1.5 text-xs font-medium text-zinc-600 hover:bg-zinc-100"
              >
                Cancel
              </button>
              <button
                onClick={() => wsName.trim() && createWorkspaceMut.mutate(wsName.trim())}
                disabled={createWorkspaceMut.isPending}
                className="rounded-md bg-zinc-950 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-zinc-800"
              >
                Create
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

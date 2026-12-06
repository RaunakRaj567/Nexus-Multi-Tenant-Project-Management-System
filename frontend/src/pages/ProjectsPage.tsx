import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Search } from 'lucide-react'
import { api } from '../services/api'
import { useAuthStore } from '../store/authStore'
import type { Priority, Project } from '../types'

export function ProjectsPage() {
  const activeWorkspaceId = useAuthStore((s) => s.activeWorkspaceId)
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [showCreate, setShowCreate] = useState(false)
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [priority, setPriority] = useState<Priority>('MEDIUM')

  const { data: projects = [], isLoading } = useQuery<Project[]>({
    queryKey: ['projects', activeWorkspaceId, search],
    queryFn: async () =>
      (await api.get(`/workspaces/${activeWorkspaceId}/projects`, { params: search ? { search } : {} })).data,
    enabled: !!activeWorkspaceId,
  })

  const createMut = useMutation({
    mutationFn: async () =>
      (await api.post(`/workspaces/${activeWorkspaceId}/projects`, { name, description, priority })).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects', activeWorkspaceId] })
      setName('')
      setDescription('')
      setShowCreate(false)
    },
  })

  if (!activeWorkspaceId) {
    return <p className="text-xs text-zinc-500">Select or create a workspace first.</p>
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-[#111315]">Projects</h1>
          <p className="text-xs font-semibold text-zinc-700">Workspace initiatives and Kanban boards</p>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-1.5 rounded-full bg-[#111315] px-4 py-2 text-xs font-bold text-white hover:bg-zinc-800"
        >
          <Plus className="h-3.5 w-3.5 text-[var(--accent)]" /> New Project
        </button>
      </div>

      <div className="relative max-w-xs">
        <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-zinc-400" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Filter projects..."
          className="w-full rounded-md border border-zinc-200 bg-white py-1.5 pl-8 pr-3 text-xs text-zinc-950 focus:border-zinc-900 focus:outline-none"
        />
      </div>

      {isLoading ? (
        <div className="grid gap-3 md:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-32 animate-pulse rounded-lg border border-zinc-200 bg-white" />
          ))}
        </div>
      ) : projects.length === 0 ? (
        <div className="rounded-lg border border-dashed border-zinc-300 bg-white p-10 text-center text-xs text-zinc-500">
          No projects found. Click "New Project" to create your first board.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {projects.map((p) => (
            <Link
              key={p.id}
              to={`/app/projects/${p.id}`}
              className="rounded-xl border-2 border-[#111315] bg-white p-4 shadow-[3px_3px_0px_0px_#111315] transition hover:-translate-y-0.5 hover:shadow-[4px_4px_0px_0px_var(--accent)]"
            >
              <div className="flex items-center justify-between gap-2">
                <h2 className="truncate text-sm font-semibold text-zinc-950">{p.name}</h2>
                <span className="rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 text-[10px] font-medium text-zinc-600">
                  {p.priority}
                </span>
              </div>
              <p className="mt-1.5 line-clamp-2 text-xs text-zinc-500">{p.description || 'No description provided'}</p>
              <div className="mt-4">
                <div className="mb-1 flex justify-between text-[11px] text-zinc-500">
                  <span className="tabular-nums">{p.completed_task_count}/{p.task_count} tasks</span>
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

      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/30 p-4 backdrop-blur-[1px]">
          <div className="w-full max-w-md rounded-xl border border-zinc-200 bg-white p-5 shadow-xl">
            <h2 className="text-sm font-semibold text-zinc-950">Create Project</h2>
            <div className="mt-3.5 space-y-3">
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Project name"
                className="w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-950 focus:border-zinc-950 focus:outline-none"
              />
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Description"
                rows={3}
                className="w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-950 focus:border-zinc-950 focus:outline-none"
              />
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value as Priority)}
                className="w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-950"
              >
                <option value="LOW">Low Priority</option>
                <option value="MEDIUM">Medium Priority</option>
                <option value="HIGH">High Priority</option>
                <option value="URGENT">Urgent Priority</option>
              </select>
            </div>
            <div className="mt-4 flex justify-end gap-2">
              <button onClick={() => setShowCreate(false)} className="rounded-md px-3 py-1.5 text-xs font-medium text-zinc-600 hover:bg-zinc-100">Cancel</button>
              <button
                onClick={() => name.trim() && createMut.mutate()}
                disabled={createMut.isPending}
                className="rounded-md bg-zinc-950 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-zinc-800"
              >
                Create Project
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

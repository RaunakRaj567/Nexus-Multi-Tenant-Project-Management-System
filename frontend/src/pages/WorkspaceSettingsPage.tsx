import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../services/api'
import { useAuthStore } from '../store/authStore'
import type { Workspace } from '../types'

export function WorkspaceSettingsPage() {
  const activeWorkspaceId = useAuthStore((s) => s.activeWorkspaceId)
  const queryClient = useQueryClient()
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [saved, setSaved] = useState(false)

  const { data: workspace } = useQuery<Workspace>({
    queryKey: ['workspace', activeWorkspaceId],
    queryFn: async () => {
      const ws = (await api.get(`/workspaces/${activeWorkspaceId}`)).data
      setName(ws.name)
      setDescription(ws.description || '')
      return ws
    },
    enabled: !!activeWorkspaceId,
  })

  const { data: auditData } = useQuery<{ items: any[] }>({
    queryKey: ['audit-logs', activeWorkspaceId],
    queryFn: async () => (await api.get(`/workspaces/${activeWorkspaceId}/audit-logs`)).data,
    enabled: !!activeWorkspaceId,
    retry: false,
  })

  const updateMut = useMutation({
    mutationFn: async () => api.patch(`/workspaces/${activeWorkspaceId}`, { name, description }),
    onSuccess: () => {
      setSaved(true)
      queryClient.invalidateQueries({ queryKey: ['workspaces'] })
      queryClient.invalidateQueries({ queryKey: ['workspace', activeWorkspaceId] })
    },
  })

  if (!activeWorkspaceId) return <p className="text-xs text-zinc-500">Select a workspace first.</p>

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-[#111315]">Settings & Audit Trail</h1>
        <p className="text-xs font-semibold text-zinc-700">Tenant metadata and immutable activity logs</p>
      </div>

      <div className="rounded-xl border-2 border-[#111315] bg-white p-5 shadow-[3px_3px_0px_0px_#111315]">
        <h2 className="mb-4 text-xs font-semibold text-zinc-900">General Settings ({workspace?.slug})</h2>
        <div className="max-w-lg space-y-3.5">
          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-600">Workspace Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-md border border-zinc-300 bg-white px-3 py-1.5 text-sm text-zinc-950 focus:border-zinc-950 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-600">Description</label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={3}
              className="w-full rounded-md border border-zinc-300 bg-white px-3 py-1.5 text-sm text-zinc-950 focus:border-zinc-950 focus:outline-none"
            />
          </div>
          <button
            onClick={() => updateMut.mutate()}
            className="rounded-md bg-zinc-950 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-zinc-800"
          >
            Save Changes
          </button>
          {saved && <span className="ml-3 text-xs font-medium text-emerald-700">Saved</span>}
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border-2 border-[#111315] bg-white shadow-[3px_3px_0px_0px_#111315]">
        <div className="border-b border-zinc-200 px-4 py-3">
          <h2 className="text-xs font-semibold text-zinc-900">Activity Audit Trail</h2>
        </div>
        <div className="divide-y divide-zinc-100 text-xs">
          {(auditData?.items ?? []).length === 0 ? (
            <p className="px-4 py-6 text-zinc-400">No audit entries available (requires Owner/Admin role).</p>
          ) : (
            auditData?.items.map((log) => (
              <div key={log.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
                <div>
                  <span className="font-medium text-zinc-900">{log.actor_name}</span>{' '}
                  <span className="text-zinc-500">performed</span>{' '}
                  <span className="rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 font-mono text-[11px] text-zinc-800">
                    {log.action}
                  </span>{' '}
                  <span className="text-zinc-500">on {log.entity_type}</span>
                </div>
                <span className="tabular-nums text-zinc-400">{new Date(log.created_at).toLocaleString()}</span>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}

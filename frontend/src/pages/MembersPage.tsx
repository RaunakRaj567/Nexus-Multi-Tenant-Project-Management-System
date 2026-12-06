import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LogIn, MailPlus, Trash2, UserPlus } from 'lucide-react'
import { api } from '../services/api'
import { useAuthStore } from '../store/authStore'
import type { WorkspaceMember, WorkspaceRole } from '../types'

export function MembersPage() {
  const { activeWorkspaceId, user, isDemo, setAuth } = useAuthStore()
  const queryClient = useQueryClient()
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRole, setInviteRole] = useState<'ADMIN' | 'MANAGER' | 'MEMBER'>('MEMBER')
  const [demoName, setDemoName] = useState('')
  const [demoEmail, setDemoEmail] = useState('')
  const [demoRole, setDemoRole] = useState<WorkspaceRole>('MANAGER')
  const [lastToken, setLastToken] = useState<string | null>(null)
  const [acceptToken, setAcceptToken] = useState('')
  const [feedback, setFeedback] = useState<string | null>(null)

  const { data: members = [] } = useQuery<WorkspaceMember[]>({
    queryKey: ['workspace-members', activeWorkspaceId],
    queryFn: async () => (await api.get(`/workspaces/${activeWorkspaceId}/members`)).data,
    enabled: !!activeWorkspaceId,
  })

  const myRole = members.find((m) => m.user_id === user?.id)?.role
  const canAddMembers = myRole === 'OWNER' || myRole === 'ADMIN' || myRole === 'MANAGER'
  const isManagerOnly = myRole === 'MANAGER'

  const { data: invitations = [] } = useQuery<any[]>({
    queryKey: ['workspace-invitations', activeWorkspaceId],
    queryFn: async () => (await api.get(`/workspaces/${activeWorkspaceId}/invitations`)).data,
    enabled: !!activeWorkspaceId,
    retry: false,
  })

  const quickAddMut = useMutation({
    mutationFn: async () =>
      (
        await api.post(`/workspaces/${activeWorkspaceId}/members/demo-add`, {
          full_name: demoName,
          email: demoEmail,
          role: isManagerOnly ? 'MEMBER' : demoRole,
        })
      ).data,
    onSuccess: (m: WorkspaceMember) => {
      queryClient.invalidateQueries({ queryKey: ['workspace-members', activeWorkspaceId] })
      setDemoName('')
      setDemoEmail('')
      setFeedback(`Added ${m.full_name} as ${m.role}. You can click "Login as" below to switch to them.`)
    },
    onError: (err: any) => setFeedback(err.response?.data?.detail || 'Failed to add member'),
  })

  const switchUserMut = useMutation({
    mutationFn: async (userId: string) =>
      (await api.post('/auth/demo/switch-user', { user_id: userId, workspace_id: activeWorkspaceId })).data,
    onSuccess: (data) => {
      setAuth(data.access_token, data.refresh_token, data.user, true)
      queryClient.invalidateQueries()
      setFeedback(`Now logged in as ${data.user.full_name}.`)
    },
    onError: (err: any) => setFeedback(err.response?.data?.detail || 'Failed to switch user'),
  })

  const inviteMut = useMutation({
    mutationFn: async () =>
      (
        await api.post(`/workspaces/${activeWorkspaceId}/invitations`, {
          email: inviteEmail,
          role: isManagerOnly ? 'MEMBER' : inviteRole,
        })
      ).data,
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['workspace-invitations', activeWorkspaceId] })
      setLastToken(data.raw_token || null)
      setInviteEmail('')
      setFeedback('Invitation created.')
    },
    onError: (err: any) => setFeedback(err.response?.data?.detail || 'Failed to invite'),
  })

  const roleMut = useMutation({
    mutationFn: async ({ userId, role }: { userId: string; role: WorkspaceRole }) =>
      api.patch(`/workspaces/${activeWorkspaceId}/members/${userId}`, { role }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['workspace-members', activeWorkspaceId] }),
  })

  const removeMut = useMutation({
    mutationFn: async (userId: string) => api.delete(`/workspaces/${activeWorkspaceId}/members/${userId}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['workspace-members', activeWorkspaceId] }),
  })

  const acceptMut = useMutation({
    mutationFn: async (token: string) => (await api.post(`/invitations/${token}/accept`)).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['workspaces'] })
      queryClient.invalidateQueries({ queryKey: ['workspace-members'] })
      setAcceptToken('')
      setFeedback('Invitation accepted. Switch workspaces in the sidebar.')
    },
    onError: (err: any) => setFeedback(err.response?.data?.detail || 'Failed to accept invitation'),
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-[#111315]">Members & Invitations</h1>
        <p className="text-xs font-semibold text-zinc-700">Add members, assign roles, or switch active demo identity</p>
      </div>

      {feedback && (
        <div className="rounded-lg border border-zinc-200 bg-white px-4 py-2.5 text-xs text-zinc-800">
          {feedback}
          {lastToken && <div className="mt-1 font-mono text-[11px] text-emerald-700">Invite Token: {lastToken}</div>}
        </div>
      )}

      {/* Quick Add Demo Member */}
      {isDemo && activeWorkspaceId && canAddMembers && (
        <div className="rounded-xl border-2 border-[#111315] bg-white p-4 shadow-[3px_3px_0px_0px_#111315]">
          <h2 className="mb-1 flex items-center gap-2 text-xs font-semibold text-zinc-900">
            <UserPlus className="h-3.5 w-3.5 text-zinc-600" /> Quick Add Member (Demo)
          </h2>
          <p className="mb-3 text-[11px] text-zinc-500">
            {isManagerOnly
              ? 'As a Manager, you can add Members to collaborate on projects and tasks.'
              : 'Instantly add a Member, Manager, Admin, or Owner to this workspace and log in as them.'}
          </p>
          <div className="flex flex-wrap gap-2">
            <input
              value={demoName}
              onChange={(e) => setDemoName(e.target.value)}
              placeholder="Full name (e.g. Sam Rivera)"
              className="min-w-44 flex-1 rounded-md border border-zinc-300 bg-white px-3 py-1.5 text-xs text-zinc-950 focus:border-zinc-950 focus:outline-none"
            />
            <input
              value={demoEmail}
              onChange={(e) => setDemoEmail(e.target.value)}
              placeholder="Email (e.g. sam@nexus.app)"
              className="min-w-48 flex-1 rounded-md border border-zinc-300 bg-white px-3 py-1.5 text-xs text-zinc-950 focus:border-zinc-950 focus:outline-none"
            />
            <select
              value={isManagerOnly ? 'MEMBER' : demoRole}
              onChange={(e) => setDemoRole(e.target.value as WorkspaceRole)}
              className="rounded-md border border-zinc-300 bg-white px-2.5 py-1.5 text-xs text-zinc-900"
            >
              <option value="MEMBER">Member</option>
              {!isManagerOnly && <option value="MANAGER">Manager</option>}
              {!isManagerOnly && <option value="ADMIN">Admin</option>}
              {!isManagerOnly && <option value="OWNER">Owner</option>}
            </select>
            <button
              onClick={() => {
                if (!demoName.trim() || !demoEmail.trim()) return
                if (isManagerOnly && demoRole !== 'MEMBER') setDemoRole('MEMBER')
                quickAddMut.mutate()
              }}
              disabled={quickAddMut.isPending}
              className="rounded-md bg-zinc-950 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-zinc-800 disabled:opacity-50"
            >
              Add Member
            </button>
          </div>
        </div>
      )}

      {/* Workspace Members Table */}
      <div className="overflow-hidden rounded-xl border-2 border-[#111315] bg-white shadow-[3px_3px_0px_0px_#111315]">
        <div className="border-b border-zinc-200 px-4 py-3">
          <h2 className="text-xs font-semibold text-zinc-900">Workspace Members ({members.length})</h2>
        </div>
        <div className="divide-y divide-zinc-100">
          {members.map((m) => {
            const isCurrent = m.user_id === user?.id
            return (
              <div key={m.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
                <div>
                  <div className="flex items-center gap-2">
                    <p className="text-xs font-medium text-zinc-950">{m.full_name}</p>
                    {isCurrent && (
                      <span className="rounded border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
                        Active
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-zinc-500">{m.email}</p>
                </div>
                <div className="flex items-center gap-2">
                  {isDemo && !isCurrent && (
                    <button
                      onClick={() => switchUserMut.mutate(m.user_id)}
                      disabled={switchUserMut.isPending}
                      className="inline-flex items-center gap-1 rounded border border-zinc-300 bg-zinc-50 px-2.5 py-1 text-[11px] font-medium text-zinc-800 hover:bg-zinc-100"
                    >
                      <LogIn className="h-3 w-3" /> Login as
                    </button>
                  )}
                  <select
                    value={m.role}
                    onChange={(e) => roleMut.mutate({ userId: m.user_id, role: e.target.value as WorkspaceRole })}
                    className="rounded border border-zinc-200 bg-zinc-50 px-2 py-1 text-[11px] font-medium text-zinc-800"
                  >
                    <option value="OWNER">OWNER</option>
                    <option value="ADMIN">ADMIN</option>
                    <option value="MANAGER">MANAGER</option>
                    <option value="MEMBER">MEMBER</option>
                  </select>
                  {m.role !== 'OWNER' && (
                    <button
                      onClick={() => removeMut.mutate(m.user_id)}
                      className="rounded p-1 text-zinc-400 hover:bg-zinc-100 hover:text-rose-600"
                      title="Remove member"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {/* Standard Invitation Flow */}
      {activeWorkspaceId && canAddMembers && (
        <div className="rounded-xl border-2 border-[#111315] bg-white p-4 shadow-[3px_3px_0px_0px_#111315]">
          <h2 className="mb-3 flex items-center gap-2 text-xs font-semibold text-zinc-900">
            <MailPlus className="h-3.5 w-3.5 text-zinc-600" /> Invite via Email Token
          </h2>
          <div className="flex flex-wrap gap-2">
            <input
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              placeholder="colleague@company.com"
              className="min-w-64 flex-1 rounded-md border border-zinc-300 bg-white px-3 py-1.5 text-xs text-zinc-950 focus:border-zinc-950 focus:outline-none"
            />
            <select
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value as any)}
              className="rounded-md border border-zinc-300 bg-white px-2.5 py-1.5 text-xs text-zinc-900"
            >
              <option value="ADMIN">Admin</option>
              <option value="MANAGER">Manager</option>
              <option value="MEMBER">Member</option>
            </select>
            <button
              onClick={() => inviteEmail.trim() && inviteMut.mutate()}
              className="rounded-md border border-zinc-300 bg-zinc-50 px-3.5 py-1.5 text-xs font-medium text-zinc-800 hover:bg-zinc-100"
            >
              Send Invite
            </button>
          </div>
        </div>
      )}

      <div className="rounded-lg border border-zinc-200 bg-white p-4">
        <h2 className="mb-2.5 text-xs font-semibold text-zinc-900">Accept an Invitation Token</h2>
        <div className="flex gap-2">
          <input
            value={acceptToken}
            onChange={(e) => setAcceptToken(e.target.value)}
            placeholder="Paste invitation token..."
            className="flex-1 rounded-md border border-zinc-300 bg-white px-3 py-1.5 text-xs text-zinc-950 focus:border-zinc-950 focus:outline-none"
          />
          <button
            onClick={() => acceptToken.trim() && acceptMut.mutate(acceptToken.trim())}
            className="rounded-md border border-zinc-300 bg-zinc-50 px-3.5 py-1.5 text-xs font-medium text-zinc-800 hover:bg-zinc-100"
          >
            Accept
          </button>
        </div>
      </div>

      {invitations.length > 0 && (
        <div className="overflow-hidden rounded-lg border border-zinc-200 bg-white">
          <div className="border-b border-zinc-200 px-4 py-3">
            <h2 className="text-xs font-semibold text-zinc-900">Recent Invitations</h2>
          </div>
          <div className="divide-y divide-zinc-100 text-xs">
            {invitations.map((inv) => (
              <div key={inv.id} className="flex items-center justify-between px-4 py-2.5">
                <span className="text-zinc-800">{inv.email} ({inv.role})</span>
                <span className="rounded border border-zinc-200 bg-zinc-50 px-2 py-0.5 text-[11px] text-zinc-600">
                  {inv.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

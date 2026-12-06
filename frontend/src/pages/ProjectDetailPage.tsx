import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { DndContext, PointerSensor, useDraggable, useDroppable, useSensor, useSensors, type DragEndEvent } from '@dnd-kit/core'
import { MessageSquare, Paperclip, Plus, Trash2, UserCheck, X } from 'lucide-react'
import { api } from '../services/api'
import { useProjectSocket } from '../hooks/useProjectSocket'
import { useAuthStore } from '../store/authStore'
import type { AssignmentMode, AttachmentItem, CommentItem, Priority, Project, Task, TaskStatus, WorkspaceMember } from '../types'

const COLUMNS: { id: TaskStatus; title: string; dot: string }[] = [
  { id: 'TODO', title: 'To Do', dot: 'bg-zinc-400' },
  { id: 'IN_PROGRESS', title: 'In Progress', dot: 'bg-[#111315]' },
  { id: 'IN_REVIEW', title: 'In Review', dot: 'bg-[var(--accent-deep)]' },
  { id: 'COMPLETED', title: 'Completed', dot: 'bg-emerald-600' },
]

const PRIORITY_STYLE: Record<Priority, string> = {
  LOW: 'border-zinc-200 bg-zinc-50 text-zinc-600',
  MEDIUM: 'border-blue-200 bg-blue-50 text-blue-700',
  HIGH: 'border-amber-200 bg-amber-50 text-amber-700',
  URGENT: 'border-rose-200 bg-rose-50 text-rose-700',
}

function DraggableTaskCard({ task, onClick }: { task: Task; onClick: () => void }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({ id: task.id })
  const style = transform ? { transform: `translate3d(${transform.x}px, ${transform.y}px, 0)` } : undefined

  return (
    <div
      ref={setNodeRef}
      style={style}
      {...listeners}
      {...attributes}
      onClick={onClick}
      className={`cursor-pointer rounded-xl border-2 border-[#111315] bg-white p-3 transition ${
        isDragging
          ? 'opacity-80 shadow-[4px_4px_0px_0px_var(--accent)]'
          : 'shadow-[2px_2px_0px_0px_#111315] hover:-translate-y-0.5 hover:shadow-[3px_3px_0px_0px_var(--accent)]'
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className={`rounded border px-1.5 py-0.5 text-[10px] font-medium ${PRIORITY_STYLE[task.priority]}`}>
          {task.priority}
        </span>
        {task.assignment_mode === 'OPEN_TO_ALL' && (
          <span className="rounded border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
            Open to all
          </span>
        )}
        {task.assignment_mode === 'COLLABORATION' && (
          <span className="rounded border border-blue-200 bg-blue-50 px-1.5 py-0.5 text-[10px] font-medium text-blue-700">
            Collab
          </span>
        )}
      </div>
      <h4 className="mt-2 text-[13px] font-bold leading-snug text-[#111315]">{task.title}</h4>
      <div className="mt-3 flex items-center justify-between text-[11px] text-zinc-500">
        <div className="flex items-center gap-2.5">
          <span className="flex items-center gap-1"><MessageSquare className="h-3 w-3" /> {task.comment_count}</span>
          <span className="flex items-center gap-1"><Paperclip className="h-3 w-3" /> {task.attachment_count}</span>
        </div>
        {task.assignment_mode === 'OPEN_TO_ALL' ? (
          <span className="text-[11px] font-medium text-emerald-700">Anyone</span>
        ) : (
          task.assignees.length > 0 && (
            <span className="max-w-28 truncate text-[11px] font-medium text-zinc-600">
              {task.assignees.map((a) => a.full_name.split(' ')[0]).join(', ')}
            </span>
          )
        )}
      </div>
    </div>
  )
}

function KanbanColumn({
  col,
  tasks,
  onSelectTask,
}: {
  col: { id: TaskStatus; title: string; dot: string }
  tasks: Task[]
  onSelectTask: (t: Task) => void
}) {
  const { setNodeRef, isOver } = useDroppable({ id: col.id })
  return (
    <div
      ref={setNodeRef}
      className={`flex min-h-96 flex-col rounded-xl border-2 p-2.5 transition ${
        isOver
          ? 'border-[#111315] bg-[var(--accent)]/30 shadow-[3px_3px_0px_0px_#111315]'
          : 'border-[#111315] bg-[var(--bg-lane)] shadow-[2px_2px_0px_0px_#111315]'
      }`}
    >
      <div className="mb-2.5 flex items-center justify-between px-1">
        <span className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wide text-[#111315]">
          <span className={`h-2.5 w-2.5 rounded-full ${col.dot}`} />
          {col.title}
        </span>
        <span className="tabular-nums text-xs font-bold text-[#111315]">{tasks.length}</span>
      </div>
      <div className="flex-1 space-y-2">
        {tasks.map((t) => (
          <DraggableTaskCard key={t.id} task={t} onClick={() => onSelectTask(t)} />
        ))}
      </div>
    </div>
  )
}

export function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>()
  const { user, activeWorkspaceId } = useAuthStore()
  const queryClient = useQueryClient()
  useProjectSocket(projectId)

  const [newTitle, setNewTitle] = useState('')
  const [newPriority, setNewPriority] = useState<Priority>('MEDIUM')
  const [newAssignmentMode, setNewAssignmentMode] = useState<AssignmentMode>('ASSIGNED')
  const [newAssigneeId, setNewAssigneeId] = useState<string>('')
  const [selectedTask, setSelectedTask] = useState<Task | null>(null)
  const [commentText, setCommentText] = useState('')
  const [filterPriority, setFilterPriority] = useState<string>('')

  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }))

  const { data: project } = useQuery<Project>({
    queryKey: ['project', projectId],
    queryFn: async () => (await api.get(`/projects/${projectId}`)).data,
    enabled: !!projectId,
  })

  const wsId = project?.workspace_id || activeWorkspaceId
  const { data: members = [] } = useQuery<WorkspaceMember[]>({
    queryKey: ['workspace-members', wsId],
    queryFn: async () => (await api.get(`/workspaces/${wsId}/members`)).data,
    enabled: !!wsId,
    refetchOnMount: 'always',
  })

  const myRole = members.find((m) => m.user_id === user?.id)?.role
  const canAssign = myRole === 'OWNER' || myRole === 'ADMIN' || myRole === 'MANAGER'
  const assignableMembers = members.filter((m) => m.role === 'MEMBER')

  const { data: tasksData } = useQuery<{ items: Task[]; total: number }>({
    queryKey: ['tasks', projectId, filterPriority],
    queryFn: async () =>
      (await api.get(`/projects/${projectId}/tasks`, { params: filterPriority ? { priority: filterPriority } : {} })).data,
    enabled: !!projectId,
  })

  const { data: comments = [] } = useQuery<CommentItem[]>({
    queryKey: ['comments', selectedTask?.id],
    queryFn: async () => (await api.get(`/tasks/${selectedTask!.id}/comments`)).data,
    enabled: !!selectedTask,
  })

  const { data: attachments = [] } = useQuery<AttachmentItem[]>({
    queryKey: ['attachments', selectedTask?.id],
    queryFn: async () => (await api.get(`/tasks/${selectedTask!.id}/attachments`)).data,
    enabled: !!selectedTask,
  })

  const createTaskMut = useMutation({
    mutationFn: async () =>
      (
        await api.post(`/projects/${projectId}/tasks`, {
          title: newTitle,
          priority: newPriority,
          assignment_mode: newAssignmentMode,
          assignee_ids: newAssignmentMode !== 'OPEN_TO_ALL' && newAssigneeId ? [newAssigneeId] : [],
        })
      ).data,
    onSuccess: () => {
      setNewTitle('')
      setNewAssigneeId('')
      setNewAssignmentMode('ASSIGNED')
      queryClient.invalidateQueries({ queryKey: ['tasks', projectId] })
      queryClient.invalidateQueries({ queryKey: ['project', projectId] })
      queryClient.invalidateQueries({ queryKey: ['notifications-unread'] })
      queryClient.invalidateQueries({ queryKey: ['notifications'] })
    },
  })

  const assignTaskMut = useMutation({
    mutationFn: async ({
      taskId,
      userIds,
      assignmentMode,
    }: {
      taskId: string
      userIds: string[]
      assignmentMode: AssignmentMode
    }) =>
      (
        await api.post(`/tasks/${taskId}/assign`, {
          user_ids: userIds,
          assignment_mode: assignmentMode,
        })
      ).data as Task,
    onSuccess: (updatedTask) => {
      setSelectedTask(updatedTask)
      queryClient.invalidateQueries({ queryKey: ['tasks', projectId] })
      queryClient.invalidateQueries({ queryKey: ['notifications-unread'] })
      queryClient.invalidateQueries({ queryKey: ['notifications'] })
    },
  })

  const moveTaskMut = useMutation({
    mutationFn: async ({ taskId, status }: { taskId: string; status: TaskStatus }) =>
      (await api.patch(`/tasks/${taskId}/status`, { status })).data,
    onMutate: async ({ taskId, status }) => {
      await queryClient.cancelQueries({ queryKey: ['tasks', projectId] })
      const prev = queryClient.getQueryData<{ items: Task[]; total: number }>(['tasks', projectId, filterPriority])
      if (prev) {
        queryClient.setQueryData(['tasks', projectId, filterPriority], {
          ...prev,
          items: prev.items.map((t) => (t.id === taskId ? { ...t, status } : t)),
        })
      }
      return { prev }
    },
    onError: (_err, _vars, ctx) => {
      if (ctx?.prev) {
        queryClient.setQueryData(['tasks', projectId, filterPriority], ctx.prev)
      }
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ['tasks', projectId] })
      queryClient.invalidateQueries({ queryKey: ['project', projectId] })
    },
  })

  const addCommentMut = useMutation({
    mutationFn: async () =>
      (await api.post(`/tasks/${selectedTask!.id}/comments`, { content: commentText })).data,
    onSuccess: () => {
      setCommentText('')
      queryClient.invalidateQueries({ queryKey: ['comments', selectedTask?.id] })
      queryClient.invalidateQueries({ queryKey: ['tasks', projectId] })
    },
  })

  const deleteTaskMut = useMutation({
    mutationFn: async (taskId: string) => api.delete(`/tasks/${taskId}`),
    onSuccess: () => {
      setSelectedTask(null)
      queryClient.invalidateQueries({ queryKey: ['tasks', projectId] })
      queryClient.invalidateQueries({ queryKey: ['project', projectId] })
    },
  })

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event
    if (!over) return
    const taskId = String(active.id)
    const targetStatus = String(over.id) as TaskStatus
    const task = tasksData?.items.find((t) => t.id === taskId)
    if (task && task.status !== targetStatus) {
      moveTaskMut.mutate({ taskId, status: targetStatus })
    }
  }

  const handleFileUpload = async (file: File) => {
    if (!selectedTask) return
    const formData = new FormData()
    formData.append('file', file)
    await api.post(`/tasks/${selectedTask.id}/attachments`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    queryClient.invalidateQueries({ queryKey: ['attachments', selectedTask.id] })
    queryClient.invalidateQueries({ queryKey: ['tasks', projectId] })
  }

  const tasks = tasksData?.items ?? []

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-zinc-950">{project?.name || 'Project Board'}</h1>
          <p className="text-xs text-zinc-500">
            {project?.description || 'Interactive Kanban board'} ·{' '}
            <span className="tabular-nums font-medium text-emerald-700">{project?.progress_percent ?? 0}% complete</span>
          </p>
        </div>
        <select
          value={filterPriority}
          onChange={(e) => setFilterPriority(e.target.value)}
          className="rounded-md border border-zinc-200 bg-white px-2.5 py-1.5 text-xs text-zinc-800"
        >
          <option value="">All Priorities</option>
          <option value="URGENT">Urgent</option>
          <option value="HIGH">High</option>
          <option value="MEDIUM">Medium</option>
          <option value="LOW">Low</option>
        </select>
      </div>

      {/* Quick Add Task */}
      <div className="flex flex-wrap gap-2 rounded-xl border-2 border-[#111315] bg-white p-2.5 shadow-[2px_2px_0px_0px_#111315]">
        <input
          value={newTitle}
          onChange={(e) => setNewTitle(e.target.value)}
          placeholder="Add a new task..."
          className="min-w-60 flex-1 rounded-md border border-zinc-200 bg-zinc-50 px-3 py-1.5 text-xs text-zinc-950 focus:border-zinc-900 focus:bg-white focus:outline-none"
        />
        <select
          value={newPriority}
          onChange={(e) => setNewPriority(e.target.value as Priority)}
          className="rounded-md border border-zinc-200 bg-white px-2.5 py-1.5 text-xs text-zinc-800"
        >
          <option value="LOW">Low</option>
          <option value="MEDIUM">Medium</option>
          <option value="HIGH">High</option>
          <option value="URGENT">Urgent</option>
        </select>
        {canAssign && (
          <>
            <select
              value={newAssignmentMode}
              onChange={(e) => setNewAssignmentMode(e.target.value as AssignmentMode)}
              className="rounded-md border border-zinc-200 bg-white px-2.5 py-1.5 text-xs text-zinc-800"
            >
              <option value="ASSIGNED">Assign Member</option>
              <option value="COLLABORATION">Collaborate</option>
              <option value="OPEN_TO_ALL">Open to All</option>
            </select>
            {newAssignmentMode !== 'OPEN_TO_ALL' && (
              <select
                value={newAssigneeId}
                onChange={(e) => setNewAssigneeId(e.target.value)}
                className="rounded-md border border-zinc-200 bg-white px-2.5 py-1.5 text-xs text-zinc-800"
              >
                <option value="">Unassigned</option>
                {assignableMembers.map((m) => (
                  <option key={m.user_id} value={m.user_id}>
                    {m.full_name}
                  </option>
                ))}
              </select>
            )}
          </>
        )}
        <button
          onClick={() => newTitle.trim() && createTaskMut.mutate()}
          disabled={createTaskMut.isPending}
          className="inline-flex items-center gap-1.5 rounded-full bg-[#111315] px-4 py-1.5 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-50"
        >
          <Plus className="h-3.5 w-3.5 text-[var(--accent)]" /> Add Task
        </button>
      </div>
      {createTaskMut.isError && (
        <p className="rounded-md border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs text-rose-700">
          {(createTaskMut.error as any)?.response?.data?.detail || 'Failed to add task'}
        </p>
      )}

      {/* Kanban Columns */}
      <DndContext sensors={sensors} onDragEnd={handleDragEnd}>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {COLUMNS.map((col) => (
            <KanbanColumn
              key={col.id}
              col={col}
              tasks={tasks.filter((t) => t.status === col.id)}
              onSelectTask={setSelectedTask}
            />
          ))}
        </div>
      </DndContext>

      {/* Task Detail Modal */}
      {selectedTask && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/30 p-4 backdrop-blur-[1px]">
          <div className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-xl border border-zinc-200 bg-white p-6 shadow-2xl">
            <div className="flex items-start justify-between gap-4">
              <div>
                <span className={`rounded border px-1.5 py-0.5 text-[10px] font-medium ${PRIORITY_STYLE[selectedTask.priority]}`}>
                  {selectedTask.priority}
                </span>
                <h2 className="mt-2 text-lg font-semibold text-zinc-950">{selectedTask.title}</h2>
              </div>
              <div className="flex items-center gap-1">
                <button
                  onClick={() => deleteTaskMut.mutate(selectedTask.id)}
                  className="rounded-md p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-rose-600"
                  title="Delete task"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
                <button
                  onClick={() => setSelectedTask(null)}
                  className="rounded-md p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-950"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap gap-1.5">
              {COLUMNS.map((c) => (
                <button
                  key={c.id}
                  onClick={() => {
                    moveTaskMut.mutate({ taskId: selectedTask.id, status: c.id })
                    setSelectedTask({ ...selectedTask, status: c.id })
                  }}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                    selectedTask.status === c.id
                      ? 'bg-zinc-950 text-white'
                      : 'border border-zinc-200 bg-zinc-50 text-zinc-700 hover:bg-zinc-100'
                  }`}
                >
                  {c.title}
                </button>
              ))}
            </div>

            {/* Task Allocation & Collaboration Mode */}
            <div className="mt-5 border-t border-zinc-200 pt-4">
              <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                <h3 className="flex items-center gap-1.5 text-xs font-semibold text-zinc-900">
                  <UserCheck className="h-3.5 w-3.5 text-zinc-600" /> Allocation & Collaboration
                </h3>
                {canAssign ? (
                  <div className="flex gap-1">
                    {(
                      [
                        { id: 'ASSIGNED', label: 'Assigned' },
                        { id: 'COLLABORATION', label: 'Collaborate' },
                        { id: 'OPEN_TO_ALL', label: 'Open to All' },
                      ] as const
                    ).map((mode) => (
                      <button
                        key={mode.id}
                        disabled={assignTaskMut.isPending}
                        onClick={() =>
                          assignTaskMut.mutate({
                            taskId: selectedTask.id,
                            userIds:
                              mode.id === 'OPEN_TO_ALL'
                                ? []
                                : selectedTask.assignees.map((a) => a.user_id),
                            assignmentMode: mode.id,
                          })
                        }
                        className={`rounded px-2 py-0.5 text-[11px] font-medium ${
                          selectedTask.assignment_mode === mode.id
                            ? 'bg-zinc-950 text-white'
                            : 'border border-zinc-200 bg-zinc-50 text-zinc-600 hover:bg-zinc-100'
                        }`}
                      >
                        {mode.label}
                      </button>
                    ))}
                  </div>
                ) : (
                  <span className="text-[11px] text-zinc-400">
                    Mode: {selectedTask.assignment_mode.replace(/_/g, ' ')}
                  </span>
                )}
              </div>

              {selectedTask.assignment_mode === 'OPEN_TO_ALL' ? (
                <p className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
                  Open to all — no specific member is assigned; any workspace member can work on and complete this task.
                </p>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {assignableMembers.length === 0 ? (
                    <p className="text-xs text-zinc-400">
                      No users with the MEMBER role in this workspace yet. Add one in Members & Invites.
                    </p>
                  ) : (
                    assignableMembers.map((m) => {
                      const isAssigned = selectedTask.assignees.some((a) => a.user_id === m.user_id)
                      return (
                        <button
                          key={m.user_id}
                          disabled={!canAssign || assignTaskMut.isPending}
                          onClick={() => {
                            const currentIds = selectedTask.assignees.map((a) => a.user_id)
                            const nextIds = isAssigned
                              ? currentIds.filter((id) => id !== m.user_id)
                              : [...currentIds, m.user_id]
                            assignTaskMut.mutate({
                              taskId: selectedTask.id,
                              userIds: nextIds,
                              assignmentMode: nextIds.length > 1 ? 'COLLABORATION' : selectedTask.assignment_mode,
                            })
                          }}
                          className={`rounded-md border px-2.5 py-1 text-xs font-medium transition disabled:cursor-default ${
                            isAssigned
                              ? 'border-zinc-900 bg-zinc-950 text-white'
                              : 'border-zinc-200 bg-zinc-50 text-zinc-700 hover:bg-zinc-100'
                          }`}
                        >
                          {m.full_name}
                        </button>
                      )
                    })
                  )}
                </div>
              )}
            </div>

            {/* Attachments */}
            <div className="mt-5 border-t border-zinc-200 pt-4">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-semibold text-zinc-900">Attachments ({attachments.length})</h3>
                <label className="cursor-pointer rounded-md border border-zinc-200 bg-zinc-50 px-2.5 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-100">
                  Upload File
                  <input
                    type="file"
                    className="hidden"
                    onChange={(e) => e.target.files?.[0] && handleFileUpload(e.target.files[0])}
                  />
                </label>
              </div>
              <div className="space-y-1.5">
                {attachments.map((a) => (
                  <div key={a.id} className="flex items-center justify-between rounded-md border border-zinc-200 bg-zinc-50 px-3 py-1.5 text-xs">
                    <span className="text-zinc-800">{a.filename}</span>
                    <span className="tabular-nums text-zinc-500">{Math.ceil(a.size_bytes / 1024)} KB</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Comments */}
            <div className="mt-5 border-t border-zinc-200 pt-4">
              <h3 className="mb-2.5 text-xs font-semibold text-zinc-900">Discussion ({comments.length})</h3>
              <div className="space-y-2">
                {comments.map((c) => (
                  <div key={c.id} className="rounded-md border border-zinc-200 bg-zinc-50 p-3 text-xs">
                    <div className="flex justify-between text-zinc-500">
                      <span className="font-semibold text-zinc-900">{c.author_name}</span>
                      <span>{new Date(c.created_at).toLocaleString()}</span>
                    </div>
                    <p className="mt-1 text-zinc-700">{c.content}</p>
                  </div>
                ))}
              </div>
              <div className="mt-3 flex gap-2">
                <input
                  value={commentText}
                  onChange={(e) => setCommentText(e.target.value)}
                  placeholder="Write a comment... (@email to mention)"
                  className="flex-1 rounded-md border border-zinc-300 bg-white px-3 py-1.5 text-xs text-zinc-950 focus:border-zinc-950 focus:outline-none"
                />
                <button
                  onClick={() => commentText.trim() && addCommentMut.mutate()}
                  className="rounded-md bg-zinc-950 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-zinc-800"
                >
                  Post
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

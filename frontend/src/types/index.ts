export type WorkspaceRole = 'OWNER' | 'ADMIN' | 'MANAGER' | 'MEMBER'
export type TaskStatus = 'TODO' | 'IN_PROGRESS' | 'IN_REVIEW' | 'COMPLETED'
export type Priority = 'LOW' | 'MEDIUM' | 'HIGH' | 'URGENT'
export type AssignmentMode = 'ASSIGNED' | 'COLLABORATION' | 'OPEN_TO_ALL'

export interface User {
  id: string
  email: string
  full_name: string
  avatar_url?: string | null
  is_active: boolean
  is_verified: boolean
  created_at: string
}

export interface Workspace {
  id: string
  name: string
  slug: string
  description?: string | null
  logo_url?: string | null
  owner_id: string
  is_archived: boolean
  role?: WorkspaceRole
  created_at: string
}

export interface WorkspaceMember {
  id: string
  user_id: string
  email: string
  full_name: string
  role: WorkspaceRole
  created_at: string
}

export interface Project {
  id: string
  workspace_id: string
  name: string
  description?: string | null
  status: 'ACTIVE' | 'COMPLETED' | 'ARCHIVED'
  priority: Priority
  deadline?: string | null
  manager_id?: string | null
  created_by_id: string
  is_archived: boolean
  task_count: number
  completed_task_count: number
  progress_percent: number
  created_at: string
}

export interface TaskAssignee {
  user_id: string
  full_name: string
  email: string
}

export interface Label {
  id: string
  name: string
  color: string
}

export interface Task {
  id: string
  workspace_id: string
  project_id: string
  parent_task_id?: string | null
  title: string
  description?: string | null
  status: TaskStatus
  priority: Priority
  assignment_mode: AssignmentMode
  position: number
  deadline?: string | null
  completed_at?: string | null
  created_by_id: string
  assignees: TaskAssignee[]
  labels: Label[]
  subtask_count: number
  comment_count: number
  attachment_count: number
  created_at: string
  updated_at: string
}

export interface CommentItem {
  id: string
  task_id: string
  author_id: string
  author_name: string
  parent_comment_id?: string | null
  content: string
  is_deleted: boolean
  created_at: string
  updated_at: string
}

export interface AttachmentItem {
  id: string
  task_id: string
  filename: string
  content_type: string
  size_bytes: number
  uploaded_by_id: string
  created_at: string
}

export interface NotificationItem {
  id: string
  workspace_id?: string | null
  event_type: string
  title: string
  message: string
  entity_type?: string | null
  entity_id?: string | null
  is_read: boolean
  created_at: string
}

export interface AnalyticsOverview {
  total_projects: number
  active_projects: number
  completed_projects: number
  total_tasks: number
  pending_tasks: number
  completed_tasks: number
  overdue_tasks: number
  overdue_percentage: number
  completed_this_week: number
  assigned_to_me: number
}

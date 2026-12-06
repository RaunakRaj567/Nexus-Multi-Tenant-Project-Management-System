# Software Requirements Specification (SRS) — Nexus

## 1. Purpose
Nexus is a multi-tenant SaaS project management platform enabling organizations (workspaces) to manage projects, tasks, Kanban boards, team members, file attachments, real-time collaboration, notifications, audit logs, and analytics with strict tenant isolation.

## 2. User Roles (RBAC)
- **Owner**: Full control over workspace, members, projects, tasks, analytics, and workspace archival.
- **Admin**: Limited workspace settings, full member/invitation management, full project/task/analytics access.
- **Manager**: Create projects, limited project deletion, assign tasks, update tasks, comment, view analytics, optional member invitation.
- **Member**: Update assigned tasks, comment, limited analytics view.

## 3. Core Modules
1. Authentication & Session Management (Argon2id, short-lived JWT access tokens, rotating refresh tokens, email verification, password reset, active session revocation)
2. Multi-Tenant Workspaces & RBAC
3. Team Invitations (hashed one-time tokens, expiration, revocation, duplicate prevention)
4. Project Management (CRUD, archive, members, progress, deadlines, priority)
5. Task Management & Kanban Board (4 columns: `TODO`, `IN_PROGRESS`, `IN_REVIEW`, `COMPLETED`; priorities: `LOW`, `MEDIUM`, `HIGH`, `URGENT`; subtasks, dependencies, labels, assignees)
6. Real-Time Collaboration (WebSockets + Redis Pub/Sub)
7. Comments & Discussions (`@mentions`, replies, ownership checks)
8. File Attachments (content validation, private storage, authorized downloads)
9. Notifications (in-app bell + Celery email notifications)
10. Activity Audit Logs (immutable before/after snapshots)
11. Dashboard & Analytics (DB aggregations, Redis caching)
12. Search, Filtering, Sorting & Pagination

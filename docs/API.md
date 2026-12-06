# API Reference — Nexus

Base URL: `/api/v1`

- **Auth**: `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/me`, `/auth/verify-email`, `/auth/forgot-password`, `/auth/reset-password`, `/auth/change-password`, `/auth/sessions`, `/auth/sessions/{id}`, `/auth/deactivate`
- **Workspaces**: `/workspaces`, `/workspaces/{id}`, `/workspaces/{id}/members`, `/workspaces/{id}/members/{user_id}`
- **Invitations**: `/workspaces/{id}/invitations`, `/invitations/{token}`, `/invitations/{token}/accept`, `/invitations/{id}/revoke`
- **Projects**: `/workspaces/{id}/projects`, `/projects/{id}`, `/projects/{id}/members`
- **Tasks**: `/projects/{id}/tasks`, `/tasks/{id}`, `/tasks/{id}/assign`, `/tasks/{id}/status`, `/tasks/{id}/comments`, `/tasks/{id}/attachments`, `/tasks/{id}/subtasks`, `/tasks/{id}/dependencies`, `/tasks/{id}/labels`
- **Analytics**: `/workspaces/{id}/analytics/overview`, `/tasks`, `/projects`, `/members`
- **Notifications**: `/notifications`, `/notifications/{id}/read`, `/notifications/read-all`, `/notifications/unread-count`
- **Audit Logs**: `/workspaces/{id}/audit-logs`
- **WebSockets**: `/ws/projects/{project_id}`
- **Health**: `/health`

Interactive docs available at `/docs` (Swagger UI) and `/redoc` (ReDoc).

# Database Architecture — Nexus

Nexus models 19 core relational tables:
1. `users`
2. `refresh_tokens`
3. `workspaces`
4. `workspace_members`
5. `roles`
6. `permissions`
7. `role_permissions`
8. `invitations`
9. `projects`
10. `project_members`
11. `tasks`
12. `task_assignees`
13. `task_comments`
14. `task_attachments`
15. `notifications`
16. `activity_logs`
17. `labels`
18. `task_labels`
19. `task_dependencies`

Every workspace-owned resource carries `workspace_id` (or joins through a workspace-owned parent) and queries are strictly tenant-scoped.

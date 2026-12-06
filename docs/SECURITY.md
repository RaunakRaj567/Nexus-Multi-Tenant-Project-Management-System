# Security Engineering — Nexus

- **Password Hashing**: Argon2id via `pwdlib`
- **Tokens**: Short-lived JWT access tokens + rotating, revocable refresh tokens (hashed in DB)
- **RBAC & Multi-Tenancy**: Workspace membership + role permission checks on every tenant endpoint; cross-tenant lookups return `404` or `403` consistently
- **Rate Limiting**: Redis-backed (with in-memory fallback) on sensitive auth & invitation endpoints
- **File Uploads**: Extension + magic-byte content validation, randomized storage keys, size limits, authorized download endpoints
- **Audit Trail**: Immutable `activity_logs` with `old_values` and `new_values`

# Architecture — Nexus

Nexus follows a **Modular Monolith** with a strict 4-layer architecture:

1. **Presentation Layer (`app/api/v1/`, `app/websocket/`)**: FastAPI routers, Pydantic request/response schemas, dependency injection, WebSocket endpoints.
2. **Service Layer (`app/services/`, `app/permissions/`)**: Business logic, RBAC policy evaluation, transaction boundaries, audit logging, event emission.
3. **Repository Layer (`app/repositories/`)**: Tenant-scoped SQLAlchemy 2.0 queries.
4. **Infrastructure Layer (`app/database/`, `app/core/`, `app/workers/`)**: PostgreSQL, Redis (caching, rate limiting, Pub/Sub), Celery workers, S3/local file storage, email delivery.

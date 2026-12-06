# Nexus — Multi-Tenant Project Management SaaS

Nexus is a full-stack, multi-tenant project management and real-time collaboration platform built with **FastAPI**, **React + TypeScript**, **PostgreSQL**, **Redis**, and **Celery**.

## Architecture

- **Backend**: Modular monolith (`backend/app`) with layered architecture (Presentation -> Service -> Repository -> Infrastructure)
- **Frontend**: React 18 + TypeScript + Tailwind CSS + TanStack Query + React Hook Form + Zod + dnd-kit + Recharts + Zustand
- **Database**: PostgreSQL with SQLAlchemy 2.0 (async) & Alembic migrations (19 normalized tables)
- **Caching & Pub/Sub**: Redis (with automatic in-memory fallback for local dev without Redis)
- **Background Jobs**: Celery workers & beat scheduler (email notifications, task reminders)
- **Real-Time**: FastAPI WebSockets with project-level authorization and Redis Pub/Sub fan-out

## Quick Start (Docker Compose)

```bash
cp .env.example .env
docker compose up --build
```

- Frontend: `http://localhost:5173`
- Backend API & Swagger UI: `http://localhost:8000/docs`

## Quick Start (Local Dev without Docker)

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Uses SQLite locally if DATABASE_URL is sqlite+aiosqlite:///./nexus_local.db
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Documentation
- [SRS](docs/SRS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE.md)
- [API Reference](docs/API.md)
- [Security](docs/SECURITY.md)

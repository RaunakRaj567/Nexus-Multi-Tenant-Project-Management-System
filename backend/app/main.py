from contextlib import asynccontextmanager

import jwt
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text

import app.models  # noqa: F401
from app.api.v1 import auth, comments, invitations, notifications, projects, tasks, workspaces
from app.core.config import settings
from app.core.logging import logger, setup_logging
from app.core.redis_client import cache_client
from app.core.security import decode_token
from app.database.base import Base
from app.database.session import AsyncSessionLocal, engine
from app.models.project import Project
from app.models.workspace import WorkspaceMember
from app.websocket.manager import ws_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if settings.DATABASE_URL.startswith("sqlite"):
            cols = await conn.execute(text("PRAGMA table_info(tasks)"))
            col_names = {row[1] for row in cols.fetchall()}
            if "assignment_mode" not in col_names:
                await conn.execute(
                    text("ALTER TABLE tasks ADD COLUMN assignment_mode VARCHAR(24) NOT NULL DEFAULT 'ASSIGNED'")
                )
    logger.info("nexus_started", environment=settings.ENVIRONMENT)
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Nexus Multi-Tenant Project Management SaaS API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API v1 routers
api_prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=api_prefix)
app.include_router(workspaces.router, prefix=api_prefix)
app.include_router(invitations.router, prefix=api_prefix)
app.include_router(projects.router, prefix=api_prefix)
app.include_router(tasks.router, prefix=api_prefix)
app.include_router(comments.router, prefix=api_prefix)
app.include_router(notifications.router, prefix=api_prefix)


@app.get("/health", tags=["Health"])
async def health_check():
    db_ok = False
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False

    redis_ok = await cache_client.ping()
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "unavailable",
        "redis": "connected" if redis_ok else "in-memory-fallback",
    }


@app.websocket(f"{api_prefix}/ws/projects/{{project_id}}")
async def project_websocket(websocket: WebSocket, project_id: str, token: str = ""):
    if not token:
        await websocket.close(code=4001)
        return
    try:
        payload = decode_token(token)
        user_id = payload.get("sub")
        if not user_id or payload.get("type") != "access":
            await websocket.close(code=4001)
            return
    except jwt.PyJWTError:
        await websocket.close(code=4001)
        return

    # Authorize project & workspace membership before accepting
    async with AsyncSessionLocal() as db:
        proj_res = await db.execute(select(Project).where(Project.id == project_id, Project.is_archived == False))  # noqa: E712
        project = proj_res.scalar_one_or_none()
        if not project:
            await websocket.close(code=4004)
            return
        mem_res = await db.execute(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == project.workspace_id,
                WorkspaceMember.user_id == user_id,
            )
        )
        if not mem_res.scalar_one_or_none():
            await websocket.close(code=4003)
            return

    await ws_manager.connect(websocket, project_id, user_id)
    try:
        while True:
            # Keep connection alive; handle ping/pong
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, project_id, user_id)

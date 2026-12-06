import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_unauthenticated_access_returns_401(client: AsyncClient):
    res = await client.get("/api/v1/workspaces")
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_cross_tenant_isolation_and_rbac(client: AsyncClient):
    # User A creates Workspace A and Project A
    r1 = await client.post(
        "/api/v1/auth/register",
        json={"email": "alice@tenantA.com", "full_name": "Alice A", "password": "Password123!"},
    )
    headers_a = {"Authorization": f"Bearer {r1.json()['access_token']}"}
    ws_a = (await client.post("/api/v1/workspaces", json={"name": "Tenant A"}, headers=headers_a)).json()["id"]
    proj_a = (
        await client.post(f"/api/v1/workspaces/{ws_a}/projects", json={"name": "Secret A"}, headers=headers_a)
    ).json()["id"]

    # User B registers independently
    r2 = await client.post(
        "/api/v1/auth/register",
        json={"email": "bob@tenantB.com", "full_name": "Bob B", "password": "Password123!"},
    )
    headers_b = {"Authorization": f"Bearer {r2.json()['access_token']}"}

    # User B must NOT see Tenant A or Project A (404 avoids existence leakage)
    assert (await client.get(f"/api/v1/workspaces/{ws_a}", headers=headers_b)).status_code == 404
    assert (await client.get(f"/api/v1/projects/{proj_a}", headers=headers_b)).status_code == 404


@pytest.mark.asyncio
async def test_revoked_refresh_token_reuse_rejected(client: AsyncClient):
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "rot@nexus.dev", "full_name": "Rot User", "password": "Password123!"},
    )
    refresh_1 = reg.json()["refresh_token"]

    # Rotate once -> succeeds
    rot1 = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert rot1.status_code == 200

    # Reuse old refresh_1 -> rejected
    reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert reuse.status_code == 401


@pytest.mark.asyncio
async def test_invalid_file_upload_rejected(client: AsyncClient):
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "file@nexus.dev", "full_name": "File User", "password": "Password123!"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    ws_id = (await client.post("/api/v1/workspaces", json={"name": "File WS"}, headers=headers)).json()["id"]
    proj_id = (
        await client.post(f"/api/v1/workspaces/{ws_id}/projects", json={"name": "File P"}, headers=headers)
    ).json()["id"]
    task_id = (
        await client.post(f"/api/v1/projects/{proj_id}/tasks", json={"title": "Upload test"}, headers=headers)
    ).json()["id"]

    # Spoofed .pdf with executable/invalid bytes
    bad_upload = await client.post(
        f"/api/v1/tasks/{task_id}/attachments",
        files={"file": ("malware.pdf", b"MZ\x90\x00not-a-pdf", "application/pdf")},
        headers=headers,
    )
    assert bad_upload.status_code == 400

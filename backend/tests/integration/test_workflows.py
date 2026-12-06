import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_full_nexus_workflow(client: AsyncClient):
    # 1. Register & verify email
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "owner@nexus.dev", "full_name": "Alex Owner", "password": "Password123!"},
    )
    assert reg.status_code == 201
    data = reg.json()
    token = data["access_token"]
    verify_tok = data["verification_token"]

    ver = await client.post("/api/v1/auth/verify-email", json={"token": verify_tok})
    assert ver.status_code == 200

    headers = {"Authorization": f"Bearer {token}"}

    # 2. Create workspace
    ws_res = await client.post(
        "/api/v1/workspaces",
        json={"name": "Acme Corp", "description": "Primary engineering tenant"},
        headers=headers,
    )
    assert ws_res.status_code == 201
    ws_id = ws_res.json()["id"]

    # 3. Invite another user and accept
    reg2 = await client.post(
        "/api/v1/auth/register",
        json={"email": "dev@nexus.dev", "full_name": "Sam Dev", "password": "Password123!"},
    )
    assert reg2.status_code == 201
    dev_headers = {"Authorization": f"Bearer {reg2.json()['access_token']}"}
    dev_id = reg2.json()["user"]["id"]

    inv_res = await client.post(
        f"/api/v1/workspaces/{ws_id}/invitations",
        json={"email": "dev@nexus.dev", "role": "MEMBER"},
        headers=headers,
    )
    assert inv_res.status_code == 201
    inv_token = inv_res.json()["raw_token"]

    acc_res = await client.post(f"/api/v1/invitations/{inv_token}/accept", headers=dev_headers)
    assert acc_res.status_code == 200
    assert acc_res.json()["role"] == "MEMBER"

    # 4. Create project
    proj_res = await client.post(
        f"/api/v1/workspaces/{ws_id}/projects",
        json={"name": "Website Redesign", "priority": "HIGH"},
        headers=headers,
    )
    assert proj_res.status_code == 201
    proj_id = proj_res.json()["id"]

    # 5. Create task, assign to dev, move status to IN_PROGRESS & COMPLETED
    task_res = await client.post(
        f"/api/v1/projects/{proj_id}/tasks",
        json={"title": "Build Kanban UI", "priority": "URGENT", "assignee_ids": [dev_id]},
        headers=headers,
    )
    assert task_res.status_code == 201
    task_id = task_res.json()["id"]

    move_res = await client.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "IN_PROGRESS", "position": 1},
        headers=dev_headers,
    )
    assert move_res.status_code == 200
    assert move_res.json()["status"] == "IN_PROGRESS"

    # 6. Add comment with @mention
    cmt_res = await client.post(
        f"/api/v1/tasks/{task_id}/comments",
        json={"content": "Ready for review @owner@nexus.dev"},
        headers=dev_headers,
    )
    assert cmt_res.status_code == 201

    # 7. Check notifications & analytics
    notif_res = await client.get("/api/v1/notifications/unread-count", headers=headers)
    assert notif_res.status_code == 200
    assert notif_res.json()["unread_count"] >= 1

    analytics_res = await client.get(f"/api/v1/workspaces/{ws_id}/analytics/overview", headers=headers)
    assert analytics_res.status_code == 200
    assert analytics_res.json()["total_projects"] == 1
    assert analytics_res.json()["total_tasks"] == 1


@pytest.mark.asyncio
async def test_zero_signin_demo_session(client: AsyncClient):
    demo_res = await client.post("/api/v1/auth/demo")
    assert demo_res.status_code == 200
    token = demo_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    ws_res = await client.get("/api/v1/workspaces", headers=headers)
    assert ws_res.status_code == 200
    workspaces = ws_res.json()
    assert len(workspaces) >= 1

    proj_res = await client.get(f"/api/v1/workspaces/{workspaces[0]['id']}/projects", headers=headers)
    assert proj_res.status_code == 200
    assert len(proj_res.json()) >= 2

    # Create a new workspace in demo mode
    ws2_res = await client.post("/api/v1/workspaces", json={"name": "Design Studio"}, headers=headers)
    assert ws2_res.status_code == 201
    ws2_id = ws2_res.json()["id"]

    # Add a Manager and a Member directly in the new workspace
    mgr_res = await client.post(
        f"/api/v1/workspaces/{ws2_id}/members/demo-add",
        json={"full_name": "Elena Manager", "email": "elena@studio.dev", "role": "MANAGER"},
        headers=headers,
    )
    assert mgr_res.status_code == 201
    mgr_user_id = mgr_res.json()["user_id"]

    # Switch active login to Elena Manager
    switch_res = await client.post(
        "/api/v1/auth/demo/switch-user",
        json={"user_id": mgr_user_id, "workspace_id": ws2_id},
    )
    assert switch_res.status_code == 200
    mgr_headers = {"Authorization": f"Bearer {switch_res.json()['access_token']}"}
    ws_check = await client.get(f"/api/v1/workspaces/{ws2_id}", headers=mgr_headers)
    assert ws_check.status_code == 200
    assert ws_check.json()["role"] == "MANAGER"

    # Add a Member, create a project & task as Manager, and allocate task to Member
    mem_res = await client.post(
        f"/api/v1/workspaces/{ws2_id}/members/demo-add",
        json={"full_name": "Sam Member", "email": "sam@studio.dev", "role": "MEMBER"},
        headers=mgr_headers,
    )
    assert mem_res.status_code == 201
    mem_user_id = mem_res.json()["user_id"]

    # Manager cannot add ADMIN, only MEMBER
    mgr_add_admin = await client.post(
        f"/api/v1/workspaces/{ws2_id}/members/demo-add",
        json={"full_name": "Bad Admin", "email": "badadmin@studio.dev", "role": "ADMIN"},
        headers=mgr_headers,
    )
    assert mgr_add_admin.status_code == 403

    p_res = await client.post(
        f"/api/v1/workspaces/{ws2_id}/projects",
        json={"name": "Studio Launch", "priority": "HIGH"},
        headers=mgr_headers,
    )
    assert p_res.status_code == 201
    t_res = await client.post(
        f"/api/v1/projects/{p_res.json()['id']}/tasks",
        json={"title": "Design hero illustration", "priority": "HIGH"},
        headers=mgr_headers,
    )
    assert t_res.status_code == 201
    t_id = t_res.json()["id"]

    assign_res = await client.post(
        f"/api/v1/tasks/{t_id}/assign",
        json={"user_ids": [mem_user_id]},
        headers=mgr_headers,
    )
    assert assign_res.status_code == 200
    assert len(assign_res.json()["assignees"]) == 1

    # Assigning work to a non-MEMBER (e.g., MANAGER) must be rejected
    bad_assign_res = await client.post(
        f"/api/v1/tasks/{t_id}/assign",
        json={"user_ids": [mgr_user_id]},
        headers=mgr_headers,
    )
    assert bad_assign_res.status_code == 400

    # Switch to Member and verify they received the notification & cannot reassign
    mem_switch = await client.post(
        "/api/v1/auth/demo/switch-user",
        json={"user_id": mem_user_id, "workspace_id": ws2_id},
    )
    mem_headers = {"Authorization": f"Bearer {mem_switch.json()['access_token']}"}
    notifs = (await client.get("/api/v1/notifications", headers=mem_headers)).json()
    assert any(n["event_type"] == "TASK_ASSIGNED" and n["entity_id"] == t_id for n in notifs)

    forbidden_assign = await client.post(
        f"/api/v1/tasks/{t_id}/assign",
        json={"user_ids": [mgr_user_id]},
        headers=mem_headers,
    )
    assert forbidden_assign.status_code == 403

    # Manager creates an Open-to-All task; any Member can update it
    open_res = await client.post(
        f"/api/v1/projects/{p_res.json()['id']}/tasks",
        json={"title": "Open cleanup task", "priority": "LOW", "assignment_mode": "OPEN_TO_ALL"},
        headers=mgr_headers,
    )
    assert open_res.status_code == 201
    assert open_res.json()["assignment_mode"] == "OPEN_TO_ALL"
    assert open_res.json()["assignees"] == []

    mem_update_open = await client.patch(
        f"/api/v1/tasks/{open_res.json()['id']}",
        json={"title": "Open cleanup task (picked up)"},
        headers=mem_headers,
    )
    assert mem_update_open.status_code == 200

    # Only Admin/Owner can create a new workspace (Manager and Member are rejected with 403)
    mgr_ws_res = await client.post("/api/v1/workspaces", json={"name": "Blocked Mgr WS"}, headers=mgr_headers)
    assert mgr_ws_res.status_code == 403
    mem_ws_res = await client.post("/api/v1/workspaces", json={"name": "Blocked Mem WS"}, headers=mem_headers)
    assert mem_ws_res.status_code == 403

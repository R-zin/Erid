"""Actor key rotation: self-service and admin, revoking the old key and its tokens."""

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


async def _actor(client, slug, admin, name, role="writer"):
    r = await client.post(f"/api/workspaces/{slug}/actors", json={"name": name, "role": role}, headers=admin)
    return r.json()


async def _token(client, slug, key):
    r = await client.post(f"/api/workspaces/{slug}/token", json={"api_key": key})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def test_actor_rotates_its_own_key_and_old_credentials_die(client: AsyncClient, authed):
    slug, admin = authed
    actor = await _actor(client, slug, admin, "bot", role="reader")
    old = {"X-API-Key": actor["api_key"]}
    old_token = await _token(client, slug, actor["api_key"])

    r = await client.post(f"/api/workspaces/{slug}/actors/me/rotate-key", headers=old)
    assert r.status_code == 200 and r.json()["name"] == "bot"
    new = {"X-API-Key": r.json()["api_key"]}

    assert (await client.get(f"/api/workspaces/{slug}/tasks", headers=old)).status_code == 403
    assert (await client.get(f"/api/workspaces/{slug}/tasks", headers=old_token)).status_code == 403
    assert (await client.get(f"/api/workspaces/{slug}/tasks", headers=new)).status_code == 200
    new_token = await _token(client, slug, r.json()["api_key"])
    assert (await client.get(f"/api/workspaces/{slug}/tasks", headers=new_token)).status_code == 200


async def test_admin_rotates_another_actors_key(client: AsyncClient, authed):
    slug, admin = authed
    actor = await _actor(client, slug, admin, "leaky")
    r = await client.post(f"/api/workspaces/{slug}/actors/{actor['id']}/rotate-key", headers=admin)
    assert r.status_code == 200
    assert (
        await client.get(f"/api/workspaces/{slug}/tasks", headers={"X-API-Key": actor["api_key"]})
    ).status_code == 403
    trail = (
        await client.get(f"/api/workspaces/{slug}/audit", params={"action": "actor.key_rotated"}, headers=admin)
    ).json()
    assert trail[0]["target"] == "leaky"


async def test_non_admin_cannot_rotate_someone_else(client: AsyncClient, authed):
    slug, admin = authed
    victim = await _actor(client, slug, admin, "victim")
    writer = await _actor(client, slug, admin, "writer")
    r = await client.post(
        f"/api/workspaces/{slug}/actors/{victim['id']}/rotate-key", headers={"X-API-Key": writer["api_key"]}
    )
    assert r.status_code == 403
    assert (
        await client.get(f"/api/workspaces/{slug}/tasks", headers={"X-API-Key": victim["api_key"]})
    ).status_code == 200


async def test_shared_workspace_key_cannot_use_me(client: AsyncClient, authed):
    slug, admin = authed
    r = await client.post(f"/api/workspaces/{slug}/actors/me/rotate-key", headers=admin)
    assert r.status_code == 403


async def test_tokens_without_fingerprint_keep_working_until_expiry(client: AsyncClient, authed):
    """Tokens issued before key fingerprints existed carry none and stay valid."""
    from app.core.tokens import issue_token

    slug, admin = authed
    actor = await _actor(client, slug, admin, "legacy")
    ws_id = None
    token = issue_token(workspace_slug=slug, subject=actor["id"], role="writer", name="legacy", workspace_id=ws_id)
    r = await client.get(f"/api/workspaces/{slug}/tasks", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200

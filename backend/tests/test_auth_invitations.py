from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import get_settings
from app.core.security import create_access_token, decode_access_token


def _register(client, name: str):
    email = f"{name.lower()}-{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": "test-password-123", "display_name": name},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    return payload["access_token"], payload["user"], email


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_invitation_link_and_join_code_flow(client):
    owner_token, owner, _ = _register(client, "Owner")
    member_token, member, _ = _register(client, "Member")
    outsider_token, _, _ = _register(client, "Outsider")

    family = client.post(
        "/api/families",
        headers=_auth(owner_token),
        json={"name": "Invitation Test Family", "description": "Private circle"},
    )
    assert family.status_code == 201, family.text
    family_id = family.json()["id"]

    invite = client.post(
        f"/api/families/{family_id}/invite",
        headers=_auth(owner_token),
        json={"role": "member", "expires_hours": 24},
    )
    assert invite.status_code == 201, invite.text
    data = invite.json()
    code = data["code"]
    join_code = data["join_code"]
    assert data["invite_url"].endswith(f"/join/{code}")
    assert join_code

    preview = client.get(f"/api/invitations/{code}")
    assert preview.status_code == 200, preview.text
    assert preview.json()["family_name"] == "Invitation Test Family"
    assert preview.json()["inviter_name"] == owner["display_name"]
    assert preview.json()["status"] == "valid"
    assert preview.json()["already_member"] is False

    code_preview = client.get(f"/api/invitations/{join_code}")
    assert code_preview.status_code == 200, code_preview.text
    assert code_preview.json()["family_name"] == "Invitation Test Family"

    joined = client.post(f"/api/invitations/{join_code}/accept", headers=_auth(member_token))
    assert joined.status_code == 200, joined.text
    assert joined.json()["id"] == family_id

    members = client.get(f"/api/families/{family_id}/members", headers=_auth(owner_token)).json()["items"]
    assert {item["display_name"] for item in members} == {"Owner", "Member"}

    again = client.post(f"/api/invitations/{code}/accept", headers=_auth(member_token))
    assert again.status_code == 200, again.text

    already = client.get(f"/api/invitations/{code}", headers=_auth(member_token))
    assert already.status_code == 200
    assert already.json()["already_member"] is True

    used = client.post(f"/api/invitations/{code}/accept", headers=_auth(outsider_token))
    assert used.status_code == 409

    members_after = client.get(f"/api/families/{family_id}/members", headers=_auth(owner_token)).json()["items"]
    assert len(members_after) == 2


def test_revoked_invitation_is_rejected(client):
    owner_token, _, _ = _register(client, "Owner")
    member_token, _, _ = _register(client, "Member")
    family = client.post(
        "/api/families",
        headers=_auth(owner_token),
        json={"name": "Revoked Invite Family"},
    ).json()
    invite = client.post(
        f"/api/families/{family['id']}/invite",
        headers=_auth(owner_token),
        json={"expires_hours": 24},
    ).json()
    revoke = client.delete(
        f"/api/families/{family['id']}/invitations/{invite['id']}",
        headers=_auth(owner_token),
    )
    assert revoke.status_code == 204
    accepted = client.post(f"/api/invitations/{invite['code']}/accept", headers=_auth(member_token))
    assert accepted.status_code == 410


def test_session_is_capped_at_72_hours_and_old_token_is_rejected(client):
    token, user, _ = _register(client, "Session")
    payload = decode_access_token(token)
    assert payload["exp"] - payload["iat"] <= 72 * 60 * 60

    settings = get_settings()
    now = datetime.now(timezone.utc)
    old_iat = int((now - timedelta(hours=73)).timestamp())
    old_token = jwt.encode(
        {
            "sub": user["id"],
            "jti": "old-session-jti",
            "type": "access",
            "iat": old_iat,
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )
    rejected = client.get("/api/auth/me", headers=_auth(old_token))
    assert rejected.status_code == 401


def test_list_invitations_backfills_missing_join_code(client):
    from app.db.session import SessionLocal
    from app.models.models import FamilyInvitation

    owner_token, _, _ = _register(client, "Backfill")
    family = client.post(
        "/api/families",
        headers=_auth(owner_token),
        json={"name": "Backfill Family"},
    ).json()
    invite = client.post(
        f"/api/families/{family['id']}/invite",
        headers=_auth(owner_token),
        json={"expires_hours": 24},
    ).json()
    db = SessionLocal()
    try:
        row = db.get(FamilyInvitation, invite["id"])
        row.join_code = None
        db.commit()
    finally:
        db.close()

    listed = client.get(f"/api/families/{family['id']}/invitations", headers=_auth(owner_token))
    assert listed.status_code == 200, listed.text
    item = next(x for x in listed.json()["items"] if x["id"] == invite["id"])
    assert item["join_code"]

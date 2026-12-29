from __future__ import annotations

import uuid
from datetime import datetime, timezone

from app.db.session import SessionLocal
from app.models.models import MemoryVideo


def _register(client, name: str):
    email = f"{name.lower()}-{uuid.uuid4().hex[:8]}@example.com"
    response = client.post("/api/auth/register", json={"email": email, "password": "test-password-123", "display_name": name})
    assert response.status_code == 201, response.text
    payload = response.json()
    return payload["access_token"], payload["user"], email


def _auth(token: str):
    return {"Authorization": f"Bearer {token}"}


def _family_with_two_members(client):
    a_token, a_user, _ = _register(client, "A")
    b_token, b_user, b_email = _register(client, "B")
    family = client.post("/api/families", headers=_auth(a_token), json={"name": "Reel Family"}).json()
    invite = client.post(f"/api/families/{family['id']}/invite", headers=_auth(a_token), json={"email": b_email, "expires_hours": 24}).json()
    accepted = client.post(f"/api/invitations/{invite['code']}/accept", headers=_auth(b_token))
    assert accepted.status_code == 200, accepted.text
    return family["id"], a_token, b_token, a_user, b_user


def test_approved_reel_is_visible_to_all_family_members(client):
    family_id, a_token, b_token, _, _ = _family_with_two_members(client)
    update = client.post(
        "/api/updates",
        headers=_auth(a_token),
        json={"family_id": family_id, "title": "Reel day", "text": "A little day", "publish": True},
    )
    assert update.status_code == 201, update.text
    update_id = update.json()["id"]
    db = SessionLocal()
    try:
        db.add(
            MemoryVideo(
                update_id=update_id,
                family_circle_id=family_id,
                user_id=update.json()["author"]["id"],
                status="ready",
                storage_key="families/test/reel.mp4",
                approved_at=datetime.now(timezone.utc),
                title="Reel day",
                narrative="A little day",
            )
        )
        db.commit()
    finally:
        db.close()
    # Published updates show their latest reel to every family member.
    db = SessionLocal()
    try:
        db.add(
            MemoryVideo(
                update_id=update_id,
                family_circle_id=family_id,
                user_id=update.json()["author"]["id"],
                status="ready",
                storage_key="families/test/reel-draft.mp4",
                approved_at=None,
                title="New private draft",
                narrative="Draft",
            )
        )
        db.commit()
    finally:
        db.close()

    for token in (a_token, b_token):
        feed = client.get(f"/api/updates?family_id={family_id}&limit=20", headers=_auth(token))
        assert feed.status_code == 200, feed.text
        item = next(row for row in feed.json()["items"] if row["id"] == update_id)
        assert item["video"] is not None
        assert item["video"]["video_url"]
        assert item["video"]["title"] == "New private draft"


def test_saved_story_filters_my_stories_and_time_machine(client):
    family_id, a_token, b_token, _, _ = _family_with_two_members(client)
    update = client.post(
        "/api/updates",
        headers=_auth(a_token),
        json={"family_id": family_id, "title": "Saved story", "text": "Keep this one", "publish": True},
    ).json()
    update_id = update["id"]

    saved = client.post(f"/api/updates/{update_id}/save", headers=_auth(b_token))
    assert saved.status_code == 200, saved.text
    assert saved.json()["saved"] is True

    mine = client.get(
        f"/api/updates?family_id={family_id}&saved_only=true&saved_scope=me",
        headers=_auth(b_token),
    )
    assert mine.status_code == 200, mine.text
    assert [row["id"] for row in mine.json()["items"]] == [update_id]

    a_saved = client.get(
        f"/api/updates?family_id={family_id}&saved_only=true&saved_scope=me",
        headers=_auth(a_token),
    )
    assert a_saved.json()["items"] == []

    author_saved = client.post(f"/api/updates/{update_id}/save", headers=_auth(a_token))
    assert author_saved.status_code == 200
    time_machine = client.get(
        f"/api/memories?family_id={family_id}&saved_only=true&saved_scope=me_or_author",
        headers=_auth(a_token),
    )
    assert time_machine.status_code == 200, time_machine.text
    assert [row["id"] for row in time_machine.json()["items"]] == [update_id]

    unsaved = client.post(f"/api/updates/{update_id}/save", headers=_auth(b_token))
    assert unsaved.json()["saved"] is False

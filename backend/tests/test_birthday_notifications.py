from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.models import Notification
from app.services.notification_service import notify_birthdays


def _register(client, name: str):
    email = f"{name.lower()}-{uuid.uuid4().hex[:8]}@example.com"
    response = client.post("/api/auth/register", json={"email": email, "password": "test-password-123", "display_name": name})
    assert response.status_code == 201, response.text
    payload = response.json()
    return payload["access_token"], payload["user"], email


def _auth(token: str):
    return {"Authorization": f"Bearer {token}"}


def test_birthday_notification_is_created_for_family_once_per_day(client):
    a_token, a_user, _ = _register(client, "BirthdayA")
    b_token, b_user, b_email = _register(client, "BirthdayB")
    family = client.post("/api/families", headers=_auth(a_token), json={"name": "Birthday Family"}).json()
    invite = client.post(f"/api/families/{family['id']}/invite", headers=_auth(a_token), json={"email": b_email, "expires_hours": 24}).json()
    accepted = client.post(f"/api/invitations/{invite['code']}/accept", headers=_auth(b_token))
    assert accepted.status_code == 200, accepted.text
    today = date.today().isoformat()
    saved = client.put(f"/api/birthdays/{family['id']}", headers=_auth(a_token), json={"birthday": today, "note": "Cake day"})
    assert saved.status_code == 200, saved.text

    db = SessionLocal()
    try:
        notify_birthdays(db)
        db.commit()
        rows = db.scalars(select(Notification).where(Notification.kind == "birthday", Notification.user_id.in_([a_user["id"], b_user["id"]]))).all()
        assert len(rows) >= 2
        count = len(rows)
        notify_birthdays(db)
        db.commit()
        rows_again = db.scalars(select(Notification).where(Notification.kind == "birthday", Notification.user_id.in_([a_user["id"], b_user["id"]]))).all()
        assert len(rows_again) == count
    finally:
        db.close()

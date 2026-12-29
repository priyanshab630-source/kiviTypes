from __future__ import annotations

import io
import os
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from PIL import Image, ImageDraw

from app.db.session import SessionLocal
from app.integrations.sarvam import get_sarvam
from app.models.models import FamilyInvitation


def _photo(color: tuple[int, int, int]) -> bytes:
    image = Image.new("RGB", (1200, 1600), color)
    draw = ImageDraw.Draw(image)
    draw.ellipse((240, 360, 960, 1080), fill=(250, 236, 222))
    draw.rectangle((0, 1280, 1200, 1600), fill=(80, 50, 35))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=88)
    return buffer.getvalue()


def _register(client, name: str) -> tuple[str, dict, str]:
    email = f"dor.test.{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": "DORtest123!", "display_name": name},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    return payload["access_token"], payload["user"], email


@pytest.mark.skipif(not os.getenv("SARVAM_API_KEY"), reason="SARVAM_API_KEY is not configured; real Sarvam journey test skipped.")
def test_real_sarvam_family_journey(client):
    a_token, a_user, a_email = _register(client, "Priyansha")
    b_token, b_user, b_email = _register(client, "Maa")
    c_token, c_user, _ = _register(client, "Outsider")
    ha, hb, hc = {"Authorization": f"Bearer {a_token}"}, {"Authorization": f"Bearer {b_token}"}, {"Authorization": f"Bearer {c_token}"}

    # Family circle, invitation, explicit accept, and cross-family protection.
    family = client.post("/api/families", headers=ha, json={"name": "Our little world", "description": "Daily little things"}).json()
    fid = family["id"]
    invite = client.post(f"/api/families/{fid}/invite", headers=ha, json={"email": b_email, "expires_hours": 24})
    assert invite.status_code == 201, invite.text
    code = invite.json()["code"]
    preview = client.get(f"/api/invitations/{code}")
    assert preview.status_code == 200 and preview.json()["status"] == "valid"
    assert client.post(f"/api/invitations/{code}/accept", headers=hc).status_code == 403
    accepted = client.post(f"/api/invitations/{code}/accept", headers=hb)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["role"] == "member"
    assert client.get(f"/api/moods/family/{fid}", headers=hc).status_code == 403
    assert client.get(f"/api/families/{fid}/members", headers=hb).status_code == 200
    members = client.get(f"/api/families/{fid}/members", headers=hb).json()["items"]
    assert {m["display_name"] for m in members} == {"Priyansha", "Maa"}

    # Expired invitation is rejected.
    expired = client.post(f"/api/families/{fid}/invite", headers=ha, json={"expires_hours": 1}).json()
    db = SessionLocal()
    try:
        row = db.get(FamilyInvitation, expired["id"])
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()
    finally:
        db.close()
    assert client.post(f"/api/invitations/{expired['code']}/accept", headers=hc).status_code == 410

    # AI daily mood questions (one Sarvam 105B call generates all three).
    questions = client.get("/api/moods/questions", headers=ha)
    assert questions.status_code == 200, questions.text
    qitems = questions.json()["items"]
    assert {q["period"] for q in qitems} == {"morning", "afternoon", "evening"}
    assert all(q["question"] for q in qitems)

    # Real Bulbul voice note, then Saaras transcription, user approval, Prism + 105B interpretation.
    sarvam = get_sarvam()
    audio = sarvam.tts("Main aaj bahut khush hoon kyunki meri beti ne phone kiya.", "hi-IN")
    upload = client.post(
        "/api/media/upload",
        headers=ha,
        data={"family_id": fid},
        files={"file": ("morning-note.mp3", audio, "audio/mpeg")},
    )
    assert upload.status_code == 201, upload.text
    voice_asset_id = upload.json()["id"]
    transcript = client.post("/api/ai/transcribe", headers=ha, data={"media_id": voice_asset_id, "language_code": "hi-IN"})
    assert transcript.status_code == 200, transcript.text
    tr = transcript.json()["transcript"]
    assert tr["transcript"] and tr["status"] == "draft"
    approved = client.put(f"/api/ai/transcripts/{tr['id']}", headers=ha, json={"transcript": tr["transcript"], "approve": True})
    assert approved.status_code == 200 and approved.json()["status"] == "approved"

    interpretation = client.post(
        "/api/moods/interpret", headers=ha, json={"text": tr["transcript"], "family_id": fid, "period": "morning"}
    )
    assert interpretation.status_code == 200, interpretation.text
    mood = interpretation.json()
    assert mood["ambiguous"] is False, mood
    assert mood["mood_code"] == "happy", mood
    assert mood["requires_confirmation"] is True

    checkin = client.post(
        "/api/moods/check-in",
        headers=ha,
        json={
            "family_ids": [fid],
            "mood_code": mood["mood_code"],
            "original_response": tr["transcript"],
            "caption": mood["caption"],
            "period": "morning",
        },
    )
    assert checkin.status_code == 201, checkin.text
    checkin_id = checkin.json()["items"][0]["id"]

    # Second mood update in one day replaces current; history keeps both.
    afternoon = client.post(
        "/api/moods/check-in",
        headers=ha,
        json={"family_ids": [fid], "mood_code": "tired", "caption": "Long day.", "period": "afternoon"},
    )
    assert afternoon.status_code == 201
    family_moods = client.get(f"/api/moods/family/{fid}", headers=hb)
    assert family_moods.status_code == 200, family_moods.text
    cards = {c["user"]["display_name"]: c for c in family_moods.json()["members"]}
    assert cards["Priyansha"]["mood"]["mood"]["code"] == "tired"
    assert cards["Maa"]["mood"] is None
    assert len(client.get("/api/moods/history", headers=ha).json()["items"]) == 2

    # Family reaction with a short supportive note; owner sees the note.
    react = client.post(f"/api/moods/{checkin_id}/react", headers=hb, json={"emoji": "❤️", "message": "So happy for you!"})
    assert react.status_code == 200, react.text
    owner_view = client.get(f"/api/moods/family/{fid}", headers=ha).json()
    owner_card = next(c for c in owner_view["members"] if c["user"]["display_name"] == "Priyansha")
    first = next(item for item in owner_card["today"] if item["id"] == checkin_id)
    assert first["reactions"][0]["messages"][0]["message"] == "So happy for you!"

    # Delete current mood; it must disappear from the family status row.
    current = client.get("/api/moods/current", headers=ha).json()["items"][0]
    assert client.delete(f"/api/moods/{current['id']}", headers=ha).status_code == 204
    assert all(c["mood"] is None for c in client.get(f"/api/moods/family/{fid}", headers=hb).json()["members"])

    # My Day with two photos and the approved voice note.
    photo_ids = []
    for color in [(214, 160, 120), (160, 185, 150)]:
        up = client.post(
            "/api/media/upload",
            headers=ha,
            data={"family_id": fid},
            files={"file": ("moment.jpg", _photo(color), "image/jpeg")},
        )
        assert up.status_code == 201, up.text
        photo_ids.append(up.json()["id"])
    daily_question = client.get(f"/api/ai/daily-question?family_id={fid}", headers=ha)
    assert daily_question.status_code == 200 and daily_question.json()["question"]
    update = client.post(
        "/api/updates",
        headers=ha,
        json={
            "family_id": fid,
            "title": "A slow, warm day",
            "text": "Chai in the morning, then some time with the plants. I called Maa in the evening.",
            "category": "everyday",
            "media": [{"asset_id": photo_ids[0], "caption": "Morning chai"}, {"asset_id": photo_ids[1], "caption": "The plants"}, {"asset_id": voice_asset_id}],
            "ai_question": daily_question.json()["question"],
            "publish": True,
        },
    )
    assert update.status_code == 201, update.text
    update_id = update.json()["id"]
    assert update.json()["status"] == "published" and len(update.json()["media"]) == 3
    assert client.get(f"/api/updates/{update_id}", headers=hc).status_code == 403

    # Feed + reaction.
    feed = client.get(f"/api/updates?family_id={fid}", headers=hb)
    assert feed.status_code == 200 and feed.json()["total"] == 1
    assert client.post(f"/api/updates/{update_id}/react", headers=hb, json={"emoji": "❤️"}).status_code == 200

    # AI narrative + FFmpeg silent video + explicit approval.
    memory = client.post("/api/ai/generate-memory", headers=ha, json={"update_id": update_id})
    assert memory.status_code == 200, memory.text
    assert memory.json()["narrative"] and memory.json()["title"]
    video = client.post("/api/ai/generate-video", headers=ha, json={"update_id": update_id})
    assert video.status_code == 200, video.text
    video_id = video.json()["id"]
    status = client.get(f"/api/ai/video-status/{video_id}", headers=ha)
    assert status.status_code == 200, status.text
    video_data = status.json()
    assert video_data["status"] == "ready", video_data
    assert video_data["video_url"] and video_data["duration_seconds"] >= 10
    assert video_data["approved_at"] is None
    # Unapproved video is not visible to another family member.
    assert client.get(f"/api/ai/video-status/{video_id}", headers=hb).status_code == 404
    approved_video = client.post(f"/api/ai/videos/{video_id}/approve", headers=ha)
    assert approved_video.status_code == 200 and approved_video.json()["approved_at"]
    b_update = client.get(f"/api/updates/{update_id}", headers=hb).json()
    assert b_update["video"] and b_update["video"]["is_approved"] is True
    video_bytes = client.get(b_update["video"]["video_url"]).content
    assert len(video_bytes) > 10000

    # Weekly question, answers, monthly recap, birthday, translation and Bulbul audio.
    weekly = client.get(f"/api/questions?family_id={fid}", headers=ha)
    assert weekly.status_code == 200, weekly.text
    qid = weekly.json()["id"]
    answered = client.post(f"/api/questions/{qid}/answer", headers=hb, json={"text": "The morning chai on the balcony."})
    assert answered.status_code == 200 and len(answered.json()["answers"]) == 1

    today = date.today()
    monthly = client.get(f"/api/memories/monthly?family_id={fid}&year={today.year}&month={today.month}", headers=ha)
    assert monthly.status_code == 200, monthly.text
    stats = monthly.json()["stats"]
    assert stats["moments"] == 1 and stats["photographs"] == 2 and stats["voice_stories"] == 1
    assert monthly.json()["summary"]

    birthday = client.put(f"/api/birthdays/{fid}", headers=ha, json={"birthday": "1998-12-30", "note": "Loves chai"})
    assert birthday.status_code == 200, birthday.text
    bid = birthday.json()["id"]
    draft = client.post(f"/api/birthdays/{bid}/draft", headers=hb, json={"tone": "warm"})
    assert draft.status_code == 200, draft.text
    wish = client.post(f"/api/birthdays/{bid}/wish", headers=hb, json={"message": draft.json()["message"]})
    assert wish.status_code == 200 and len(wish.json()["wishes"]) == 1

    translated = client.post(
        "/api/ai/translate", headers=ha, json={"text": "Chai in the morning, then some time with the plants.", "target_language": "hi-IN", "source_language": "auto", "source_type": "update", "source_id": update_id}
    )
    assert translated.status_code == 200, translated.text
    assert translated.json()["translated_text"]
    spoken = client.post("/api/ai/speak", headers=ha, json={"text": memory.json()["narrative"], "language_code": "hi-IN"})
    assert spoken.status_code == 200, spoken.text
    assert spoken.json()["audio_url"]

    # Notifications and privacy.
    notes = client.get("/api/notifications", headers=hb)
    assert notes.status_code == 200 and notes.json()["unread_count"] >= 1
    note_id = notes.json()["items"][0]["id"]
    assert client.put(f"/api/notifications/{note_id}/read", headers=hb).json()["is_read"] is True

    # Multiple circles: A creates a second circle; B is not a member.
    second = client.post("/api/families", headers=ha, json={"name": "College friends"}).json()
    assert len(client.get("/api/families", headers=ha).json()["items"]) == 2
    assert client.get(f"/api/moods/family/{second['id']}", headers=hb).status_code == 403
    # Unsupported media is rejected.
    bad = client.post("/api/media/upload", headers=ha, files={"file": ("notes.txt", b"not media", "text/plain")})
    assert bad.status_code == 422

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger("dor.content_studio")
BASE = "https://api.sarvam.ai/dubbing"


class ContentStudioError(Exception):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _headers() -> dict[str, str]:
    s = get_settings()
    if not s.sarvam_api_key:
        raise ContentStudioError("Sarvam API key is not configured.")
    return {"api-subscription-key": s.sarvam_api_key}


def create_dubbing_job(
    video_bytes: bytes,
    *,
    source_language: str,
    target_languages: list[str],
    voice_id: str = "ishita",
    job_name: str = "DOR reel",
) -> str:
    """Create, upload, and start a Content Studio dubbing job. Returns provider job id."""
    headers = _headers()
    body = {
        "src_lang": source_language or "auto",
        "target_langs": target_languages,
        "export_options": ["video"],
        "voice_cloning": False,
        "voice_id": voice_id,
        "pace_preset": "normal",
        "num_speakers": 1,
        "job_name": job_name[:80],
    }
    try:
        with httpx.Client(timeout=120, follow_redirects=True) as client:
            created = client.post(f"{BASE}/jobs", headers={**headers, "Content-Type": "application/json"}, json=body)
            if created.status_code >= 400:
                raise ContentStudioError(f"Content Studio job create failed ({created.status_code}): {created.text[:300]}", created.status_code)
            data = created.json().get("data") or {}
            job_id = data.get("job_id")
            upload_url = data.get("upload_url")
            if not job_id or not upload_url:
                raise ContentStudioError("Content Studio did not return a job id and upload URL.")
            uploaded = client.put(
                upload_url,
                content=video_bytes,
                headers={"Content-Type": "video/mp4", "x-ms-blob-type": "BlockBlob"},
            )
            if uploaded.status_code >= 400:
                raise ContentStudioError(f"Content Studio upload failed ({uploaded.status_code}).", uploaded.status_code)
            started = client.post(f"{BASE}/jobs/{job_id}/start", headers=headers)
            if started.status_code >= 400:
                raise ContentStudioError(f"Content Studio start failed ({started.status_code}): {started.text[:300]}", started.status_code)
            return str(job_id)
    except ContentStudioError:
        raise
    except Exception as exc:
        raise ContentStudioError(f"Content Studio request failed: {type(exc).__name__}: {str(exc)[:300]}") from exc


def get_dubbing_status(job_id: str) -> dict[str, Any]:
    headers = _headers()
    try:
        with httpx.Client(timeout=60, follow_redirects=True) as client:
            live = client.get(f"{BASE}/jobs/{job_id}/live-status", headers=headers)
            if live.status_code >= 400:
                raise ContentStudioError(f"Content Studio status failed ({live.status_code}): {live.text[:300]}", live.status_code)
            live_data = live.json().get("data") or {}
            live_status = str(live_data.get("status") or "queued")
            exports_data: list[dict[str, Any]] = []
            if live_status in ("completed", "partial_failure"):
                exp = client.get(f"{BASE}/jobs/{job_id}/export-status", headers=headers, params={"limit": 100})
                if exp.status_code < 400:
                    exports_data = exp.json().get("data", {}).get("exports") or []
                completed_video = any(
                    e.get("status") == "completed" and e.get("export_type") == "video" and e.get("download_url")
                    for e in exports_data
                )
                if not completed_video:
                    pending = any(e.get("status") in ("queued", "in_progress", "pending") for e in exports_data)
                    if not pending and exports_data:
                        return {
                            "status": "failed",
                            "progress": int(live_data.get("progress") or 0),
                            "current_step": "export",
                            "current_step_label": "Dubbed export failed",
                            "error_message": "Content Studio could not produce the dubbed video export.",
                            "exports": exports_data,
                        }
                    return {
                        "status": "in_progress",
                        "progress": max(1, min(99, int(live_data.get("progress") or 99))),
                        "current_step": "export",
                        "current_step_label": "Rendering dubbed video",
                        "error_message": None,
                        "exports": exports_data,
                    }
            return {
                "status": live_status,
                "progress": int(live_data.get("progress") or 0),
                "current_step": live_data.get("current_step"),
                "current_step_label": live_data.get("current_step_label"),
                "error_message": live_data.get("error_message"),
                "exports": exports_data,
            }
    except ContentStudioError:
        raise
    except Exception as exc:
        raise ContentStudioError(f"Content Studio status request failed: {type(exc).__name__}: {str(exc)[:300]}") from exc

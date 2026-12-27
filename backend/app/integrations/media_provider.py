from __future__ import annotations

import base64
import json
import logging
import time
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger("dor.media_provider")


class MediaProviderError(Exception):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def image_generation_configured() -> bool:
    s = get_settings()
    return bool(s.image_api_base_url and s.image_api_key and s.image_model)


def video_generation_configured() -> bool:
    s = get_settings()
    return bool(s.replicate_api_token and s.replicate_video_version)


def _image_prompt(visual: str) -> str:
    return (
        "Original hand-painted animated storybook illustration, warm cinematic light, soft gouache texture, "
        "gentle natural colours, vertical 9:16 composition, no text, no logos, no watermarks, no real-person likeness. "
        f"Scene: {visual}"
    )


def generate_image(visual: str) -> bytes | None:
    """Generate one illustration through an OpenAI-compatible images endpoint.

    Returns None when no provider is configured. Raises MediaProviderError when a
    configured provider fails, so the caller can fall back to the built-in engine.
    """
    if not image_generation_configured():
        return None
    s = get_settings()
    url = f"{str(s.image_api_base_url).rstrip('/')}/images/generations"
    body: dict[str, Any] = {
        "model": s.image_model,
        "prompt": _image_prompt(visual),
        "n": 1,
        "size": s.image_size,
    }
    try:
        with httpx.Client(timeout=s.image_timeout_seconds) as client:
            response = client.post(url, headers={"Authorization": f"Bearer {s.image_api_key}", "Content-Type": "application/json"}, json=body)
            if response.status_code >= 400:
                raise MediaProviderError(f"Image provider failed ({response.status_code}): {response.text[:300]}", response.status_code)
            payload = response.json()
            item = (payload.get("data") or [{}])[0]
            if item.get("b64_json"):
                return base64.b64decode(item["b64_json"])
            if item.get("url"):
                image = client.get(item["url"])
                image.raise_for_status()
                return image.content
    except MediaProviderError:
        raise
    except Exception as exc:
        raise MediaProviderError(f"Image provider request failed: {type(exc).__name__}: {str(exc)[:300]}") from exc
    raise MediaProviderError("Image provider returned no image.")


def generate_video(image_bytes: bytes, visual: str, duration: float) -> bytes | None:
    """Generate a short animated clip through a configured Replicate model version.

    The Replicate model version is intentionally configuration-driven: different
    image-to-video models use different input keys and durations.
    """
    if not video_generation_configured():
        return None
    s = get_settings()
    data_uri = "data:image/jpeg;base64," + base64.b64encode(image_bytes).decode("ascii")
    provider_input: dict[str, Any] = {
        s.replicate_video_image_key: data_uri,
        s.replicate_video_prompt_key: _image_prompt(visual),
        "duration": duration,
    }
    if s.replicate_video_extra_input_json:
        try:
            extra = json.loads(s.replicate_video_extra_input_json)
            if isinstance(extra, dict):
                provider_input.update(extra)
        except json.JSONDecodeError as exc:
            raise MediaProviderError("REPLICATE_VIDEO_EXTRA_INPUT_JSON is not valid JSON.") from exc
    headers = {"Authorization": f"Bearer {s.replicate_api_token}", "Content-Type": "application/json"}
    try:
        with httpx.Client(timeout=60) as client:
            created = client.post(
                "https://api.replicate.com/v1/predictions",
                headers=headers,
                json={"version": s.replicate_video_version, "input": provider_input},
            )
            if created.status_code >= 400:
                raise MediaProviderError(f"Video provider failed ({created.status_code}): {created.text[:300]}", created.status_code)
            prediction = created.json()
            get_url = (prediction.get("urls") or {}).get("get") or f"https://api.replicate.com/v1/predictions/{prediction.get('id')}"
            deadline = time.monotonic() + s.video_timeout_seconds
            while time.monotonic() < deadline:
                status = prediction.get("status")
                if status == "succeeded":
                    output = prediction.get("output")
                    if isinstance(output, list) and output:
                        output = output[0]
                    if isinstance(output, dict):
                        output = output.get("video") or output.get("url") or output.get("output")
                    if not isinstance(output, str):
                        raise MediaProviderError("Video provider returned an unsupported output shape.")
                    clip = client.get(output)
                    clip.raise_for_status()
                    return clip.content
                if status in ("failed", "canceled"):
                    raise MediaProviderError(f"Video provider prediction {status}: {str(prediction.get('error'))[:300]}")
                time.sleep(5)
                polled = client.get(get_url, headers=headers)
                if polled.status_code >= 400:
                    raise MediaProviderError(f"Video provider poll failed ({polled.status_code}).", polled.status_code)
                prediction = polled.json()
    except MediaProviderError:
        raise
    except Exception as exc:
        raise MediaProviderError(f"Video provider request failed: {type(exc).__name__}: {str(exc)[:300]}") from exc
    raise MediaProviderError("Video provider timed out before producing a clip.")

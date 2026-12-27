from __future__ import annotations

import base64
import io
import json
import logging
import re
import time
import zipfile
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger("dor.sarvam")

MAYURA_LANGUAGES = {
    "bn-IN",
    "en-IN",
    "gu-IN",
    "hi-IN",
    "kn-IN",
    "ml-IN",
    "mr-IN",
    "od-IN",
    "pa-IN",
    "ta-IN",
    "te-IN",
}
TTS_LANGUAGES = MAYURA_LANGUAGES
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class SarvamError(Exception):
    def __init__(self, message: str, status_code: int | None = None, code: str | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class SarvamNotConfigured(SarvamError):
    pass


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        value = json.loads(cleaned)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass
    start = cleaned.find("{")
    if start >= 0:
        try:
            value, _ = json.JSONDecoder().raw_decode(cleaned[start:])
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            pass
    raise SarvamError("The AI response was not valid JSON.")


def _chunks(text: str, limit: int) -> list[str]:
    text = text.strip()
    if len(text) <= limit:
        return [text] if text else []
    parts: list[str] = []
    current = ""
    for sentence in re.split(r"(?<=[.!?।\n])\s+", text):
        if not sentence:
            continue
        if len(current) + len(sentence) + 1 <= limit:
            current = f"{current} {sentence}".strip()
        else:
            if current:
                parts.append(current)
            while len(sentence) > limit:
                parts.append(sentence[:limit])
                sentence = sentence[limit:]
            current = sentence
    if current:
        parts.append(current)
    return parts


class SarvamClient:
    def __init__(self):
        self.settings = get_settings()

    def _key(self) -> str:
        if not self.settings.sarvam_api_key:
            raise SarvamNotConfigured("Sarvam AI is not configured. Set SARVAM_API_KEY on the server.")
        return self.settings.sarvam_api_key

    def _headers(self) -> dict[str, str]:
        return {"api-subscription-key": self._key()}

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self.settings.sarvam_base_url.rstrip('/')}{path}"
        attempts = max(1, self.settings.sarvam_max_retries)
        last_error: SarvamError | None = None
        for attempt in range(attempts):
            try:
                with httpx.Client(timeout=self.settings.sarvam_timeout_seconds, follow_redirects=True) as client:
                    response = client.request(
                        method,
                        url,
                        headers=self._headers(),
                        json=json_body,
                        data=data,
                        files=files,
                    )
            except httpx.HTTPError as exc:
                last_error = SarvamError(f"Could not reach Sarvam AI: {type(exc).__name__}")
                if attempt + 1 < attempts:
                    time.sleep(0.6 * (2**attempt))
                    continue
                raise last_error from exc

            if response.status_code < 400:
                try:
                    return response.json()
                except ValueError as exc:
                    raise SarvamError("Sarvam AI returned a non-JSON response.", response.status_code) from exc

            code: str | None = None
            message = response.text[:500]
            try:
                body = response.json()
                error = body.get("error") if isinstance(body, dict) else None
                if isinstance(error, dict):
                    code = error.get("code")
                    message = error.get("message") or message
                elif isinstance(body, dict) and body.get("detail"):
                    message = str(body["detail"])[:500]
            except ValueError:
                pass
            last_error = SarvamError(
                f"Sarvam AI request failed ({response.status_code}): {message}",
                response.status_code,
                code,
            )
            if response.status_code in RETRYABLE_STATUS and attempt + 1 < attempts:
                time.sleep(0.6 * (2**attempt))
                continue
            raise last_error
        raise last_error or SarvamError("Sarvam AI request failed.")

    # ---------- Token Factory: Sarvam 105B ----------
    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        max_tokens: int = 1200,
        temperature: float = 0.4,
    ) -> str:
        model = model or self.settings.sarvam_chat_model
        body: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if model == self.settings.sarvam_chat_model and "conversations" not in model:
            body["reasoning_effort"] = "low"
        data = self._request("POST", "/v2/chat/completions", json_body=body)
        choices = data.get("choices") or []
        content = ((choices[0] if choices else {}).get("message") or {}).get("content")
        if not isinstance(content, str) or not content.strip():
            raise SarvamError("Sarvam 105B returned an empty response.")
        return content.strip()

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        model: str | None = None,
        max_tokens: int = 1400,
        temperature: float = 0.3,
    ) -> dict[str, Any]:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        last_error: Exception | None = None
        for attempt in range(2):
            content = self.chat(messages, model=model, max_tokens=max_tokens, temperature=temperature)
            try:
                return _extract_json(content)
            except SarvamError as exc:
                last_error = exc
                messages = messages + [
                    {"role": "assistant", "content": content},
                    {"role": "user", "content": "Return only one valid JSON object matching the requested fields. No markdown."},
                ]
        raise SarvamError(str(last_error) if last_error else "Could not parse AI JSON.")

    # ---------- Prism: explicit mood decision ----------
    def prism_mood(self, text: str, criteria: dict[str, str]) -> dict[str, Any]:
        body = {
            "model": "sarvam-prism",
            "state": text,
            "questions": {
                "explicit_mood": {
                    "type": "choice",
                    "instructions": (
                        "Which mood does the speaker explicitly name or clearly state about how they feel right now? "
                        "Choose 'none' when the text only describes events, is too vague, or does not explicitly state a feeling. "
                        "Do not infer a hidden feeling."
                    ),
                    "criteria": criteria,
                }
            },
        }
        data = self._request("POST", "/v2/systemone", json_body=body)
        answer = (data.get("answers") or {}).get("explicit_mood") or {}
        if not answer:
            raise SarvamError("Sarvam Prism returned no mood decision.")
        return answer

    # ---------- Saaras: speech to text ----------
    def transcribe(
        self,
        audio: bytes,
        filename: str,
        content_type: str,
        *,
        language_code: str = "unknown",
        mode: str = "transcribe",
    ) -> dict[str, Any]:
        data = {
            "model": self.settings.sarvam_stt_model,
            "mode": mode,
            "language_code": language_code or "unknown",
        }
        files = {"file": (filename, audio, content_type or "application/octet-stream")}
        return self._request("POST", "/speech-to-text", data=data, files=files)

    # ---------- Sarvam Translate / language detection ----------
    def identify_language(self, text: str) -> dict[str, Any]:
        return self._request("POST", "/text-lid", json_body={"input": text[:1000]})

    def translate(self, text: str, target_language: str, source_language: str = "auto") -> dict[str, Any]:
        if not text.strip():
            raise SarvamError("There is no text to translate.")
        source = source_language or "auto"
        if source == "auto":
            detected = self.identify_language(text)
            source = detected.get("language_code") or "en-IN"
        target = target_language
        model = "mayura:v1" if source in MAYURA_LANGUAGES and target in MAYURA_LANGUAGES else "sarvam-translate:v1"
        limit = 1000 if model == "mayura:v1" else 2000
        translated_parts: list[str] = []
        for chunk in _chunks(text, limit):
            body: dict[str, Any] = {
                "input": chunk,
                "source_language_code": source,
                "target_language_code": target,
                "model": model,
            }
            if model == "mayura:v1":
                body["mode"] = "modern-colloquial"
            else:
                body["mode"] = "formal"
            result = self._request("POST", "/translate", json_body=body)
            translated_parts.append(result.get("translated_text", ""))
        return {
            "translated_text": " ".join(p for p in translated_parts if p).strip(),
            "source_language_code": source,
            "target_language_code": target,
            "model": model,
        }

    # ---------- Bulbul: text to speech ----------
    def dictate_job(self, data: bytes, filename: str, content_type: str, language_code: str = "auto") -> dict[str, Any]:
        """Transcribe a long recording with Sarvam Dictate (up to 1 hour)."""
        created = self._request(
            "POST",
            "/v2/dictate/jobs",
            data={"language_code": language_code or "auto", "mode": "transcribe"},
            files={"file": (filename, data, content_type)},
        )
        job_id = created.get("job_id")
        if not job_id:
            raise SarvamError("Dictate did not return a job id.")
        deadline = time.monotonic() + 900
        while time.monotonic() < deadline:
            job = self._request("GET", f"/v2/dictate/jobs/{job_id}")
            state = job.get("job_state") or job.get("status")
            if state == "Completed":
                result = job.get("result") or {}
                output = result.get("output") if isinstance(result, dict) else None
                text = ""
                if isinstance(output, dict):
                    text = output.get("text") or ""
                if not text and isinstance(result, dict):
                    text = result.get("text") or ""
                return {
                    "job_id": job_id,
                    "transcript": (text or "").strip(),
                    "language_code": (result.get("language_code") if isinstance(result, dict) else None) or language_code,
                }
            if state == "Failed":
                error = job.get("error") or {}
                raise SarvamError(f"Dictate job failed: {error.get('message') or error.get('code') or 'unknown error'}")
            time.sleep(5)
        raise SarvamError("Dictate job timed out.")

    def parse_document(self, data: bytes, filename: str, content_type: str, language: str = "en-IN") -> dict[str, Any]:
        """Parse a PDF/image with Sarvam Document AI and return Markdown text."""
        created = self._request(
            "POST",
            "/doc-ai/v1/job/parse",
            data={"language": language or "en-IN", "output_format": "md"},
            files={"file": (filename, data, content_type)},
        )
        job_id = created.get("job_id")
        if not job_id:
            raise SarvamError("Document AI did not return a job id.")
        deadline = time.monotonic() + 600
        terminal = {"completed", "partially_completed", "failed", "rejected"}
        state = ""
        while time.monotonic() < deadline:
            status = self._request("GET", f"/doc-ai/v1/job/{job_id}/status")
            state = str(status.get("status") or "").lower()
            if state in terminal:
                break
            time.sleep(5)
        if state not in ("completed", "partially_completed"):
            raise SarvamError(f"Document AI job ended with status: {state or 'timeout'}")
        download = self._request("GET", f"/doc-ai/v1/job/{job_id}/download-url")
        url = download.get("url") or download.get("download_url")
        if not url:
            raise SarvamError("Document AI did not return a download URL.")
        with httpx.Client(timeout=self.settings.sarvam_timeout_seconds, follow_redirects=True) as client:
            archive = client.get(url)
            archive.raise_for_status()
            content = archive.content
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                names = [n for n in zf.namelist() if n.lower().endswith((".md", ".markdown", ".txt"))]
                if names:
                    return {"job_id": job_id, "text": "\n\n".join(zf.read(n).decode("utf-8", errors="replace") for n in names).strip(), "status": state}
        except zipfile.BadZipFile:
            pass
        return {"job_id": job_id, "text": content.decode("utf-8", errors="replace").strip(), "status": state}

    def tts(self, text: str, language_code: str, speaker: str | None = None) -> bytes:
        text = text.strip()
        if not text:
            raise SarvamError("There is no text to speak.")
        if language_code not in TTS_LANGUAGES:
            raise SarvamError(
                f"Bulbul text-to-speech supports {', '.join(sorted(TTS_LANGUAGES))}; got {language_code}.",
                400,
            )
        audio_parts: list[bytes] = []
        for chunk in _chunks(text, 2300):
            body = {
                "text": chunk,
                "language_code": language_code,
                "speaker": speaker or self.settings.sarvam_tts_speaker,
                "model": self.settings.sarvam_tts_model,
                "output_audio_codec": "mp3",
            }
            result = self._request("POST", "/text-to-speech", json_body=body)
            audios = result.get("audios") or []
            if not audios:
                raise SarvamError("Bulbul returned no audio.")
            audio_parts.append(base64.b64decode(audios[0]))
        return b"".join(audio_parts)


_client: SarvamClient | None = None


def get_sarvam() -> SarvamClient:
    global _client
    if _client is None:
        _client = SarvamClient()
    return _client

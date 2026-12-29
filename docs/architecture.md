# DOR Architecture

## Overview

DOR is a monorepo with a React/Vite frontend and a FastAPI backend. PostgreSQL is the source of truth; S3-compatible object storage holds media. FFmpeg renders silent memory videos in a separate worker. A scheduler process creates mood reminders, gentle nudges and weekly questions.

```mermaid
flowchart LR
  Browser --> Nginx[nginx / React build]
  Nginx --> API[FastAPI]
  API --> DB[(PostgreSQL)]
  API --> Storage[(S3 or MinIO)]
  API --> Sarvam[Sarvam AI]
  API --> Jobs[(memory_videos queue rows)]
  Worker[Video worker] --> Jobs
  Worker --> Storage
  Worker --> FFmpeg
  Scheduler[Scheduler] --> DB
  Scheduler --> Sarvam
```

## Backend layers

- `app/api` - FastAPI routers and dependencies. Every family-scoped route checks active membership.
- `app/core` - settings, JWT/bcrypt security, timezone windows and rate limiting.
- `app/db` - SQLAlchemy engine/session, declarative base and mood category seed.
- `app/models` - 27 SQLAlchemy models.
- `app/schemas` - Pydantic request validation.
- `app/services` - auth, family, mood, updates, memory, birthday, notification and AI prompt services.
- `app/integrations` - Sarvam client, S3/local storage adapter and FFmpeg video renderer.
- `app/workers` - video worker and scheduler entrypoints.

## Media flow

1. Client uploads to `POST /api/media/upload`.
2. Backend validates MIME type, file readability, dimensions/duration and size.
3. File is stored under a family-scoped key in local storage or S3.
4. Responses use short-lived signed URLs: HMAC-SHA256 for local storage, presigned GET for S3.
5. `GET /api/media/file/{key}` serves local signed files; S3 URLs go directly to object storage.

## Mood flow

1. `GET /api/moods/questions` ensures three questions exist for the user's local date.
2. A text or voice response is sent to `POST /api/moods/interpret`.
3. Prism chooses a mood only if it is explicitly stated; low confidence returns `ambiguous=true`.
4. Sarvam 105B writes one short caption and verifies the proposed label is supported.
5. The user confirms; `POST /api/moods/check-in` writes one row per selected family circle and marks the previous current mood as not current.
6. `GET /api/moods/family/{id}` returns the current mood plus today's shared check-ins. Private history is returned only by `/api/moods/history`.

## Memory video flow

1. `POST /api/ai/generate-memory` creates or updates a `draft` `memory_videos` row and captions.
2. `POST /api/ai/generate-video` changes it to `queued` and schedules the worker.
3. Worker downloads media, renders opening card, media segments and closing card, concatenates to MP4, stores it, and marks `ready`.
4. `POST /api/ai/videos/{id}/approve` sets `approved_at` and notifies the family.
5. Unapproved videos are hidden from other members.

## Background jobs

- `ENABLE_INLINE_JOBS=true` uses FastAPI background tasks for local development.
- Production Compose sets `ENABLE_INLINE_JOBS=false` and runs `python -m app.workers.video_worker`.
- `python -m app.workers.scheduler` runs every `SCHEDULER_INTERVAL_SECONDS` (900 by default).
- Reminder uniqueness is enforced by `(user_id, reminder_date, period)`.

## Security model

- JWT bearer access tokens with `jti`; logout stores a revoked token. The backend enforces a hard 72-hour session cap from `iat`, including for older tokens with a longer `exp`.
- bcrypt password hashes; password reset tokens are stored hashed and expire.
- Every family-specific endpoint requires active membership. Drafts are visible only to the author.
- AI does not publish anything; mood and video publication require explicit user action.
- No passive monitoring, face emotion inference or voice emotion inference.
- Secrets are environment-only; `.env` is gitignored.

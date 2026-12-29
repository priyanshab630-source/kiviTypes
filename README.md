# डोर (DOR)

**Connected by the little things.**

DOR is a private family connection app for sharing ordinary moments, understanding how everyone is feeling, and keeping a family's little memories before they disappear. It is not a messaging app, a public social feed, or a photo album. It is a small, intentional place for a family circle.

A daughter in another city can share her morning mood. Her mother can see it and send a little heart. In the evening, a voice note and two photographs become a quiet 15-30 second silent memory film. Nobody needs a long conversation to feel included in each other's day.

## Live demo and video

- **Live app:** [https://kivitypes.amplify.app](https://kivitypes.amplify.app)
- **Demo video:** [Watch the डोर demo on YouTube](https://www.youtube.com/watch?v=T_tKjFT25bg)

![डोर AI story reel workflow](docs/screenshots/workflow.png)

### Try it in 5 minutes

1. Open the live app and create an account.
2. Create a family circle and invite a second account with the link or join code.
3. Share a mood with a voice note, then confirm it.
4. Share My Day with a photo or video.
5. Open Reel Studio, generate a Storybook reel, add voiceover and dub it.
6. Approve the reel; the second family account can now see it in Family Stories.
7. Save a story/reel and open **My Stories** or **Time Machine**.

## User guide

A walk through the whole app, from signing up to a family watching an approved reel. It takes about 10 minutes with two accounts (use a normal and a private window).

### 1. Create your account

- Open the app and choose **Create account**: email, password (8+ characters) and display name. Or **Sign in** if you already have one.
- Forgot your password? Use **Forgot password** on the login page and follow the reset link.
- On first sign-in you land on onboarding: **create a family circle** (a name and an optional note) or **join one** if someone invited you.

### 2. Set up your family circle

- **Create circle** → you become the circle's admin.
- Open **Family** (sidebar on desktop, bottom bar on mobile). In **Invite someone** leave the email blank or type one, pick a role, then press **Create invitation**.
- Share either the **Invitation link** or the short **Join code** (8 characters such as `MQ9M-CSPC`) with the copy buttons.
- The other person signs in (or registers), opens **Join a circle** on onboarding, pastes the link or types the code, presses **Review invitation**, then **Accept and join**.
- Invitations expire after 7 days. An admin can revoke an invitation, promote a member or remove one; any member can leave the circle.

### 3. Home — Aaj ka mood

- Home shows the family mood row as status circles: a ring in the mood colour, the avatar or initials, the mood emoji, the name and the mood label.
- Tap a circle to see that person's full mood, today's check-ins and their reactions. Send an emoji or a short supportive note.
- Press **Share your mood** to check in yourself.

### 4. Mood check-in — tap, text or voice

- Pick one of the 12 mood cards, **or** type a few words and press **Understand my words**, **or** record a voice note:
  **Record a voice note** → speak → **Stop** → the Saaras transcript appears → edit it if you want → **Approve transcript** → **Understand my words**.
- Sarvam Prism decides whether the mood was clearly stated (otherwise you pick it yourself) and Sarvam 105B writes a one-line caption you can change.
- Press **Confirm and share my mood**. Your family sees it until it expires (18 hours by default) or you set a new one. Older moods stay in your private history (**My mood history**).

### 5. My Day

- Open **My Day** (the centre button in the bottom bar). Add a small title, a few words and a category.
- Attach photos or videos, and record a voice note (approve the transcript so the AI can use it).
- Optional: **Import a letter or diary page** (Sarvam Document AI) to use an old letter as the source text.
- Press **Share with my family** — only published moments appear in Stories.

### 6. Reel Studio — turn a moment into a reel

- After publishing, open the moment and go to **Studio** (or Reel Studio).
- **Generate memory narrative** — Sarvam 105B writes the title, opening and closing lines, narrative and captions from only what you shared.
- **Create memory video** — pick **Photo reel** or **Storybook reel** and wait for the preview.
- **Edit words** and **Save and re-render** if you want changes; then **Approve and share with family**.
- Optional: **Voiceover and dubbing** adds a Bulbul narration and dubs the reel into other Indian languages.
- Until you approve, the reel stays private to you.

### 7. Stories — the family feed

- **Stories** lists published updates and approved reels from your circle.
- On a story you can react, **Translate** it (text-lid + Mayura / Sarvam Translate, original kept beside the translation) and press **Listen** (Bulbul text-to-speech).

### 8. The rest of the app

- **One question** — a weekly Sarvam-generated family question; everyone answers in their own words and language.
- **Time Machine** — the archive of kept moments with filters by member, category, month and year, plus **Monthly recaps**.
- **Birthdays** — upcoming birthdays, an AI wish draft, and family wishes.
- **Notifications** — gentle little hellos and reminders.
- **Settings** — profile picture (**Change profile picture**), display name, preferred language, timezone, birthday, bio, mood reminder windows, and account deletion.

### Quick tips

- Voice notes need microphone permission, and browsers only allow the microphone on `https://` or `http://localhost`.
- Join codes are not case-sensitive; dashes and spaces are ignored.
- If the app says **Sarvam AI is not configured**, set `SARVAM_API_KEY` in `.env` and restart the API.
- If uploaded images do not load, check `PUBLIC_API_URL` in `.env` — it must be the address your browser uses to reach the API.

## Detailed documentation

- [User guide](#user-guide)
- [Architecture](docs/architecture.md)
- [Database schema](docs/database-schema.md)
- [Local development setup](#local-development)
- [AWS free-tier deployment](docs/aws-free-tier-deployment.md)
- [Deployment](docs/deployment.md)

## What is in this repository

- **Backend:** Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL, JWT, S3-compatible storage, FFmpeg, APScheduler.
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, Framer Motion, React Router, Lucide React. Mobile-first and installable-ready.
- **AI:** Sarvam 105B, Token Factory, Prism, Saaras v4, Dictate, Bulbul v3, Translate/Mayura, Language Identification, Document AI and Content Studio.
- **Deployment:** Dockerfiles, Docker Compose with PostgreSQL + MinIO + API + video worker + scheduler + nginx frontend, `.env.example`, health check, CI workflow.

## Features

### 1. Authentication and onboarding
- Register, login, logout, password recovery, profile editing, profile picture upload.
- Preferred language, IANA timezone, optional birthday, bio.
- Create a family circle or join one with an invitation code.

### 2. Family circles and invitations
- Private circles; one person can belong to several circles.
- Invitations require explicit acceptance and expire.
- Admin can invite, revoke, promote, remove; members can leave.
- Every family-specific endpoint checks active membership; cross-circle access returns 403.

### 3. Aaj Ka Mood
- A horizontal mood-status row on the home screen with avatar, mood emoji, label, caption and last update time.
- Tapping a member opens their day: current mood, today's shared check-ins and supportive reactions.
- Three gentle daily check-in windows in each member's timezone: 08:00-10:00, 13:00-15:00, 19:00-21:00.
- Mood response by tap, text or voice note. Voice notes go through Saaras, then Prism decides whether a mood was explicitly stated, then Sarvam 105B writes a short caption. The user always confirms before publishing.
- A new confirmed mood replaces the current one; older moods stay in the private personal history.
- Moods expire after `MOOD_CURRENT_TTL_HOURS` (default 18) so stale moods are not shown as current.
- Family members can react with heart, hug, etc. and send a short supportive note. Notes are visible to the mood owner.
- Private mood history is never exposed to other members.

### 4. My Day
- Share text, multiple photos, short videos and voice notes in one update.
- Save as draft or publish. Only published updates appear in the family feed.
- Voice notes are transcribed by Saaras; the user can edit and approve the transcript before it is used by the memory writer.
- Categories for Time Machine filtering.

### 5. AI memory video
- Sarvam 105B writes a short narrative, opening/closing lines and captions using **only** the supplied text, approved transcript and media metadata.
- FFmpeg builds a silent 1080x1920 MP4 with warm opening/closing cards, subtle Ken Burns motion, captions and soft typography. Text-only moments become beautiful text cards instead of fake photo scenes.
- The video stays private to the author until they explicitly approve it.
- **Storybook reel:** choose `Photo reel` or `Storybook reel` in Reel Studio. Sarvam 105B writes a 3-5 scene plan; DOR draws original hand-painted-style illustrations and FFmpeg animates them into a vertical silent reel. Optional external image/video providers can generate richer scene art and image-to-video clips when configured; otherwise the built-in illustration engine is used. It does not use real-person likenesses.
- Users can edit title, opening/closing lines, narrative and captions, then re-render.
- A background worker handles queued renders; normal API requests are not blocked.

### 6. Family stories feed
- Chronological published updates from the selected family circle.
- Reactions, translate, and "Listen" via Bulbul text-to-speech.

### 7. Someone misses you / little hellos
- Non-intrusive connection reminders: "Maa shared a little moment today. Go see it." or "Priyansha updated their mood. Maybe send them a little hello."
- A gentle nudge after three silent days, with no guilt and no claim that anyone misses anyone unless they said so.

### 8. One question for everyone
- A weekly Sarvam-generated family question. Every member answers in their own words/language. Answers are shown together.

### 9. Family Time Machine and monthly recaps
- Archive of shared moments with filters by member, category, month and year.
- Monthly recap with exact database counts (moments, participating members, photos, voice stories, memory films, celebrations, birthdays) and a Sarvam narrative that is not allowed to change the counts.
- If a month has no moments, the recap says so instead of inventing a story.

### 10. Birthdays and special occasions
- Upcoming birthdays with days remaining and turning age.
- AI birthday wish drafts (grounded, no invented memories), family wishes, birthday note.
- Birthday memories can be revisited through the Time Machine.

### 11. Notifications and settings
- In-app notifications with read/unread state.
- Profile, language, timezone, avatar, reminder toggle and reminder windows.
- Account deletion with a guard against deleting the only admin of a non-empty family circle.

## Sarvam AI integration

| Product | Where it is used | Implementation |
|---|---|---|
| **Sarvam 105B** | Daily mood questions, My Day prompt, mood caption, memory narrative, weekly question, monthly recap, birthday draft | `backend/app/integrations/sarvam.py` (`chat`, `chat_json`), prompts in `backend/app/services/ai_content.py`. The non-reasoning `sarvam-105b-conversations` variant is used for structured JSON calls so the reasoning budget cannot consume the final answer. |
| **Token Factory** | Storybook scene planning | `SARVAM_STORY_MODEL` defaults to `glm5.3-flash`; storybook scene plans call the OpenAI-compatible `POST /v2/chat/completions` through the same Sarvam key. |
| **Dictate** | Long My Day voice notes | Recordings over 28 seconds use a Dictate job (`POST /v2/dictate/jobs`, poll, read clean text) before falling back to Saaras chunks. |
| **Document AI** | Import a letter, diary page or PDF as story source | `POST /doc-ai/v1/job/parse`, poll status, download the Markdown result. UI: My Day -> Import a letter or diary page. |
| **Content Studio** | AI voiceover and dubbing | Bulbul adds narration to the reel; `POST /dubbing/jobs`, upload, start, live-status and export-status dub the narrated reel into Indian languages. UI: Reel Studio -> Voiceover and dubbing. |
| **Sarvam Prism** | Deciding whether a mood is explicitly stated before any caption is written | `POST /v2/systemone` with a `choice` question over the 12 mood categories plus `none`. Low confidence or `none` returns `ambiguous=true` and the user chooses manually. |
| **Saaras v4** | Voice notes for mood and My Day | `POST /speech-to-text` multipart, `mode=transcribe`. Longer clips are split with FFmpeg into <=25 second chunks and joined. |
| **Bulbul** | Listen to stories, memory narratives, birthday messages | `POST /text-to-speech` with `bulbul:v3`, `shubh` speaker, mp3 output. Generated audio is stored as a media asset and served through a signed URL. |
| **Sarvam Translate / Mayura** | Translating updates and captions while retaining the original | `POST /text-lid` for auto source detection, then `POST /translate` (`mayura:v1` for its 11 languages, `sarvam-translate:v1` for the rest). |
| **Language detection** | Auto source language for translation | `POST /text-lid`. |

All calls use the `api-subscription-key` header from `SARVAM_API_KEY`. No key is committed. If the key is missing, AI endpoints return a clear 503 and the non-AI parts of DOR still work. Provider errors are surfaced with the provider status and message; they are never silently replaced by fake AI output. Mood questions and weekly questions have a small curated fallback only so the daily check-in does not disappear when the provider is down, and the response marks `generated_by: "fallback"`.

## AWS free-tier deployment

See [docs/aws-free-tier-deployment.md](docs/aws-free-tier-deployment.md) for the final hackathon deployment path: Amplify frontend + one EC2 free-tier instance with Docker Compose, local storage, Caddy HTTPS, worker and scheduler.

## Architecture

```mermaid
flowchart LR
  subgraph Client
    B[Browser / Mobile PWA]
  end
  subgraph Edge
    N[nginx + React build]
  end
  subgraph API
    F[FastAPI]
    A[Auth + Families]
    M[Moods + Updates]
    AI[AI Orchestration]
    S[Services]
  end
  subgraph Workers
    V[Video worker - FFmpeg]
    SC[Scheduler - mood reminders]
  end
  subgraph Data
    P[(PostgreSQL)]
    O[(S3 / MinIO)]
  end
  subgraph Sarvam
    L[Sarvam 105B]
    PR[Prism]
    SA[Saaras v4]
    BU[Bulbul]
    TR[Translate + LID]
  end
  B --> N --> F
  F --> A --> P
  F --> M --> P
  F --> AI
  AI --> L
  AI --> PR
  AI --> SA
  AI --> BU
  AI --> TR
  F --> O
  V --> P
  V --> O
  SC --> P
  V -->|Sarvam narrative| L
```

### Request and job flow

1. Client uploads media to `POST /api/media/upload`; files are validated and stored in S3/MinIO or local storage. Responses contain short-lived signed URLs.
2. Client creates a daily update. Voice notes are transcribed separately, edited and approved by the user.
3. `POST /api/ai/generate-memory` calls Sarvam 105B for a grounded narrative and captions.
4. `POST /api/ai/generate-video` queues a `memory_videos` row. With `ENABLE_INLINE_JOBS=true` a FastAPI background task renders it; in production the `video-worker` process claims queued rows. The API returns immediately.
5. Worker downloads media, renders with FFmpeg, stores the MP4, and marks the video ready. The author previews/edits and calls `POST /api/ai/videos/{id}/approve`.
6. Only an approved video is visible to other family members in the feed.
7. The scheduler process runs every 15 minutes by default, respects each user's timezone and reminder windows, sends at most one reminder per user/period/day, and creates gentle nudges without guilt.

## Database schema

27 tables, created by Alembic (`backend/alembic/versions/9d17631b1f7e_initial_dor_schema.py`).

Core:
- `users`, `user_profiles`, `revoked_tokens`, `password_reset_tokens`, `activity_logs`
- `family_circles`, `family_members`, `family_invitations`
- `media_assets`

Mood:
- `mood_categories` (12 seeded moods), `mood_checkins`, `mood_reactions`, `mood_reminders`
- `mood_checkins` stores user, family circle, category, original response, caption, period, local date, current flag, visibility, confirmation, expiry, timestamps and soft delete.

Memories:
- `daily_updates`, `update_media`, `voice_transcripts`
- `memory_videos`, `memory_captions`, `monthly_memories`
- `translations`

Family experiences:
- `family_questions`, `family_answers`
- `reactions`
- `notifications`
- `birthdays`, `birthday_wishes`

Important constraints:
- Unique family membership `(family_circle_id, user_id)`.
- Unique invitation code; invitations carry `expires_at`, `accepted_at`, `revoked_at`.
- Unique mood reminder slot `(user_id, reminder_date, period)` prevents duplicate reminders.
- Mood period check constraint.
- Unique reaction `(user_id, target_type, target_id, emoji)` and mood reaction `(mood_checkin_id, user_id, emoji)`.
- Unique weekly question per family/week and one answer per user/question.
- Cascade deletes for user-owned data; foreign keys and indexes on family-scoped lookups.

## Repository layout

```
backend/
  app/
    api/            FastAPI routers and dependencies
    core/           config, JWT/bcrypt security, timezone windows, rate limiting
    db/             SQLAlchemy session, base, mood seed
    integrations/   Sarvam client, S3/local storage, FFmpeg video renderer
    models/         SQLAlchemy models
    schemas/        Pydantic request schemas
    services/       auth, family, mood, updates, memory, birthday, notification, AI prompts
    workers/        video_worker, scheduler
    utils/          media probing and validation
  alembic/          migrations
  tests/            real Sarvam end-to-end journey test
frontend/
  src/
    components/     Layout, UpdateCard, shared UI
    context/        AuthContext
    lib/            API client, recorder hook
    pages/          public, dashboard, share/studio, family, account pages
deploy/             Dockerfiles, nginx config
docker-compose.yml
.env.example
```

## Local development

### Prerequisites
- Python 3.12+
- Node 20+
- PostgreSQL 15+ (local, Docker, or a managed database)
- FFmpeg with libx264 and AAC; fonts for Indian scripts (`fonts-noto-core`, `fonts-dejavu-core`)
- A Sarvam AI API key from https://dashboard.sarvam.ai

### 1. Environment
```bash
cp .env.example .env
# Edit .env:
# - DATABASE_URL
# - SECRET_KEY (long random string)
# - SARVAM_API_KEY
# - PUBLIC_API_URL, FRONTEND_URL, CORS_ORIGINS
```

Never commit `.env` or a real key.

### 2. Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Health: `GET http://localhost:8000/health` -> `{"status":"ok","database":"ok","sarvam_configured":true,...}`.
Interactive API docs: http://localhost:8000/docs

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```
Vite proxies `/api` to `http://localhost:8000` in development. Open http://localhost:5173.

### 4. Workers (optional in local dev)
With `ENABLE_INLINE_JOBS=true`, video generation runs as a background task inside the API process. For production or heavier use, set `ENABLE_INLINE_JOBS=false` and run:
```bash
cd backend
python -m app.workers.video_worker
python -m app.workers.scheduler
```
For a single-process dev setup, `ENABLE_SCHEDULER=true` starts APScheduler inside FastAPI.

## Tests

The journey test uses **real Sarvam APIs** and a real PostgreSQL database. It is not a mocked UI test.

```bash
cd backend
export SARVAM_API_KEY=...            # your key, never commit it
export DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/dor_test
alembic upgrade head
pytest -q
```

The test covers:
- register A/B/C, create circle, invite, explicit accept, cross-family 403, expired invitation 410;
- three AI mood questions, real Bulbul voice note, Saaras transcript, transcript approval, Prism explicit mood + caption, confirmation, second mood update replacing current, history, reaction note, deletion;
- My Day with two photos + voice note, feed access, reaction;
- Sarvam narrative, FFmpeg silent video, unapproved video hidden from family, approval, family can watch;
- weekly question + answer, monthly recap exact stats, birthday draft + wish, translation, Bulbul audio, notifications, multiple circles, unsupported media rejection.

The sandbox run passed in ~18 seconds with the live key. Frontend production build (`tsc -b && vite build`) passed.

Additional test ideas in `tests/`: provider failure, video failure (worker sets status `failed` and leaves a readable error), timezone boundary around reminder windows, and rate limiting. These are intentionally small and can be added without changing production code.

## API overview

Full interactive reference: `/docs` and `/redoc`.

### Auth
- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`
- `POST /api/auth/forgot-password`, `POST /api/auth/reset-password`
- `GET/PUT/DELETE /api/users/me`

### Families
- `POST/GET /api/families`, `GET/PATCH /api/families/{id}`
- `POST /api/families/{id}/invite`, `GET /api/families/{id}/invitations`, `DELETE /api/families/{id}/invitations/{invitation_id}`
- `GET /api/invitations/{code}`, `POST /api/invitations/{code}/accept`
- `GET /api/families/{id}/members`, `PATCH /api/families/{id}/members/{member_id}`, `POST /api/families/{id}/leave`

### Mood
- `GET /api/moods/categories`, `GET /api/moods/current`, `GET /api/moods/family/{family_id}`
- `GET /api/moods/questions`, `POST /api/moods/interpret`, `POST /api/moods/check-in`
- `PUT/DELETE /api/moods/{id}`, `GET /api/moods/history`, `POST /api/moods/{id}/react`

### Daily updates and media
- `POST/GET /api/updates`, `GET/PUT/DELETE /api/updates/{id}`, `POST /api/updates/{id}/publish`, `POST /api/updates/{id}/react`
- `POST /api/media/upload`, `GET/DELETE /api/media/{id}`, `GET /api/media/file/{key}` (signed local URL)

### AI
- `POST /api/ai/transcribe`, `PUT /api/ai/transcripts/{id}`
- `POST /api/ai/translate`, `GET /api/ai/daily-question`
- `POST /api/ai/generate-memory`, `POST /api/ai/generate-video`, `GET /api/ai/video-status/{id}`
- `PUT /api/ai/videos/{id}`, `POST /api/ai/videos/{id}/approve`, `POST /api/ai/speak`

### Family experiences
- `GET /api/questions`, `POST /api/questions/{id}/answer`
- `GET /api/memories`, `GET /api/memories/monthly`, `GET /api/memories/{id}`
- `GET /api/birthdays`, `PUT /api/birthdays/{family_id}`, `POST /api/birthdays/{id}/wish`, `POST /api/birthdays/{id}/draft`
- `GET /api/notifications`, `PUT /api/notifications/{id}/read`, `POST /api/notifications/read-all`

## Deployment

### Docker Compose (recommended starting point)
1. Copy `.env.example` to `.env` and set at least:
   - `SECRET_KEY` (long random)
   - `SARVAM_API_KEY`
   - `POSTGRES_PASSWORD`
   - `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` (MinIO root credentials)
   - `PUBLIC_API_URL`, `FRONTEND_URL`, `CORS_ORIGINS` (your public URL, e.g. `https://dor.example.com`)
2. Build and start:
```bash
docker compose up --build -d
```
3. Open `http://localhost:8080` (or your reverse-proxied HTTPS domain).
4. Check:
```bash
curl http://localhost:8080/health
docker compose logs -f backend video-worker scheduler
```
Compose starts:
- `db` PostgreSQL 16 with persistent volume
- `minio` S3-compatible object storage with console on :9001
- `backend` runs `alembic upgrade head` then Uvicorn on :8000
- `video-worker` polls queued memory videos
- `scheduler` runs mood reminders, gentle nudges and weekly questions
- `frontend` nginx serving the React build and proxying `/api` and `/health`

### Public hosting checklist (manual steps not done here)
This repository is **not deployed to a public URL** by the build environment. To go live:
- Provision PostgreSQL (managed or Compose) and set `DATABASE_URL`.
- Provision S3/R2/MinIO and set `S3_*`; set `STORAGE_BACKEND=s3`.
- Set `SECRET_KEY`, `SARVAM_API_KEY`, SMTP settings and public URLs in the hosting secret manager.
- Run `alembic upgrade head` as a release command.
- Run API and `video_worker` and `scheduler` as separate processes (the Compose file does this).
- Put HTTPS in front (Caddy/Cloudflare/ALB/nginx). Update `PUBLIC_API_URL`, `FRONTEND_URL`, `CORS_ORIGINS` to HTTPS URLs.
- Set `RESET_TOKEN_ECHO=false`, `DEBUG=false`, `ENVIRONMENT=production`.
- Configure SMTP for password reset emails; otherwise the forgot-password endpoint only prepares a token and cannot deliver it.
- Set up database backups and object storage lifecycle/backup.
- If you run multiple API replicas, move rate limiting to Redis or the edge proxy (the in-process limiter is per instance).
- Test `/health`, register, invite, mood, voice transcription, video generation and approval from a real phone.

### Production notes
- **Secrets:** only via environment variables. `.env` is gitignored. No key is embedded in the frontend or repository.
- **Signed media:** local backend uses HMAC-SHA256 signed URLs with expiry; S3 uses presigned GET URLs.
- **CORS:** restrict to the real frontend origin.
- **Rate limits:** auth endpoints 30/min, other API 240/min per client by default; adjust in env.
- **Content deletion:** update delete cascades media links, captions, videos and transcripts; account deletion removes stored assets and cascades user data. S3 lifecycle rules are recommended for orphan cleanup.
- **Privacy:** mood history is personal; family mood row shows only confirmed current moods and today's shared check-ins. AI never diagnoses or infers hidden feelings. No passive monitoring or face/voice emotion analysis exists.

## Demo script (5 minutes)

1. Register as "Priyansha", create family circle "Our little world".
2. Go to Family -> invite "Maa" by email, copy the link. Register "Maa" in a private window and accept the link.
3. As Priyansha, open Aaj Ka Mood, tap "Record a voice note" and say: "Main aaj bahut khush hoon kyunki meri beti ne phone kiya." Stop. Review the Saaras transcript, approve it, press "Understand my words". Confirm the suggested mood and caption.
4. As Maa, open Home. Priyansha's mood card shows the current mood. Tap it, send a heart and a short note.
5. As Priyansha, open My Day. Add two photos, record a voice note, approve its transcript, add a few words, publish. In the Memory Studio press "Generate memory narrative", then "Create memory video". Wait for the preview, optionally edit the words, approve.
6. As Maa, open Stories. The approved film is visible. React. Try Translate and Listen.
7. Open One question, answer this week's question. Open Time Machine, filter by Priyansha. Open Monthly recaps. Open Birthdays, add a birthday, generate an AI draft and add a wish.
8. Open Notifications and Settings. Try changing language, timezone and reminder windows.

## Screenshots

See `docs/screenshots/` after running the app. The UI is intentionally mobile-first: warm ivory, muted terracotta, soft peach, deep brown type, rounded cards and gentle motion.

## Security and privacy decisions

- JWT access tokens with `jti`; logout revokes the token server-side. Sessions are capped at 72 hours from sign-in; there is no refresh path that extends the deadline.
- bcrypt password hashing; 8-72 character passwords.
- Every family-specific query is scoped by an active membership check, not just by a hidden UI.
- Invitations are random, expiring, optionally email-bound, single-purpose and revocable.
- Uploads validate MIME type, actual file readability, size and duration; unsupported files return 422.
- AI prompts are grounded: memory narrative, captions, monthly recap and birthday drafts are explicitly forbidden from inventing facts. Counts are computed from the database before the LLM sees them.
- Mood publication requires confirmation. AI interpretation never publishes by itself.
- No mental-health diagnosis. No emotion inference from photos, voice tone or passive activity.
- User can delete an update, a mood, media or the whole account.

## Future goals

### User-narrated story reels

Today a memory reel is silent: text cards, illustrations or photos cut together by FFmpeg. The goal is a reel the user narrates themselves — they record a voice note, and the reel in the **Stories** section is rendered with their own voice as the soundtrack, over a cinematic 9:16 scene with the caption text overlaid.

Example of the target output — a vertical 9:16 clip (720×1280, about 7 seconds) with an overlaid line and the user's narration audio:

[![Example of a user-narrated reel](docs/screenshots/narrated-reel-goal.jpg)](docs/screenshots/narrated-reel-goal.mp4)

[Watch the example reel (mp4)](docs/screenshots/narrated-reel-goal.mp4)

What it needs:

- Store the user's narration (the approved voice note) as the reel's audio track instead of rendering a silent video.
- Sarvam 105B writes the caption line from the approved words; Saaras v4 transcribes the narration; Bulbul can read it aloud for family members who prefer to listen.
- The scene backdrop can come from the existing storybook illustration engine or an optional external image/video provider.
- The same privacy rule as today: the reel stays private until the user approves it.

### Smaller goals

- Hindi and other Indian-language UI labels across the app, not only in the AI content.
- A real-time voice conversation mode (Saaras v4 in, Sarvam 105B in the middle, Bulbul out).
- Shared family albums and a yearly "year in little moments" recap.
- Web push notifications for the gentle hellos.
- End-to-end encrypted media for the private family circle.
- Offline drafts for My Day on mobile.

## Future roadmap

- **डोर mobile / Android app:** bring the family circle, My Day, mood check-ins, reels and notifications to a native Android app with offline-friendly media capture and push notifications.
- **Complete mobile and email authentication:** add verified mobile-number OTP, email verification, secure account recovery and optional two-factor authentication.
- **Family video calls and calling:** add consent-based one-to-one and family-group video/voice calls with missed-call notifications, privacy controls and low-bandwidth fallback.
- **Deeper Sarvam Voice Agents / Cowork workflows:** optional voice check-in calls and assistant workflows that help families capture and revisit moments.

## Known limitations and sensible next steps

- Password reset email needs SMTP credentials in production; without them, the token is only returned in debug mode.
- Long voice notes use Sarvam Dictate jobs first; Saaras chunking remains a fallback. Very long recordings still depend on the provider limits (Dictate supports up to 1 hour).
- The in-process rate limiter and APScheduler are suitable for a single API instance. Use Redis/edge limiting and a dedicated scheduler for multi-replica production.
- Video rendering is CPU-bound and runs in a worker; for a large family base use a queue (Celery/Arq/SQS) and horizontal workers.
- S3 orphan cleanup is not automatic; add lifecycle rules or a periodic cleanup job.
- Screenshots in the repository are optional; generate them from your own seeded local instance and do not commit private family media.

## License

MIT. See `LICENSE`.

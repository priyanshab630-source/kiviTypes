# DOR Deployment Guide

## What is configured in this repository

- `docker-compose.yml` starts PostgreSQL 16, MinIO, FastAPI, video worker, scheduler and an nginx-served React build.
- `backend/Dockerfile` installs FFmpeg, DejaVu and Noto fonts, runs as a non-root user and exposes a health check.
- `frontend/Dockerfile` builds the Vite app and serves it with nginx, proxying `/api` and `/health` to the backend.
- `.github/workflows/ci.yml` runs backend migration + real Sarvam journey test and the frontend production build.
- `.env.example` documents every required variable. No real secret is committed.

## Local Docker deployment

1. `cp .env.example .env`
2. Set:
   - `SECRET_KEY`
   - `SARVAM_API_KEY`
   - `POSTGRES_PASSWORD`
   - `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`
   - `PUBLIC_API_URL`, `FRONTEND_URL`, `CORS_ORIGINS`
   - `S3_PUBLIC_ENDPOINT_URL`: browser-reachable media URL. Local Compose default is `http://localhost:9000`. For a VPS use a media subdomain such as `https://media.example.com` proxied to MinIO port 9000.
3. `docker compose up --build -d`
4. Open `http://localhost:8080`.
5. Verify `curl http://localhost:8080/health` and run the demo script from the root README.

## Public hosting checklist

The build environment has no hosting-provider credentials. Public deployment remains a manual step.

### Database
- Create a managed PostgreSQL database (or run the Compose `db` service on a VM).
- Set `DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/DB`.
- Run `alembic upgrade head` as a release command.

### Object storage
- Create an S3 bucket or Cloudflare R2/MinIO bucket.
- Set `STORAGE_BACKEND=s3`, `S3_ENDPOINT_URL`, `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`.
- The backend creates the bucket if it does not exist when the credentials allow it.
- Add lifecycle/backup rules for user media.

### Backend
- Run `uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers` behind HTTPS.
- Set `ENABLE_INLINE_JOBS=false`, `ENABLE_SCHEDULER=false`.
- Run `python -m app.workers.video_worker` and `python -m app.workers.scheduler` as separate processes.
- Set `PUBLIC_API_URL=https://api.example.com`, `FRONTEND_URL=https://dor.example.com`, `CORS_ORIGINS=https://dor.example.com`.

### Frontend
- Build with `VITE_API_URL=` (empty) if nginx proxies `/api`; otherwise set it to the backend HTTPS origin.
- Host `frontend/dist` on nginx, Vercel, Netlify or Cloudflare Pages. SPA fallback to `index.html` is required.

### Secrets and security
- Store secrets in the hosting provider's secret manager, never in Git.
- Set `DEBUG=false`, `ENVIRONMENT=production`, `RESET_TOKEN_ECHO=false`.
- Configure SMTP for password reset delivery.
- Put HTTPS in front of API and frontend.
- If using multiple API replicas, replace the in-process rate limiter with Redis or edge limiting.

## GitHub Actions

- `backend` job: PostgreSQL service, Alembic migration, real Sarvam journey test. Requires repository secret `SARVAM_API_KEY`.
- `frontend` job: `npm ci && npm run build`.
- No deployment workflow is enabled because no hosting provider credentials/secrets are available.

## Verification after deployment

1. `GET /health` returns `status: ok`, `database: ok`, `sarvam_configured: true`.
2. Register, login, create circle, invite, accept.
3. Share a mood via text and voice; confirm it; see it in the family row.
4. Share a My Day update with media; generate narrative and video; approve it.
5. View the approved video from the second family account.
6. Check weekly question, monthly recap, birthday, translation and Bulbul audio.
7. Check browser console and backend logs for errors.

## Optional storybook image/video providers

The built-in storybook reel works without any image or video API. For richer AI-generated scenes, configure:

```env
IMAGE_API_BASE_URL=https://api.openai.com/v1
IMAGE_API_KEY=...
IMAGE_MODEL=...
IMAGE_SIZE=1024x1536
REPLICATE_API_TOKEN=...
REPLICATE_VIDEO_VERSION=...
REPLICATE_VIDEO_IMAGE_KEY=image
REPLICATE_VIDEO_PROMPT_KEY=prompt
REPLICATE_VIDEO_EXTRA_INPUT_JSON=
```

The image endpoint must be OpenAI-compatible (`POST /images/generations`). The video provider uses the Replicate predictions API with the exact model version you have access to. If either provider fails, the worker logs the error and falls back to the built-in illustration/FFmpeg animation. Check `GET /health` for `image_provider_configured` and `video_provider_configured`.

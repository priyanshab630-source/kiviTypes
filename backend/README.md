# DOR Backend

FastAPI + PostgreSQL backend for DOR. See the root [README](../README.md) for product overview and demo steps.

## Local setup

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgresql+psycopg://dor:dor@localhost:5432/dor
export SARVAM_API_KEY=your-key
export SECRET_KEY=a-long-random-string
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

## Workers

```bash
python -m app.workers.video_worker
python -m app.workers.scheduler
```

## Tests

```bash
export DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/dor_test
export SARVAM_API_KEY=your-key
alembic upgrade head
pytest -q
```

The journey test calls real Sarvam APIs and renders a real FFmpeg memory video.

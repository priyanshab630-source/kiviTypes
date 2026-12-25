.PHONY: install migrate backend frontend worker scheduler test build up down

install:
	python3 -m pip install -r backend/requirements.txt
	cd frontend && npm install

migrate:
	cd backend && alembic upgrade head

backend:
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

frontend:
	cd frontend && npm run dev

worker:
	cd backend && python -m app.workers.video_worker

scheduler:
	cd backend && python -m app.workers.scheduler

test:
	cd backend && pytest -q

build:
	cd frontend && npm run build

up:
	docker compose up --build

down:
	docker compose down

from fastapi import APIRouter

from app.api import ai, auth, birthdays, families, media, memories, moods, notifications, questions, updates, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(families.router)
api_router.include_router(media.router)
api_router.include_router(moods.router)
api_router.include_router(updates.router)
api_router.include_router(ai.router)
api_router.include_router(questions.router)
api_router.include_router(memories.router)
api_router.include_router(birthdays.router)
api_router.include_router(notifications.router)

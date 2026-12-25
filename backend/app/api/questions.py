from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_profile
from app.core.time_utils import week_start_for
from app.db.session import get_db
from app.models.models import FamilyAnswer, FamilyCircle, FamilyMember, FamilyQuestion, User
from app.schemas.schemas import AnswerIn
from app.services.ai_content import generate_weekly_question
from app.services.presenters import question_out

router = APIRouter(prefix="/api/questions", tags=["questions"])


def _require_member(db: Session, family_id: str, user_id: str) -> None:
    member = db.scalar(
        select(FamilyMember).where(
            FamilyMember.family_circle_id == family_id,
            FamilyMember.user_id == user_id,
            FamilyMember.status == "active",
        )
    )
    if member is None:
        raise HTTPException(status_code=403, detail="You are not a member of this family circle.")


@router.get("")
def get_question(family_id: str = Query(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _require_member(db, family_id, user.id)
    family = db.get(FamilyCircle, family_id)
    if family is None:
        raise HTTPException(status_code=404, detail="Family circle not found.")
    week_start = week_start_for()
    question = db.scalar(
        select(FamilyQuestion).where(
            FamilyQuestion.family_circle_id == family_id, FamilyQuestion.week_start == week_start
        )
    )
    if question is None:
        profile = get_profile(db, user.id)
        recent = db.scalars(
            select(FamilyQuestion.question_text)
            .where(FamilyQuestion.family_circle_id == family_id)
            .order_by(FamilyQuestion.week_start.desc())
            .limit(4)
        ).all()
        text, generated_by = generate_weekly_question(family.name, list(recent), profile.preferred_language)
        question = FamilyQuestion(
            family_circle_id=family_id,
            question_text=text,
            week_start=week_start,
            generated_by=generated_by,
        )
        db.add(question)
        db.commit()
        db.refresh(question)
    return question_out(db, question, user.id)


@router.post("/{question_id}/answer")
def answer(question_id: str, payload: AnswerIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    question = db.get(FamilyQuestion, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found.")
    _require_member(db, question.family_circle_id, user.id)
    profile = get_profile(db, user.id)
    existing = db.scalar(
        select(FamilyAnswer).where(FamilyAnswer.question_id == question.id, FamilyAnswer.user_id == user.id)
    )
    if existing:
        existing.answer_text = payload.text.strip()
        existing.language_code = payload.language_code or profile.preferred_language
    else:
        db.add(
            FamilyAnswer(
                question_id=question.id,
                user_id=user.id,
                answer_text=payload.text.strip(),
                language_code=payload.language_code or profile.preferred_language,
            )
        )
    db.commit()
    return question_out(db, question, user.id)

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Period = Literal["morning", "afternoon", "evening", "manual"]
Category = Literal["everyday", "family", "food", "travel", "work", "college", "celebration", "birthday", "festival", "other"]
REACTION_EMOJIS = {"❤️", "🤗", "🫂", "🌸", "😊", "🥰", "🙏", "✨"}
MOOD_EMOJIS = {"❤️", "🤗", "🫂", "🌸", "😊"}


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    display_name: str = Field(min_length=1, max_length=80)
    preferred_language: str | None = Field(default=None, max_length=10)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(min_length=8, max_length=72)


class ProfileUpdateIn(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    preferred_language: str | None = Field(default=None, max_length=10)
    timezone: str | None = Field(default=None, max_length=64)
    birthday: date | None = None
    bio: str | None = Field(default=None, max_length=280)
    avatar_asset_id: str | None = None
    mood_reminders_enabled: bool | None = None
    reminder_periods: list[Literal["morning", "afternoon", "evening"]] | None = None
    onboarded: bool | None = None


class FamilyCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=240)


class FamilyUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=240)


class InviteIn(BaseModel):
    email: EmailStr | None = None
    role: Literal["member", "admin"] = "member"
    expires_hours: int = Field(default=168, ge=1, le=720)


class UpdateMediaIn(BaseModel):
    asset_id: str
    caption: str | None = Field(default=None, max_length=280)


class UpdateCreateIn(BaseModel):
    family_id: str
    title: str | None = Field(default=None, max_length=140)
    text: str | None = Field(default=None, max_length=5000)
    update_date: date | None = None
    category: Category = "everyday"
    media: list[UpdateMediaIn] = Field(default_factory=list, max_length=12)
    ai_question: str | None = Field(default=None, max_length=500)
    publish: bool = False

    @field_validator("text")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return value.strip() if value else value


class UpdateUpdateIn(BaseModel):
    title: str | None = Field(default=None, max_length=140)
    text: str | None = Field(default=None, max_length=5000)
    update_date: date | None = None
    category: Category | None = None
    media: list[UpdateMediaIn] | None = Field(default=None, max_length=12)


class ReactionIn(BaseModel):
    emoji: str

    @field_validator("emoji")
    @classmethod
    def valid_emoji(cls, value: str) -> str:
        if value not in REACTION_EMOJIS:
            raise ValueError("Unsupported reaction.")
        return value


class MoodInterpretIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    family_id: str
    period: Period = "manual"


class MoodCheckinIn(BaseModel):
    family_ids: list[str] = Field(min_length=1, max_length=20)
    mood_code: str = Field(min_length=1, max_length=30)
    original_response: str | None = Field(default=None, max_length=4000)
    caption: str | None = Field(default=None, max_length=280)
    period: Period = "manual"
    checkin_date: date | None = None


class MoodUpdateIn(BaseModel):
    mood_code: str | None = Field(default=None, max_length=30)
    original_response: str | None = Field(default=None, max_length=4000)
    caption: str | None = Field(default=None, max_length=280)


class MoodReactIn(BaseModel):
    emoji: str
    message: str | None = Field(default=None, max_length=280)

    @field_validator("emoji")
    @classmethod
    def valid_emoji(cls, value: str) -> str:
        if value not in MOOD_EMOJIS:
            raise ValueError("Unsupported mood reaction.")
        return value


class TranslateIn(BaseModel):
    text: str = Field(min_length=1, max_length=6000)
    target_language: str = Field(min_length=2, max_length=10)
    source_language: str = "auto"
    source_type: str | None = Field(default=None, max_length=30)
    source_id: str | None = Field(default=None, max_length=36)


class MemoryGenerateIn(BaseModel):
    update_id: str
    reel_style: Literal["photo", "storybook"] = "photo"
    voiceover: bool = False


class VideoGenerateIn(BaseModel):
    update_id: str
    reel_style: Literal["photo", "storybook"] = "photo"
    voiceover: bool = False


class VideoCaptionsIn(BaseModel):
    reel_style: Literal["photo", "storybook"] | None = None
    voiceover: bool | None = None


class VoiceoverIn(BaseModel):
    language_code: str | None = Field(default=None, max_length=10)


class DubIn(BaseModel):
    target_languages: list[str] = Field(min_length=1, max_length=6)
    title: str | None = Field(default=None, max_length=140)
    opening_text: str | None = Field(default=None, max_length=280)
    closing_text: str | None = Field(default=None, max_length=280)
    narrative: str | None = Field(default=None, max_length=2000)
    captions: list[str] = Field(default_factory=list, max_length=12)


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=6000)
    language_code: str = Field(min_length=2, max_length=10)
    source_type: str | None = Field(default=None, max_length=30)
    source_id: str | None = Field(default=None, max_length=36)


class AnswerIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    language_code: str | None = Field(default=None, max_length=10)


class TranscriptUpdateIn(BaseModel):
    transcript: str | None = Field(default=None, max_length=5000)
    approve: bool = True


class BirthdayUpsertIn(BaseModel):
    user_id: str | None = None
    birthday: date
    note: str | None = Field(default=None, max_length=280)


class BirthdayWishIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


class BirthdayDraftIn(BaseModel):
    tone: Literal["warm", "playful", "short"] = "warm"


class FamilyMemberUpdateIn(BaseModel):
    role: Literal["admin", "member"] | None = None
    status: Literal["active", "removed"] | None = None


class TranslateOut(BaseModel):
    model_config = ConfigDict(extra="allow")

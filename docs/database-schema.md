# DOR Database Schema

PostgreSQL is used in development, tests and production. Alembic migration: `backend/alembic/versions/9d17631b1f7e_initial_dor_schema.py`.

## Tables (27)

### Identity and access

| Table | Purpose | Key fields |
|---|---|---|
| `users` | Account | id, email unique, password_hash, is_active, deleted_at |
| `user_profiles` | Profile and preferences | user_id PK/FK, display_name, preferred_language, timezone, birthday, avatar_asset_id, mood_reminders_enabled, reminder_periods, onboarded_at |
| `revoked_tokens` | Logout invalidation | jti PK, user_id, expires_at |
| `password_reset_tokens` | Password recovery | id, user_id, token_hash unique, expires_at, used_at |
| `activity_logs` | Audit trail | user_id, family_circle_id, action, entity, metadata_json |

### Family circles

| Table | Purpose | Key fields |
|---|---|---|
| `family_circles` | Private family circle | id, name, description, created_by_id |
| `family_members` | Membership and role | id, family_circle_id, user_id, role, status, joined_at; unique family/user |
| `family_invitations` | Expiring invitations | id, family_circle_id, invited_by_id, code unique, invited_email, role, expires_at, accepted_at, accepted_by_id, revoked_at |

### Media and daily moments

| Table | Purpose | Key fields |
|---|---|---|
| `media_assets` | Uploaded/generated media | id, user_id, family_circle_id, kind, content_type, size_bytes, storage_backend, storage_key, width, height, duration_seconds, is_generated |
| `daily_updates` | My Day entry | id, user_id, family_circle_id, title, text_content, update_date, category, status, memory_narrative, published_at |
| `update_media` | Ordered media links | update_id, media_asset_id, position, caption; unique update/position |
| `voice_transcripts` | Speech transcript and approval | media_asset_id, update_id, user_id, transcript, edited_transcript, language_code, status |
| `memory_videos` | Render job and output | update_id, family_circle_id, user_id, status, storage_key, duration_seconds, title, narrative, opening_text, closing_text, error_message, approved_at |
| `memory_captions` | Ordered captions | update_id, memory_video_id, position, text |
| `memory_scenes` | Storybook scene plan | memory_video_id, position, visual_description, caption, duration_seconds, image_asset_id |
| `dubbing_jobs` | Content Studio dubbing jobs | memory_video_id, user_id, provider_job_id, status, progress, target_languages, exports |
| `translations` | Translation history | user_id, source_type, source_id, source_language_code, target_language_code, original_text, translated_text, model |
| `monthly_memories` | Monthly recap cache | family_circle_id, year, month, title, summary_text, stats JSON, generated_by; unique family/year/month |

### Mood

| Table | Purpose | Key fields |
|---|---|---|
| `mood_categories` | 12 seeded moods | code unique, label, label_hi, emoji, color, sort_order |
| `mood_checkins` | Confirmed check-in | user_id, family_circle_id, mood_category_id, original_response, caption, period, checkin_date, is_current, visibility, confirmed, expires_at, deleted_at |
| `mood_reactions` | Supportive reaction | mood_checkin_id, user_id, emoji, message; unique checkin/user/emoji |
| `mood_reminders` | Daily question and delivery | user_id, reminder_date, period, question_text, generated_by, scheduled_for, sent_at, answered_at; unique user/date/period |

### Family experiences

| Table | Purpose | Key fields |
|---|---|---|
| `family_questions` | Weekly question | family_circle_id, question_text, week_start, generated_by; unique family/week |
| `family_answers` | Member answer | question_id, user_id, answer_text, language_code; unique question/user |
| `reactions` | Reactions to updates | user_id, target_type, target_id, emoji; unique user/target/emoji |
| `notifications` | In-app little hellos | user_id, family_circle_id, kind, title, body, action_url, is_read, read_at |
| `birthdays` | Family birthday record | family_circle_id, user_id, birthday, note; unique family/user |
| `birthday_wishes` | Wishes from members | birthday_id, user_id, message; unique birthday/user |

## Important indexes and constraints

- Indexes on family-scoped lookup columns: `family_circle_id`, `user_id`, `update_id`, `mood_checkin_id`, `status`.
- `mood_checkins` index `(family_circle_id, is_current, expires_at)` supports the family mood row.
- `mood_checkins.period` check constraint: `morning`, `afternoon`, `evening`, `manual`.
- `mood_reminders` unique slot prevents duplicate reminders.
- `notifications` index `(user_id, is_read)`.
- Foreign keys use cascade where the child cannot exist without the parent; media links cascade on update deletion; user deletion cascades owned rows.
- Current mood expiry is enforced in queries with `expires_at > now()`; stale moods are never returned as current.

## Migration workflow

```bash
cd backend
alembic upgrade head
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

The test suite runs `alembic upgrade head` against a dedicated `dor_test` database before tests.

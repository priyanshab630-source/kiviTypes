from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.config import get_settings

settings = get_settings()

PERIOD_LABELS = {
    "morning": "Morning",
    "afternoon": "Afternoon",
    "evening": "Evening",
    "manual": "Anytime",
}

DEFAULT_WINDOWS = {
    "morning": (time(8, 0), time(10, 0)),
    "afternoon": (time(13, 0), time(15, 0)),
    "evening": (time(19, 0), time(21, 0)),
}


def get_zone(tz_name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name or "Asia/Kolkata")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("Asia/Kolkata")


def local_now(tz_name: str | None) -> datetime:
    return datetime.now(timezone.utc).astimezone(get_zone(tz_name))


def to_local(dt: datetime, tz_name: str | None) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(get_zone(tz_name))


def parse_windows(raw: str | None = None) -> dict[str, tuple[time, time]]:
    raw = raw or settings.mood_reminder_windows
    result: dict[str, tuple[time, time]] = {}
    periods = ["morning", "afternoon", "evening"]
    for index, chunk in enumerate(raw.split(",")):
        if index >= len(periods):
            break
        try:
            start_s, end_s = chunk.strip().split("-")
            sh, sm = [int(x) for x in start_s.split(":")]
            eh, em = [int(x) for x in end_s.split(":")]
            result[periods[index]] = (time(sh, sm), time(eh, em))
        except (ValueError, IndexError):
            continue
    return result or DEFAULT_WINDOWS


def current_period(tz_name: str | None, at: datetime | None = None) -> str | None:
    local = to_local(at, tz_name) if at else local_now(tz_name)
    now_t = local.time().replace(tzinfo=None)
    for period, (start, end) in parse_windows().items():
        if start <= now_t < end:
            return period
    return None


def window_for(period: str, local_date: date, tz_name: str | None) -> tuple[datetime, datetime] | None:
    bounds = parse_windows().get(period)
    if not bounds:
        return None
    zone = get_zone(tz_name)
    start = datetime.combine(local_date, bounds[0], tzinfo=zone).astimezone(timezone.utc)
    end = datetime.combine(local_date, bounds[1], tzinfo=zone).astimezone(timezone.utc)
    return start, end


def week_start_for(day: date | None = None) -> date:
    day = day or datetime.now(timezone.utc).date()
    return day - timedelta(days=day.weekday())


def next_birthday(birthday: date, today: date) -> date:
    try:
        candidate = birthday.replace(year=today.year)
    except ValueError:
        candidate = date(today.year, 2, 28)
    if candidate < today:
        try:
            candidate = birthday.replace(year=today.year + 1)
        except ValueError:
            candidate = date(today.year + 1, 2, 28)
    return candidate


def days_until_birthday(birthday: date, today: date) -> int:
    return (next_birthday(birthday, today) - today).days


def age_on_next_birthday(birthday: date, today: date) -> int:
    nxt = next_birthday(birthday, today)
    return nxt.year - birthday.year

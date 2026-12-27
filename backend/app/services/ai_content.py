from __future__ import annotations

import logging
from typing import Any

from app.core.time_utils import PERIOD_LABELS
from app.integrations.sarvam import SarvamError, get_sarvam

logger = logging.getLogger("dor.ai")

FALLBACK_MOOD_QUESTIONS = {
    "morning": [
        "How are you feeling as you start your day?",
        "What's your mood this morning?",
        "Are you feeling fresh, sleepy, excited, or something else?",
    ],
    "afternoon": [
        "How has your day been so far?",
        "Has anything made you smile today?",
        "How are you feeling right now?",
    ],
    "evening": [
        "How are you feeling after today's activities?",
        "Was today a good day for you?",
        "What's one word that describes your day?",
    ],
}

FALLBACK_WEEKLY_QUESTIONS = [
    "What's a small family memory that still makes you smile?",
    "What is one thing you learned from someone in this family?",
    "Where would you like all of us to go together one day?",
    "What is something you have always wanted to tell everyone here?",
    "What was your favourite childhood moment at home?",
]

FALLBACK_DAILY_QUESTIONS = [
    "What was one little moment from today that stayed with you?",
    "What made you smile today, even for a second?",
    "What is something you wish your family knew about your day?",
    "What was the best part of today?",
]

MOOD_DESCRIPTIONS = {
    "happy": "Explicitly says they feel happy, cheerful, joyful, or good.",
    "excited": "Explicitly says they feel excited, eager, or full of anticipation.",
    "relaxed": "Explicitly says they feel relaxed, calm, peaceful, or at ease.",
    "loved": "Explicitly says they feel loved, cared for, or cherished.",
    "grateful": "Explicitly says they feel grateful, thankful, or appreciative.",
    "okay": "Explicitly says they feel okay, fine, normal, or so-so.",
    "tired": "Explicitly says they feel tired, sleepy, exhausted, or drained.",
    "stressed": "Explicitly says they feel stressed, pressured, or overwhelmed.",
    "sad": "Explicitly says they feel sad, low, or unhappy.",
    "anxious": "Explicitly says they feel anxious, worried, nervous, or uneasy.",
    "angry": "Explicitly says they feel angry, irritated, or upset in an angry way.",
    "lonely": "Explicitly says they feel lonely or alone.",
    "none": "No mood is explicitly stated; only events are described, or the feeling is too vague to name.",
}


def fallback_mood_question(period: str, seed: int = 0) -> str:
    options = FALLBACK_MOOD_QUESTIONS.get(period, FALLBACK_MOOD_QUESTIONS["morning"])
    return options[seed % len(options)]


def generate_daily_mood_questions(
    display_name: str,
    language: str,
    local_date: str,
    recent_moods: list[str],
) -> list[dict[str, str]]:
    """Generate three gentle questions in one LLM call, with a safe curated fallback."""
    system = (
        "You write very short, gentle mood check-in questions for a private family app called DOR. "
        "Questions must be warm, ordinary, non-clinical, never judgemental, and must not assume a mood. "
        "Avoid repeating the same wording. Return only JSON."
    )
    user = (
        f"Person's name: {display_name}\n"
        f"Preferred language BCP-47 code: {language}\n"
        f"Local date: {local_date}\n"
        f"Recent mood labels (may be empty): {', '.join(recent_moods) or 'none'}\n\n"
        "Write one question for each period: morning, afternoon, evening. "
        "Morning is about starting the day, afternoon about how the day is going so far, "
        "evening about how the day felt. Each question must be under 90 characters. "
        "Write all three in the preferred language. Return JSON exactly as: "
        '{"morning":"...","afternoon":"...","evening":"..."}'
    )
    try:
        data = get_sarvam().chat_json(system, user, model=get_sarvam().settings.sarvam_chat_fast_model, max_tokens=500)
        result = []
        for period in ("morning", "afternoon", "evening"):
            question = str(data.get(period, "")).strip()
            if not question or len(question) > 220:
                question = fallback_mood_question(period, len(recent_moods))
                generated_by = "fallback"
            else:
                generated_by = "sarvam"
            result.append({"period": period, "question": question, "generated_by": generated_by})
        return result
    except Exception as exc:  # keep the daily check-in available if the provider is down
        logger.warning("Mood question generation fell back: %s", exc)
        return [
            {"period": period, "question": fallback_mood_question(period, len(recent_moods)), "generated_by": "fallback"}
            for period in ("morning", "afternoon", "evening")
        ]


def generate_daily_prompt(display_name: str, language: str, recent_titles: list[str]) -> tuple[str, str]:
    system = (
        "You write one gentle prompt for a private family memory diary called DOR. "
        "It should help someone share an ordinary moment from today. Never ask for sensitive data, "
        "never assume what happened, and never sound like a survey. Return only JSON."
    )
    user = (
        f"Name: {display_name}\nLanguage code: {language}\n"
        f"Recent shared titles: {', '.join(recent_titles[:5]) or 'none'}\n"
        "Write one question under 110 characters in the preferred language. "
        'Return JSON: {"question":"..."}'
    )
    try:
        data = get_sarvam().chat_json(system, user, model=get_sarvam().settings.sarvam_chat_fast_model, max_tokens=250)
        question = str(data.get("question", "")).strip()
        if question and len(question) <= 240:
            return question, "sarvam"
    except Exception as exc:
        logger.warning("Daily prompt generation fell back: %s", exc)
    return FALLBACK_DAILY_QUESTIONS[0], "fallback"


def interpret_mood_explicit(text: str, categories: list[dict[str, str]]) -> dict[str, Any]:
    """Return an explicitly stated mood only. Ambiguity is a valid answer.

    Prism decides whether a mood is explicitly named; Sarvam 105B then writes a
    short caption and checks that the proposed label is supported by the text.
    """
    criteria = {c["code"]: MOOD_DESCRIPTIONS.get(c["code"], c["label"]) for c in categories}
    criteria["none"] = MOOD_DESCRIPTIONS["none"]
    prism = get_sarvam().prism_mood(text, criteria)
    choice = prism.get("choice")
    probabilities = prism.get("probabilities") or {}
    probability = float(probabilities.get(choice, 0.0)) if choice else 0.0
    if not choice or choice == "none" or probability < 0.7:
        return {
            "ambiguous": True,
            "mood_code": None,
            "confidence": round(probability, 3),
            "caption": None,
            "supported": False,
            "reason": "No mood was stated clearly enough. Please choose your mood yourself.",
        }
    mood = next((c for c in categories if c["code"] == choice), None)
    if mood is None:
        return {
            "ambiguous": True,
            "mood_code": None,
            "confidence": round(probability, 3),
            "caption": None,
            "supported": False,
            "reason": "Please choose your mood yourself.",
        }
    system = (
        "You help DOR reflect a person's own words back to them. "
        "Use only what the person wrote. Never add events, people, feelings, diagnoses, or advice. "
        "If the proposed mood is not explicitly supported by the text, set supported to false. "
        "The caption must be one short sentence in the same language as the person's text, under 90 characters, "
        "and must not claim more than they said. Return only JSON."
    )
    user = (
        f"Person's text: {text}\n"
        f"Proposed mood: {mood['label']} ({mood['code']})\n"
        'Return JSON: {"supported": true, "caption": "..."}'
    )
    try:
        data = get_sarvam().chat_json(
            system,
            user,
            model=get_sarvam().settings.sarvam_chat_fast_model,
            max_tokens=300,
            temperature=0.2,
        )
    except SarvamError:
        raise
    supported = bool(data.get("supported"))
    caption = str(data.get("caption", "")).strip()[:280]
    if not supported or not caption:
        return {
            "ambiguous": True,
            "mood_code": None,
            "confidence": round(probability, 3),
            "caption": None,
            "supported": False,
            "reason": "That mood wasn't clearly stated. Please choose it yourself.",
        }
    return {
        "ambiguous": False,
        "mood_code": mood["code"],
        "confidence": round(probability, 3),
        "caption": caption,
        "supported": True,
        "reason": "Here's what I understood. Please confirm before sharing.",
    }


BLOCKED_STORY_TERMS = {
    "violence", "violent", "kill", "killing", "murder", "suicide", "self-harm", "self harm",
    "nude", "nudity", "sexual", "sex", "weapon", "gun", "blood", "gore", "bomb", "terrorist",
    "cocaine", "heroin", "drug", "hate", "slur", "abuse", "abusive",
}


def _story_scene_safe(text: str) -> bool:
    lowered = (text or "").lower()
    return bool(lowered.strip()) and not any(term in lowered for term in BLOCKED_STORY_TERMS)


def generate_story_plan(
    *,
    author_name: str,
    update_title: str | None,
    update_text: str | None,
    transcripts: list[str],
    media: list[dict[str, Any]],
    language: str,
) -> dict[str, Any]:
    """Plan a 3-5 scene hand-painted storybook reel using only approved material."""
    facts = (update_text or "").strip()
    transcript_text = "\n".join(t.strip() for t in transcripts if t and t.strip())
    if not facts and not transcript_text:
        facts = "(The person shared media without a written or spoken description.)"
    media_lines = [f"{i}: {m.get('kind')} — {m.get('filename', 'media')}" for i, m in enumerate(media)]
    system = (
        "You are the storybook editor for DOR, a private family diary. "
        "Create a 3-5 scene plan for a vertical hand-painted storybook reel. "
        "Use only the supplied material. Never invent events, people, places, feelings or times. "
        "Do not describe real person likenesses, violence, self-harm, sexual content, hate, weapons, drugs or medical diagnosis. "
        "Visual descriptions must be original, illustration-friendly and free of text, logos and readable writing. "
        "Each scene is a small moment, not a plot twist. Durations are 3-6 seconds. "
        "Captions are at most 9 words and grounded in the material. "
        "Opening and closing lines are gentle framing, not factual claims. "
        "Write in the person's preferred language. Return only JSON."
    )
    user = (
        f"Author: {author_name}\nPreferred language: {language}\nTitle hint: {update_title or '(none)'}\n"
        f"Written note: {facts}\nVoice transcript(s): {transcript_text or '(none)'}\n"
        f"Media in order:\n{chr(10).join(media_lines) or '(no media)'}\n\n"
        "Return JSON with exactly: "
        '{"title":"...","narrative":"...","opening_text":"...","closing_text":"...",'
        '"scenes":[{"visual":"...","caption":"...","duration":4}]}. '
        "Scenes must be 3 to 5 items. Use duration between 3 and 6."
    )
    last_error = "The storybook scene plan was invalid."
    for attempt in range(2):
        data = get_sarvam().chat_json(
            system if attempt == 0 else system + " Your previous plan was invalid or unsafe. Return a safe, valid 3-5 scene plan.",
            user,
            model=get_sarvam().settings.sarvam_chat_fast_model,
            max_tokens=1800,
            temperature=0.35,
        )
        raw_scenes = data.get("scenes") or []
        scenes: list[dict[str, Any]] = []
        if isinstance(raw_scenes, list):
            for item in raw_scenes[:5]:
                if not isinstance(item, dict):
                    continue
                visual = str(item.get("visual") or "").strip()[:240]
                caption = str(item.get("caption") or "").strip()[:180]
                try:
                    duration = float(item.get("duration") or 4)
                except (TypeError, ValueError):
                    duration = 4.0
                duration = max(3.0, min(6.0, duration))
                if _story_scene_safe(visual) and _story_scene_safe(caption):
                    scenes.append({"visual": visual, "caption": caption, "duration": duration})
        if 3 <= len(scenes) <= 5:
            return {
                "title": str(data.get("title") or update_title or "A little story").strip()[:140],
                "narrative": str(data.get("narrative") or facts).strip(),
                "opening_text": str(data.get("opening_text") or "A little story from today").strip()[:280],
                "closing_text": str(data.get("closing_text") or "Until the next little moment").strip()[:280],
                "scenes": scenes,
            }
        last_error = "Sarvam 105B did not return 3-5 safe storybook scenes."
    raise SarvamError(last_error)


def generate_memory_content(
    *,
    author_name: str,
    update_title: str | None,
    update_text: str | None,
    transcripts: list[str],
    media: list[dict[str, Any]],
    language: str,
) -> dict[str, Any]:
    media_lines = []
    for index, item in enumerate(media):
        media_lines.append(f"{index}: {item.get('kind')} — {item.get('filename', 'media')}")
    facts = (update_text or "").strip()
    transcript_text = "\n".join(t.strip() for t in transcripts if t and t.strip())
    if not facts and not transcript_text:
        facts = "(The person shared media without any written or spoken description.)"
    system = (
        "You are the memory editor for DOR, a private family diary. "
        "Turn only the supplied material into a short, warm memory. "
        "Hard rules: never invent an event, person, place, object, feeling, or time that is not in the material. "
        "Do not diagnose, advise, or exaggerate. If the material is sparse, keep the words sparse. "
        "The opening and closing lines are gentle framing only, not factual claims. "
        "Captions must be short (at most 9 words), in order for each media item, and grounded in the material. "
        "Write in the person's preferred language. Return only JSON."
    )
    user = (
        f"Author: {author_name}\nPreferred language: {language}\n"
        f"Title hint: {update_title or '(none)'}\n"
        f"Written note: {facts}\n"
        f"Voice transcript(s): {transcript_text or '(none)'}\n"
        f"Media in order:\n{chr(10).join(media_lines) or '(no media)'}\n\n"
        "Return JSON with exactly these fields: "
        '{"title":"...","narrative":"...","opening_text":"...","closing_text":"...",'
        '"captions":["caption for media 0","caption for media 1"]}. '
        "If there is no media, captions may contain 1-3 short lines for text cards."
    )
    data = get_sarvam().chat_json(
        system,
        user,
        model=get_sarvam().settings.sarvam_chat_fast_model,
        max_tokens=1600,
        temperature=0.25,
    )
    title = str(data.get("title") or update_title or "A little moment").strip()[:140]
    narrative = str(data.get("narrative") or facts).strip()
    opening = str(data.get("opening_text") or "A little moment from today").strip()[:280]
    closing = str(data.get("closing_text") or "Until the next little moment").strip()[:280]
    raw_captions = data.get("captions") or []
    captions = [str(c).strip()[:180] for c in raw_captions if str(c).strip()][:12]
    return {
        "title": title,
        "narrative": narrative,
        "opening_text": opening,
        "closing_text": closing,
        "captions": captions,
    }


def generate_weekly_question(family_name: str, recent_questions: list[str], language: str) -> tuple[str, str]:
    system = (
        "You write one thoughtful weekly question for a private family circle. "
        "It should invite a real story or opinion, be easy to answer in any language, "
        "and never pressure anyone to disclose something painful. Return only JSON."
    )
    user = (
        f"Family circle: {family_name}\nLanguage code for the question: {language}\n"
        f"Recent questions (do not repeat): {', '.join(recent_questions[:4]) or 'none'}\n"
        "Return one question under 140 characters. "
        'JSON: {"question":"..."}'
    )
    try:
        data = get_sarvam().chat_json(system, user, model=get_sarvam().settings.sarvam_chat_fast_model, max_tokens=300)
        question = str(data.get("question", "")).strip()
        if question and len(question) <= 260:
            return question, "sarvam"
    except Exception as exc:
        logger.warning("Weekly question fell back: %s", exc)
    seed = sum(ord(c) for c in family_name)
    return FALLBACK_WEEKLY_QUESTIONS[seed % len(FALLBACK_WEEKLY_QUESTIONS)], "fallback"


def generate_monthly_summary(
    *,
    family_name: str,
    year: int,
    month: int,
    month_name: str,
    stats: dict[str, Any],
    snippets: list[str],
    language: str,
) -> dict[str, str]:
    system = (
        "You write a warm monthly family recap for DOR. "
        "Use only the counts and snippets provided. Never change a number and never invent an event. "
        "Do not claim anyone felt something unless the snippet says so. "
        "Write in the requested language. Return only JSON."
    )
    user = (
        f"Family: {family_name}\nMonth: {month_name} {year}\nLanguage: {language}\n"
        f"Exact counts (use these): {stats}\n"
        f"Memory snippets:\n{chr(10).join('- ' + s for s in snippets[:25]) or '- none'}\n\n"
        'Return JSON: {"title":"...","summary":"..."}. '
        "The title can be warm and simple, such as 'Our {month_name} together'. "
        "The summary should be 2-4 short paragraphs and mention the exact counts naturally."
    )
    data = get_sarvam().chat_json(
        system,
        user,
        model=get_sarvam().settings.sarvam_chat_fast_model,
        max_tokens=1600,
        temperature=0.35,
    )
    title = str(data.get("title") or f"Our {month_name} together").strip()[:160]
    summary = str(data.get("summary") or "").strip()
    if not summary:
        raise SarvamError("Sarvam 105B returned an empty monthly summary.")
    return {"title": title, "summary": summary}


def generate_birthday_draft(
    *,
    birthday_person: str,
    from_name: str,
    tone: str,
    language: str,
) -> str:
    system = (
        "You write a short birthday message draft for a family member to personalise. "
        "Never invent shared memories, ages, or private details. Keep it warm and natural. "
        "Do not mention that you are an AI. Return only JSON."
    )
    user = (
        f"Birthday person: {birthday_person}\nFrom: {from_name}\nTone: {tone}\nLanguage: {language}\n"
        "Write 2-3 sentences that the sender can edit and send. "
        'Return JSON: {"message":"..."}'
    )
    data = get_sarvam().chat_json(system, user, model=get_sarvam().settings.sarvam_chat_fast_model, max_tokens=400)
    message = str(data.get("message", "")).strip()
    if not message:
        raise SarvamError("Sarvam 105B returned an empty birthday draft.")
    return message[:1000]

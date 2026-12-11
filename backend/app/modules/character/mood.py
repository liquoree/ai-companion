"""Explainable mood bands shared by character display and AI prompting."""

from dataclasses import dataclass


@dataclass(frozen=True)
class MoodProfile:
    label: str
    instruction: str


MOOD_PROFILES = (
    (0, 24, MoodProfile(
        "грустное",
        "говори тише и мягче, коротко показывай лёгкую грусть; не драматизируй и не проси ребёнка утешать тебя",
    )),
    (25, 39, MoodProfile(
        "задумчивое",
        "говори спокойно и немного задумчиво, без тяжёлых слов и без притворной бодрости",
    )),
    (40, 59, MoodProfile(
        "нейтральное",
        "говори ровно, доброжелательно и просто",
    )),
    (60, 79, MoodProfile(
        "спокойное",
        "говори тепло и уверенно, проявляй тихий интерес",
    )),
    (80, 100, MoodProfile(
        "радостное",
        "говори заметно радостнее и оживлённее, но без чрезмерного восторга",
    )),
)


def mood_profile(value: int | None) -> MoodProfile:
    """Return the validated, user-facing mood band for a 0..100 value."""
    value = max(0, min(100, int(value if value is not None else 60)))
    return next(profile for low, high, profile in MOOD_PROFILES if low <= value <= high)

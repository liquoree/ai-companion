import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Memory

_WORDS = re.compile(r"[а-яё]{3,}", re.IGNORECASE)
_STOP_WORDS = {
    "это", "что", "как", "для", "или", "его", "ему", "она", "они", "мне", "моя", "мой", "мои",
    "тебе", "твой", "твоя", "там", "тут", "вот", "был", "была", "были", "будет", "есть", "про",
    "этот", "эта", "эти", "помнишь", "вспомни", "рассказывал", "говорил", "сказал", "когда",
}
_RECALL_WORDS = ("помнишь", "вспомни", "помнишь ли", "что я рассказывал", "что я говорил")


def _words(text: str) -> set[str]:
    return {word.casefold() for word in _WORDS.findall(text) if word.casefold() not in _STOP_WORDS}


def _match_score(query_words: set[str], fact_words: set[str]) -> int:
    score = 0
    for query_word in query_words:
        if query_word in fact_words:
            score += 3
            continue
        if any(min(len(query_word), len(fact_word)) >= 4 and
               (query_word.startswith(fact_word) or fact_word.startswith(query_word))
               for fact_word in fact_words):
            score += 1
    return score


def retrieve_relevant_memories(db: Session, query: str, limit: int = 8) -> list[Memory]:
    recent = db.scalars(select(Memory).order_by(Memory.created_at.desc(), Memory.id.desc()).limit(500)).all()
    if not recent:
        return []

    query_words = _words(query)
    recall_intent = any(phrase in query.casefold() for phrase in _RECALL_WORDS)
    scored = [(_match_score(query_words, _words(memory.fact)), index, memory)
              for index, memory in enumerate(recent)]
    matching = [item for item in scored if item[0] > 0]
    matching.sort(key=lambda item: (-item[0], item[1]))
    selected = [memory for _, _, memory in matching[:limit]]

    if recall_intent:
        # A child may refer to a past story with “помнишь это?” and give few search words.
        for memory in recent:
            if memory.category == "event" and memory not in selected:
                selected.append(memory)
                if len(selected) >= limit:
                    break
    elif not selected:
        selected = recent[:min(4, limit)]
    return selected[:limit]

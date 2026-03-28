from __future__ import annotations

import re
from collections import Counter
from typing import Dict, Sequence, Set

from song_safety.domain import HIGH_SUPPORT_LANGUAGES, LanguageDetection, MEDIUM_SUPPORT_LANGUAGES

LANGUAGE_NAMES: Dict[str, str] = {
    "en": "English",
    "bem": "Bemba",
    "ny": "Nyanja",
    "toi": "Tonga (Zambia)",
    "es": "Spanish",
    "fr": "French",
    "pt": "Portuguese",
    "de": "German",
    "it": "Italian",
    "ar": "Arabic",
    "hi": "Hindi",
    "sw": "Swahili",
    "id": "Indonesian",
    "ms": "Malay",
    "tr": "Turkish",
    "ru": "Russian",
    "zh": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "und": "Unknown",
}

LANGUAGE_CODE_ALIASES: Dict[str, str] = {
    "eng": "en",
    "english": "en",
    "bemba": "bem",
    "nyanja": "ny",
    "chinyanja": "ny",
    "chichewa": "ny",
    "chewa": "ny",
    "nya": "ny",
    "tonga": "toi",
    "tonga zambia": "toi",
    "zambia tonga": "toi",
}

STOPWORDS: Dict[str, Set[str]] = {
    "en": {"the", "and", "you", "i", "to", "in", "of", "is", "on", "for", "my", "me"},
    "bem": {"na", "ni", "ku", "mu", "ba", "imwe", "ifwe", "nomba", "kanshi", "fye", "pali"},
    "ny": {"ndi", "ine", "ife", "inu", "kuti", "kwa", "pa", "koma", "chifukwa", "bwino", "kwambiri"},
    "toi": {"ndi", "kuti", "bantu", "muli", "kuli", "lya", "zya", "amba", "nangu", "ncobeni"},
    "es": {"el", "la", "de", "que", "y", "en", "te", "yo", "tu", "mi", "por", "con"},
    "fr": {"le", "la", "de", "et", "tu", "je", "dans", "pour", "avec", "mon", "ma"},
    "pt": {"de", "e", "que", "o", "a", "em", "eu", "voce", "com", "para", "meu", "minha"},
    "sw": {"na", "ya", "ni", "kwa", "si", "mimi", "wewe", "yako", "wako", "katika"},
    "id": {"dan", "yang", "di", "ke", "aku", "kamu", "ini", "itu", "untuk", "dengan"},
}

ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
CJK_RE = re.compile(r"[\u4E00-\u9FFF\u3040-\u30FF\uAC00-\uD7AF]")


def normalize_language_code(code: str | None) -> str:
    if not code:
        return "und"

    normalized = code.lower().replace("_", " ").strip()
    if not normalized:
        return "und"

    if normalized in LANGUAGE_CODE_ALIASES:
        return LANGUAGE_CODE_ALIASES[normalized]

    if "-" in normalized:
        normalized = normalized.split("-", 1)[0]
        if normalized in LANGUAGE_CODE_ALIASES:
            return LANGUAGE_CODE_ALIASES[normalized]

    if len(normalized) < 2:
        return "und"

    return normalized


def support_level_for_language(code: str) -> str:
    normalized = normalize_language_code(code)
    if normalized in HIGH_SUPPORT_LANGUAGES:
        return "high"
    if normalized in MEDIUM_SUPPORT_LANGUAGES:
        return "medium"
    return "low"


def language_name_for_code(code: str) -> str:
    normalized = normalize_language_code(code)
    return LANGUAGE_NAMES.get(normalized, "Unknown")


def detect_language_heuristic(lines: Sequence[str]) -> LanguageDetection:
    text = "\n".join(lines[:120]).lower()

    if not text.strip():
        return LanguageDetection()

    if ARABIC_RE.search(text):
        return _build_detection("ar", 0.82, source="heuristic-script")
    if CYRILLIC_RE.search(text):
        return _build_detection("ru", 0.75, source="heuristic-script")
    if DEVANAGARI_RE.search(text):
        return _build_detection("hi", 0.75, source="heuristic-script")
    if CJK_RE.search(text):
        return _build_detection("zh", 0.70, source="heuristic-script")

    tokens = re.findall(r"[a-z]+", text)
    if not tokens:
        return LanguageDetection()

    token_counts = Counter(tokens)
    scores: Dict[str, int] = {}

    for code, words in STOPWORDS.items():
        score = sum(token_counts.get(word, 0) for word in words)
        scores[code] = score

    best_code = max(scores, key=scores.get)
    best_score = scores[best_code]
    total_score = sum(scores.values())

    if best_score <= 1:
        return LanguageDetection(code="und", name="Unknown", confidence=0.30, support_level="low", source="heuristic")

    confidence = min(0.90, 0.40 + (best_score / max(total_score, 1)))
    return _build_detection(best_code, confidence, source="heuristic")


def _build_detection(code: str, confidence: float, source: str) -> LanguageDetection:
    normalized = normalize_language_code(code)
    return LanguageDetection(
        code=normalized,
        name=language_name_for_code(normalized),
        confidence=max(0.0, min(1.0, confidence)),
        support_level=support_level_for_language(normalized),
        source=source,
    )

from __future__ import annotations

from difflib import SequenceMatcher
import json
import re
from typing import Any, Dict, List, Sequence, Tuple
from urllib.parse import quote

import requests

from song_safety.config import AnalyzerSettings
from song_safety.domain import LanguageDetection, ModelCategoryAssessment, RISK_CATEGORIES
from song_safety.language import (
    language_name_for_code,
    normalize_language_code,
    support_level_for_language,
)

GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
LRCLIB_SEARCH_URL = "https://lrclib.net/api/search"
LYRICS_OVH_URL = "https://api.lyrics.ovh/v1/{artist}/{title}"


class LyricsClient:
    def __init__(self, timeout_seconds: int = 20, session: requests.Session | None = None) -> None:
        self._timeout_seconds = timeout_seconds
        self._session = session or requests.Session()

    def fetch_lyrics(self, song_title: str, artist_name: str) -> str:
        payload = self._search_lrclib(song_title=song_title, artist_name=artist_name)
        best_match = self._choose_best_result(payload, song_title, artist_name)
        if not best_match:
            ovh_lyrics = self._fetch_from_lyrics_ovh(song_title=song_title, artist_name=artist_name)
            if ovh_lyrics:
                return ovh_lyrics

            suggestions = self._suggest_tracks(song_title=song_title, artist_name=artist_name)
            suggestions_text = ""
            if suggestions:
                suggestions_text = f" Similar tracks found: {', '.join(suggestions)}."

            raise ValueError(
                f"Could not find '{song_title}' by {artist_name} in LRCLIB or Lyrics.ovh."
                f"{suggestions_text} You can still analyze this song with --lyrics-file."
            )

        lyrics = str(best_match.get("plainLyrics") or "").strip()
        if not lyrics:
            raise ValueError("The selected song has no plain lyrics text.")

        return lyrics

    def _search_lrclib(self, song_title: str, artist_name: str) -> List[Dict[str, Any]]:
        candidates: List[Dict[str, Any]] = []
        seen: set[str] = set()

        for params in self._build_query_variants(song_title=song_title, artist_name=artist_name):
            response = self._session.get(LRCLIB_SEARCH_URL, params=params, timeout=self._timeout_seconds)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, list):
                continue

            for item in payload:
                if not isinstance(item, dict):
                    continue

                key = self._dedupe_key(item)
                if key in seen:
                    continue

                seen.add(key)
                candidates.append(item)

        return candidates

    @staticmethod
    def _build_query_variants(song_title: str, artist_name: str) -> List[Dict[str, str]]:
        title_raw = song_title.strip()
        artist_raw = artist_name.strip()
        title_clean = _normalize_for_query(title_raw)
        artist_clean = _normalize_for_query(artist_raw)

        variants = [
            {"track_name": title_raw, "artist_name": artist_raw},
            {"track_name": title_clean, "artist_name": artist_clean},
            {"track_name": title_raw.replace("&", "and"), "artist_name": artist_raw},
            {"track_name": title_clean.replace("&", "and"), "artist_name": artist_clean},
            {"track_name": title_raw},
            {"track_name": title_clean},
            {"q": f"{artist_raw} {title_raw}"},
            {"q": f"{title_raw} {artist_raw}"},
            {"q": f"{artist_clean} {title_clean}"},
            {"q": artist_raw},
        ]

        deduped: List[Dict[str, str]] = []
        seen: set[tuple[tuple[str, str], ...]] = set()
        for variant in variants:
            normalized = {k: v.strip() for k, v in variant.items() if v and v.strip()}
            if not normalized:
                continue
            key = tuple(sorted(normalized.items()))
            if key in seen:
                continue
            seen.add(key)
            deduped.append(normalized)

        return deduped

    @staticmethod
    def _dedupe_key(item: Dict[str, Any]) -> str:
        item_id = str(item.get("id") or "")
        track_name = _normalize_name(str(item.get("trackName") or ""))
        artist_name = _normalize_name(str(item.get("artistName") or ""))
        duration = str(item.get("duration") or "")
        return "|".join([item_id, track_name, artist_name, duration])

    @staticmethod
    def _choose_best_result(results: List[Dict[str, Any]], song_title: str, artist_name: str) -> Dict[str, Any] | None:
        target_song = _normalize_name(song_title)
        target_artist = _normalize_name(artist_name)

        best_item: Dict[str, Any] | None = None
        best_score = -1.0

        for item in results:
            lyrics = str(item.get("plainLyrics") or "").strip()
            if not lyrics:
                continue

            song = _normalize_name(str(item.get("trackName") or ""))
            artist = _normalize_name(str(item.get("artistName") or ""))
            song_similarity = SequenceMatcher(None, target_song, song).ratio() if target_song and song else 0.0
            artist_similarity = (
                SequenceMatcher(None, target_artist, artist).ratio() if target_artist and artist else 0.0
            )

            score = 0.0
            if song == target_song:
                score += 2.0
            elif target_song and target_song in song:
                score += 1.0
            score += 1.5 * song_similarity

            if artist == target_artist:
                score += 2.0
            elif target_artist and target_artist in artist:
                score += 1.0
            score += 1.2 * artist_similarity

            score += min(1.0, len(lyrics) / 4000.0)

            if score > best_score:
                best_score = score
                best_item = item

        if best_item is None:
            return None

        best_song = _normalize_name(str(best_item.get("trackName") or ""))
        best_artist = _normalize_name(str(best_item.get("artistName") or ""))
        final_song_similarity = (
            SequenceMatcher(None, target_song, best_song).ratio() if target_song and best_song else 0.0
        )
        final_artist_similarity = (
            SequenceMatcher(None, target_artist, best_artist).ratio() if target_artist and best_artist else 0.0
        )

        # Guardrail to avoid accidental mismatches like selecting any random artist result.
        if final_song_similarity < 0.55 or final_artist_similarity < 0.50:
            return None

        return best_item

    def _suggest_tracks(self, song_title: str, artist_name: str, max_items: int = 5) -> List[str]:
        suggestions: List[tuple[float, str]] = []
        target_song = _normalize_name(song_title)
        target_artist = _normalize_name(artist_name)

        try:
            response = self._session.get(
                LRCLIB_SEARCH_URL,
                params={"q": artist_name},
                timeout=self._timeout_seconds,
            )
            response.raise_for_status()
            payload = response.json()
        except Exception:
            payload = []

        if not isinstance(payload, list):
            payload = []

        for item in payload:
            if not isinstance(item, dict):
                continue

            track_name = str(item.get("trackName") or "").strip()
            artist = str(item.get("artistName") or "").strip()
            if not track_name or not artist:
                continue

            song_norm = _normalize_name(track_name)
            artist_norm = _normalize_name(artist)
            song_similarity = SequenceMatcher(None, target_song, song_norm).ratio() if target_song else 0.0
            artist_similarity = SequenceMatcher(None, target_artist, artist_norm).ratio() if target_artist else 0.0
            score = (0.7 * song_similarity) + (0.3 * artist_similarity)
            suggestions.append((score, f"{track_name} - {artist}"))

        suggestions.sort(key=lambda item: item[0], reverse=True)
        result: List[str] = []
        seen_labels: set[str] = set()
        for score, label in suggestions:
            if score < 0.35:
                continue
            if label in seen_labels:
                continue
            seen_labels.add(label)
            result.append(label)
            if len(result) >= max_items:
                break

        return result

    def _fetch_from_lyrics_ovh(self, song_title: str, artist_name: str) -> str | None:
        url = LYRICS_OVH_URL.format(artist=quote(artist_name.strip()), title=quote(song_title.strip()))
        try:
            response = self._session.get(url, timeout=self._timeout_seconds)
            if response.status_code != 200:
                return None
            payload = response.json()
            if not isinstance(payload, dict):
                return None
            lyrics = str(payload.get("lyrics") or "").strip()
            return lyrics or None
        except Exception:
            return None


class GeminiClient:
    def __init__(self, settings: AnalyzerSettings, session: requests.Session | None = None) -> None:
        self._settings = settings
        self._session = session or requests.Session()

    @property
    def model_name(self) -> str:
        return self._settings.gemini_model

    def analyze_categories(
        self,
        lyrics_lines: Sequence[str],
    ) -> Tuple[LanguageDetection, Dict[str, ModelCategoryAssessment]]:
        if not lyrics_lines:
            return LanguageDetection(), {category: ModelCategoryAssessment(score=0.0) for category in RISK_CATEGORIES}

        if not self._settings.gemini_api_key:
            raise RuntimeError(
                "Missing GEMINI_API_KEY. Set it in your environment before running the analyzer."
            )

        prompt = self._build_prompt(lyrics_lines)
        parsed = self._request_structured_json(prompt)

        language = self._parse_language_output(parsed)
        assessments = self._parse_model_output(parsed)
        return language, assessments

    def _request_structured_json(self, prompt: str) -> Dict[str, Any]:
        url = GEMINI_API_URL.format(model=self._settings.gemini_model)
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.0,
                "responseMimeType": "application/json",
            },
        }

        response = self._session.post(
            url,
            params={"key": self._settings.gemini_api_key},
            json=payload,
            timeout=self._settings.gemini_timeout_seconds,
        )
        response.raise_for_status()

        raw = response.json()
        text = self._extract_text_from_response(raw)
        return self._extract_json_object(text)

    def _build_prompt(self, lines: Sequence[str]) -> str:
        numbered_lyrics = self._prepare_lyrics(lines)
        return f"""
You are a strict, multilingual, and explainable song-lyrics safety evaluator.
Classify the lyrics for kid-safety using only the text provided, regardless of language.

Return JSON only (no markdown, no extra text) with this exact shape:
{{
  "language": {{"code": "en", "name": "English", "confidence": 0.0}},
  "safe_score": 0.0,
  "categories": {{
    "profanity": {{"score": 0.0, "evidence": [], "rationale": ""}},
    "violence": {{"score": 0.0, "evidence": [], "rationale": ""}},
    "sexual_content": {{"score": 0.0, "evidence": [], "rationale": ""}},
    "drug_use": {{"score": 0.0, "evidence": [], "rationale": ""}}
  }}
}}

Language rules:
- Detect the dominant lyric language.
- Use ISO 639-1 in `language.code` when possible, otherwise "und".
- For Zambia languages, use:
  - Bemba -> `bem`
  - Nyanja/Chichewa -> `ny`
  - Tonga (Zambia) -> `toi`
- Set `language.confidence` between 0 and 1.

Scoring rubric for each risk category:
- 0.00 to 0.20: none or extremely weak references
- 0.21 to 0.45: mild or occasional references
- 0.46 to 0.70: clear repeated references
- 0.71 to 1.00: strong explicit references

Rules:
- Evidence must be short exact snippets from lyrics.
- Use 1 to 3 evidence snippets per category when score > 0.35.
- If no evidence exists for a category, use an empty list and low score.
- Do not invent facts.

Lyrics:
{numbered_lyrics}
""".strip()

    def _prepare_lyrics(self, lines: Sequence[str]) -> str:
        selected: List[str] = []
        total_chars = 0

        for index, line in enumerate(lines[: self._settings.prompt_max_lines], start=1):
            entry = f"{index}: {line}"
            if selected and total_chars + len(entry) + 1 > self._settings.prompt_max_chars:
                break
            selected.append(entry)
            total_chars += len(entry) + 1

        return "\n".join(selected)

    @staticmethod
    def _extract_text_from_response(response_json: Dict[str, Any]) -> str:
        candidates = response_json.get("candidates") or []
        if not candidates:
            feedback = response_json.get("promptFeedback", {})
            raise RuntimeError(f"Gemini returned no candidates. promptFeedback={feedback}")

        parts = ((candidates[0].get("content") or {}).get("parts") or [])
        text_fragments = [part.get("text", "") for part in parts if isinstance(part, dict)]
        text = "\n".join(fragment for fragment in text_fragments if fragment)

        if not text.strip():
            raise RuntimeError("Gemini response did not include text content.")

        return text

    @staticmethod
    def _extract_json_object(text: str) -> Dict[str, Any]:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)

        try:
            parsed = json.loads(cleaned)
            if isinstance(parsed, dict):
                return parsed
            raise ValueError("Gemini JSON root must be an object.")
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", cleaned, re.DOTALL)
            if not match:
                raise ValueError(f"Gemini did not return valid JSON. Raw output: {cleaned[:400]}")
            parsed = json.loads(match.group(0))
            if not isinstance(parsed, dict):
                raise ValueError("Gemini JSON root must be an object.")
            return parsed

    @staticmethod
    def _parse_language_output(payload: Dict[str, Any]) -> LanguageDetection:
        language_blob = payload.get("language", {})
        if not isinstance(language_blob, dict):
            language_blob = {}

        code = normalize_language_code(str(language_blob.get("code", "und")))
        confidence = _clamp(_to_float(language_blob.get("confidence"), 0.0))
        name = str(language_blob.get("name", "")).strip() or language_name_for_code(code)

        if code == "und" and confidence <= 0.0:
            return LanguageDetection()

        return LanguageDetection(
            code=code,
            name=name,
            confidence=confidence,
            support_level=support_level_for_language(code),
            source="gemini",
        )

    @staticmethod
    def _parse_model_output(payload: Dict[str, Any]) -> Dict[str, ModelCategoryAssessment]:
        categories_blob = payload.get("categories", payload)
        if not isinstance(categories_blob, dict):
            categories_blob = {}

        safe_score = _clamp(_to_float(payload.get("safe_score"), 0.0))
        assessments: Dict[str, ModelCategoryAssessment] = {}

        for category in RISK_CATEGORIES:
            raw = categories_blob.get(category, {})
            if not isinstance(raw, dict):
                raw = {}

            raw_score = _clamp(_to_float(raw.get("score"), 0.0))
            calibrated_score = _clamp(raw_score - (0.15 * safe_score))

            raw_evidence = raw.get("evidence", [])
            if not isinstance(raw_evidence, list):
                raw_evidence = [raw_evidence] if raw_evidence else []

            evidence: List[str] = []
            for snippet in raw_evidence:
                snippet_text = _truncate_text(str(snippet).strip(), max_length=130)
                if snippet_text:
                    evidence.append(snippet_text)
                if len(evidence) >= 2:
                    break

            rationale = _truncate_text(str(raw.get("rationale", "")).strip(), max_length=180)
            assessments[category] = ModelCategoryAssessment(
                score=calibrated_score,
                evidence=evidence,
                rationale=rationale,
            )

        return assessments


def _normalize_name(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def _normalize_for_query(text: str) -> str:
    value = (text or "").lower()
    value = value.replace("&", " and ")
    value = re.sub(r"\b(feat|ft|featuring)\.?\b.*$", "", value).strip()
    value = re.sub(r"[^a-z0-9\s]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _truncate_text(text: str, max_length: int = 110) -> str:
    return text if len(text) <= max_length else text[: max_length - 3] + "..."

from __future__ import annotations

from typing import Dict, List

from song_safety.clients import GeminiClient, LyricsClient
from song_safety.config import AnalyzerSettings
from song_safety.domain import LanguageDetection, ModelCategoryAssessment, RISK_CATEGORIES, SongAnalysisResult
from song_safety.language import detect_language_heuristic
from song_safety.scoring import HybridScoreCombiner, LexicalScorer, RiskPolicyEngine, clean_lyrics_lines


class SongSafetyAnalyzer:
    def __init__(
        self,
        lyrics_client: LyricsClient,
        gemini_client: GeminiClient,
        lexical_scorer: LexicalScorer,
        score_combiner: HybridScoreCombiner,
        policy_engine: RiskPolicyEngine,
    ) -> None:
        self._lyrics_client = lyrics_client
        self._gemini_client = gemini_client
        self._lexical_scorer = lexical_scorer
        self._score_combiner = score_combiner
        self._policy_engine = policy_engine

    def analyze_song_for_child(
        self,
        song_title: str,
        artist_name: str,
        child_age: int,
        lyrics_override: str | None = None,
    ) -> SongAnalysisResult:
        warnings: List[str] = []
        model_used = True

        if lyrics_override is not None:
            lines = clean_lyrics_lines(lyrics_override)
            warnings.append("Using user-provided lyrics; external lyrics lookup was skipped.")
        else:
            lyrics = self._lyrics_client.fetch_lyrics(song_title=song_title, artist_name=artist_name)
            lines = clean_lyrics_lines(lyrics)

        heuristic_language = detect_language_heuristic(lines)

        try:
            model_language, model_assessments = self._gemini_client.analyze_categories(lines)
            model_name = self._gemini_client.model_name
        except Exception as exc:
            model_used = False
            model_name = "gemini-unavailable (lexical fallback)"
            warnings.append(f"Gemini analysis failed: {exc}")
            model_assessments = _empty_model_assessments()
            model_language = heuristic_language

        language = self._select_language(model_language=model_language, heuristic_language=heuristic_language, warnings=warnings)

        lexical_language, lexical_assessments = self._lexical_scorer.score(lines, language_code=language.code)
        if lexical_language == "none":
            warnings.append(
                f"No lexical dictionary for language '{language.code}'. Lexical score unavailable for this run."
            )
        elif lexical_language != language.code:
            warnings.append(
                f"Using '{lexical_language}' lexical fallback for detected language '{language.code}'."
            )

        category_results = self._score_combiner.combine(
            model_assessments=model_assessments,
            lexical_assessments=lexical_assessments,
            use_model=model_used,
            language_support_level=language.support_level,
        )

        appropriate, confidence, overall_risk, thresholds, threshold_scale = self._policy_engine.evaluate(
            child_age=child_age,
            category_results=category_results,
            language_support_level=language.support_level,
            language_confidence=language.confidence,
        )

        if language.support_level == "low":
            warnings.append(
                "Detected language is in low-support tier; scores may have higher uncertainty."
            )
        if language.confidence < 0.55:
            warnings.append(
                "Language detection confidence is low; interpret this decision with extra caution."
            )

        return SongAnalysisResult(
            song_title=song_title,
            artist_name=artist_name,
            child_age=child_age,
            lines_analyzed=len(lines),
            language_code=language.code,
            language_name=language.name,
            language_confidence=language.confidence,
            language_support_level=language.support_level,
            language_source=language.source,
            lexical_language=lexical_language,
            threshold_scale=threshold_scale,
            appropriate=appropriate,
            confidence=confidence,
            model_name=model_name,
            model_used=model_used,
            overall_risk=overall_risk,
            thresholds=thresholds,
            category_results=category_results,
            warnings=warnings,
        )

    @staticmethod
    def _select_language(
        model_language: LanguageDetection,
        heuristic_language: LanguageDetection,
        warnings: List[str],
    ) -> LanguageDetection:
        if model_language.code == "und":
            warnings.append("Gemini language detection returned 'und'; using heuristic language detection.")
            return heuristic_language

        if model_language.confidence >= 0.60:
            return model_language

        if heuristic_language.code != "und" and heuristic_language.confidence > model_language.confidence + 0.20:
            warnings.append(
                "Heuristic language detection confidence exceeded Gemini result; using heuristic language."
            )
            return heuristic_language

        return model_language


def build_default_analyzer(settings: AnalyzerSettings | None = None) -> SongSafetyAnalyzer:
    runtime_settings = settings or AnalyzerSettings.from_environment()
    lyrics_client = LyricsClient(timeout_seconds=runtime_settings.lyrics_timeout_seconds)
    gemini_client = GeminiClient(settings=runtime_settings)

    return SongSafetyAnalyzer(
        lyrics_client=lyrics_client,
        gemini_client=gemini_client,
        lexical_scorer=LexicalScorer(),
        score_combiner=HybridScoreCombiner(),
        policy_engine=RiskPolicyEngine(),
    )


def _empty_model_assessments() -> Dict[str, ModelCategoryAssessment]:
    return {category: ModelCategoryAssessment(score=0.0) for category in RISK_CATEGORIES}

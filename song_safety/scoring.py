from __future__ import annotations

import re
from typing import Dict, List, Mapping, Sequence, Tuple

from song_safety.domain import (
    CategoryResult,
    DEFAULT_AGE_POLICIES,
    DEFAULT_OVERALL_WEIGHTS,
    LANGUAGE_LEXICON_WEIGHTS,
    LANGUAGE_THRESHOLD_SCALE,
    LexicalCategoryAssessment,
    ModelCategoryAssessment,
    RISK_CATEGORIES,
    validate_weights,
)


def clean_lyrics_lines(lyrics: str) -> List[str]:
    lines: List[str] = []
    for line in lyrics.splitlines():
        cleaned = re.sub(r"\s+", " ", line).strip()
        if cleaned:
            lines.append(cleaned)
    return lines


class LexicalScorer:
    def __init__(
        self,
        language_lexicons: Mapping[str, Mapping[str, Mapping[str, float]]] | None = None,
        fallback_language: str = "en",
    ) -> None:
        self._language_lexicons = dict(language_lexicons or LANGUAGE_LEXICON_WEIGHTS)
        self._fallback_language = fallback_language
        self._patterns: Dict[str, Dict[str, Dict[str, re.Pattern[str]]]] = {}

        for language_code, category_terms in self._language_lexicons.items():
            self._patterns[language_code] = {}
            for category, terms in category_terms.items():
                self._patterns[language_code][category] = {
                    term: re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE) for term in terms
                }

    def score(self, lines: Sequence[str], language_code: str) -> Tuple[str, Dict[str, LexicalCategoryAssessment]]:
        lexicon_code = self._resolve_lexicon_code(language_code)
        if lexicon_code == "none":
            return "none", {category: LexicalCategoryAssessment(score=0.0) for category in RISK_CATEGORIES}

        joined_text = " ".join(lines)
        results: Dict[str, LexicalCategoryAssessment] = {}

        category_weights = self._language_lexicons.get(lexicon_code, {})
        category_patterns = self._patterns.get(lexicon_code, {})

        for category in RISK_CATEGORIES:
            term_weights = category_weights.get(category, {})
            term_patterns = category_patterns.get(category, {})

            weighted_hits = 0.0
            matched_terms: List[str] = []

            for term, weight in term_weights.items():
                pattern = term_patterns.get(term)
                if not pattern:
                    continue

                hits = len(pattern.findall(joined_text))
                if hits > 0:
                    weighted_hits += hits * weight
                    matched_terms.append(term)

            score = clamp(weighted_hits / 7.0)

            evidence_lines: List[str] = []
            for line in lines:
                if any(term_patterns[term].search(line) for term in matched_terms if term in term_patterns):
                    evidence_lines.append(truncate_text(line))
                if len(evidence_lines) >= 3:
                    break

            results[category] = LexicalCategoryAssessment(
                score=score,
                matched_terms=matched_terms[:8],
                evidence_lines=evidence_lines,
            )

        return lexicon_code, results

    def _resolve_lexicon_code(self, language_code: str) -> str:
        normalized = (language_code or "").strip().lower()
        if normalized in self._patterns:
            return normalized

        if "-" in normalized:
            base = normalized.split("-", 1)[0]
            if base in self._patterns:
                return base
            normalized = base

        if normalized and normalized.startswith("en") and self._fallback_language in self._patterns:
            return self._fallback_language

        if self._fallback_language in self._patterns and normalized in {"und", ""}:
            return self._fallback_language

        return "none"


class HybridScoreCombiner:
    def combine(
        self,
        model_assessments: Mapping[str, ModelCategoryAssessment],
        lexical_assessments: Mapping[str, LexicalCategoryAssessment],
        use_model: bool,
        language_support_level: str,
    ) -> Dict[str, CategoryResult]:
        model_weight, lexical_weight = self._weights_for_context(use_model, language_support_level)
        combined: Dict[str, CategoryResult] = {}

        for category in RISK_CATEGORIES:
            model_item = model_assessments.get(category, ModelCategoryAssessment(score=0.0))
            lexical_item = lexical_assessments.get(category, LexicalCategoryAssessment(score=0.0))

            combined_score = clamp((model_weight * model_item.score) + (lexical_weight * lexical_item.score))

            evidence = (list(lexical_item.evidence_lines) + list(model_item.evidence))[:3]
            combined[category] = CategoryResult(
                model_score=model_item.score,
                lexical_score=lexical_item.score,
                combined_score=combined_score,
                matched_terms=list(lexical_item.matched_terms),
                evidence_lines=evidence,
                model_rationale=model_item.rationale,
            )

        return combined

    @staticmethod
    def _weights_for_context(use_model: bool, support_level: str) -> Tuple[float, float]:
        if not use_model:
            return 0.0, 1.0

        if support_level == "high":
            return 0.65, 0.35
        if support_level == "medium":
            return 0.75, 0.25
        return 0.85, 0.15


class RiskPolicyEngine:
    def __init__(
        self,
        age_policies: Sequence[Mapping[str, object]] | None = None,
        overall_weights: Mapping[str, float] | None = None,
        threshold_scale_by_support: Mapping[str, float] | None = None,
    ) -> None:
        self._age_policies = tuple(age_policies or DEFAULT_AGE_POLICIES)
        self._overall_weights = dict(overall_weights or DEFAULT_OVERALL_WEIGHTS)
        self._threshold_scale_by_support = dict(threshold_scale_by_support or LANGUAGE_THRESHOLD_SCALE)
        validate_weights(self._overall_weights, RISK_CATEGORIES)

    def thresholds_for_age(self, child_age: int) -> Dict[str, float]:
        for policy in self._age_policies:
            max_age = int(policy.get("max_age", 0))
            if child_age <= max_age:
                thresholds = policy.get("thresholds", {})
                if isinstance(thresholds, dict):
                    return {key: float(value) for key, value in thresholds.items()}

        fallback = self._age_policies[-1].get("thresholds", {})
        if isinstance(fallback, dict):
            return {key: float(value) for key, value in fallback.items()}

        raise ValueError("No valid age policy thresholds configured.")

    def overall_risk(self, category_results: Mapping[str, CategoryResult]) -> float:
        total = 0.0
        for category in RISK_CATEGORIES:
            weight = self._overall_weights[category]
            score = category_results[category].combined_score
            total += score * weight
        return clamp(total)

    def evaluate(
        self,
        child_age: int,
        category_results: Mapping[str, CategoryResult],
        language_support_level: str,
        language_confidence: float,
    ) -> tuple[bool, str, float, Dict[str, float], float]:
        base_thresholds = self.thresholds_for_age(child_age)
        threshold_scale = self._threshold_scale(language_support_level, language_confidence)
        thresholds = self._apply_threshold_scale(base_thresholds, threshold_scale)

        overall_risk = self.overall_risk(category_results)

        flagged_margins: List[float] = []
        appropriate = True

        overall_threshold = float(thresholds.get("overall", 1.0))
        if overall_risk >= overall_threshold:
            appropriate = False
            flagged_margins.append(overall_risk - overall_threshold)

        for category in RISK_CATEGORIES:
            margin = category_results[category].combined_score - float(thresholds.get(category, 1.0))
            if margin >= 0:
                appropriate = False
                flagged_margins.append(margin)

        confidence = decision_confidence(
            flagged_margins=flagged_margins,
            support_level=language_support_level,
            language_confidence=language_confidence,
        )
        return appropriate, confidence, overall_risk, thresholds, threshold_scale

    def _threshold_scale(self, support_level: str, language_confidence: float) -> float:
        base_scale = float(self._threshold_scale_by_support.get(support_level, 0.92))

        confidence = clamp(language_confidence)
        confidence_penalty = 0.0
        if confidence < 0.40:
            confidence_penalty = 0.05
        elif confidence < 0.60:
            confidence_penalty = 0.03

        return clamp(base_scale - confidence_penalty, low=0.82, high=1.05)

    @staticmethod
    def _apply_threshold_scale(thresholds: Mapping[str, float], scale: float) -> Dict[str, float]:
        scaled: Dict[str, float] = {}
        for key, value in thresholds.items():
            scaled_value = clamp(float(value) * scale, low=0.05, high=0.99)
            scaled[key] = scaled_value
        return scaled


def decision_confidence(
    flagged_margins: Sequence[float],
    support_level: str,
    language_confidence: float,
) -> str:
    if not flagged_margins:
        base = "medium"
    else:
        max_margin = max(flagged_margins)
        if max_margin >= 0.20:
            base = "high"
        elif max_margin >= 0.08:
            base = "medium"
        else:
            base = "low"

    if support_level == "low" and base == "high":
        base = "medium"
    if language_confidence < 0.55 and base in {"high", "medium"}:
        base = "low"

    return base


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def truncate_text(text: str, max_length: int = 110) -> str:
    return text if len(text) <= max_length else text[: max_length - 3] + "..."

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Sequence, Tuple


RISK_CATEGORIES: Tuple[str, ...] = ("profanity", "violence", "sexual_content", "drug_use")

LANGUAGE_LEXICON_WEIGHTS: Dict[str, Dict[str, Dict[str, float]]] = {
    "en": {
        "profanity": {
            "fuck": 1.6,
            "fucking": 1.5,
            "motherfucker": 2.0,
            "shit": 1.2,
            "bitch": 1.4,
            "asshole": 1.5,
            "damn": 0.5,
            "hell": 0.3,
        },
        "violence": {
            "kill": 1.6,
            "murder": 1.8,
            "gun": 1.5,
            "blood": 1.3,
            "knife": 1.4,
            "shoot": 1.4,
            "dead": 1.3,
            "die": 1.2,
        },
        "sexual_content": {
            "sex": 1.8,
            "naked": 1.4,
            "bed": 0.8,
            "body": 0.7,
            "touch": 0.8,
            "kiss": 0.7,
            "hook up": 1.3,
            "one night": 1.4,
        },
        "drug_use": {
            "cocaine": 1.9,
            "weed": 1.5,
            "marijuana": 1.5,
            "lean": 1.4,
            "pills": 1.3,
            "drunk": 1.1,
            "vodka": 1.0,
            "smoke": 0.7,
        },
    },
    "es": {
        "profanity": {
            "mierda": 1.2,
            "puta": 1.4,
            "puto": 1.4,
            "joder": 1.3,
            "carajo": 1.2,
            "cojones": 1.1,
        },
        "violence": {
            "matar": 1.6,
            "muerte": 1.4,
            "arma": 1.4,
            "sangre": 1.3,
            "disparar": 1.5,
        },
        "sexual_content": {
            "sexo": 1.8,
            "desnuda": 1.3,
            "desnudo": 1.3,
            "cama": 0.8,
            "beso": 0.7,
            "besar": 0.7,
        },
        "drug_use": {
            "cocaina": 1.9,
            "marihuana": 1.6,
            "borracho": 1.2,
            "borracha": 1.2,
            "droga": 1.4,
        },
    },
    "fr": {
        "profanity": {
            "merde": 1.2,
            "putain": 1.4,
            "salope": 1.4,
            "bordel": 1.0,
        },
        "violence": {
            "tuer": 1.6,
            "mort": 1.4,
            "arme": 1.4,
            "sang": 1.3,
            "fusil": 1.4,
        },
        "sexual_content": {
            "sexe": 1.8,
            "nu": 1.2,
            "nue": 1.2,
            "lit": 0.8,
            "baiser": 0.8,
        },
        "drug_use": {
            "cocaine": 1.9,
            "drogue": 1.4,
            "ivre": 1.2,
            "weed": 1.2,
        },
    },
    "pt": {
        "profanity": {
            "merda": 1.2,
            "puta": 1.4,
            "caralho": 1.3,
            "porra": 1.2,
        },
        "violence": {
            "matar": 1.6,
            "morte": 1.4,
            "arma": 1.4,
            "sangue": 1.3,
            "tiro": 1.4,
        },
        "sexual_content": {
            "sexo": 1.8,
            "nua": 1.2,
            "nu": 1.2,
            "cama": 0.8,
            "beijo": 0.7,
        },
        "drug_use": {
            "cocaina": 1.9,
            "maconha": 1.6,
            "droga": 1.4,
            "bebado": 1.2,
            "bebada": 1.2,
        },
    },
    "sw": {
        "profanity": {
            "upuuzi": 1.3,
            "umbwa": 1.2,
        },
        "violence": {
            "ua": 1.5,
            "damu": 1.3,
            "bunduki": 1.4,
        },
        "sexual_content": {
            "ngono": 1.8,
            "kitanda": 0.8,
            "busu": 0.7,
        },
        "drug_use": {
            "dawa za kulevya": 1.5,
            "ulevi": 1.2,
            "bangi": 1.5,
        },
    },
    "bem": {
        "profanity": {
            "fuck": 1.6,
            "shit": 1.2,
            "bitch": 1.4,
            "cipuba": 1.1,
            "imbwa": 1.1,
        },
        "violence": {
            "kwipaya": 1.6,
            "mfuti": 1.5,
            "umulopa": 1.3,
            "imfwa": 1.3,
            "ukufwa": 1.2,
        },
        "sexual_content": {
            "sex": 1.8,
            "ukulala": 1.0,
            "kiss": 0.7,
            "naked": 1.3,
        },
        "drug_use": {
            "chamba": 1.6,
            "mwalwa": 1.1,
            "kachasu": 1.4,
            "bangi": 1.5,
            "drunk": 1.1,
        },
    },
    "ny": {
        "profanity": {
            "fuck": 1.6,
            "shit": 1.2,
            "bitch": 1.4,
            "zinyalala": 1.1,
            "wopusa": 1.1,
            "galu": 1.0,
        },
        "violence": {
            "kupha": 1.6,
            "magazi": 1.3,
            "mfuti": 1.5,
            "imfa": 1.3,
            "kufa": 1.2,
        },
        "sexual_content": {
            "kugonana": 1.8,
            "maliseche": 1.4,
            "kupsompsona": 0.8,
            "sex": 1.8,
            "kiss": 0.7,
        },
        "drug_use": {
            "chamba": 1.6,
            "mowa": 1.1,
            "bangi": 1.5,
            "drunk": 1.1,
            "mankhwala osokoneza bongo": 1.6,
        },
    },
    "toi": {
        "profanity": {
            "fuck": 1.6,
            "shit": 1.2,
            "bitch": 1.4,
            "cipuba": 1.1,
        },
        "violence": {
            "kupha": 1.6,
            "mfuti": 1.5,
            "magazi": 1.3,
            "imfwa": 1.3,
            "kill": 1.6,
        },
        "sexual_content": {
            "sex": 1.8,
            "kugonana": 1.8,
            "maliseche": 1.4,
            "kiss": 0.7,
        },
        "drug_use": {
            "chamba": 1.6,
            "mowa": 1.1,
            "kachasu": 1.4,
            "bangi": 1.5,
            "drunk": 1.1,
        },
    },
}

# Backward-friendly alias for legacy references.
DEFAULT_LEXICON_WEIGHTS: Dict[str, Dict[str, float]] = LANGUAGE_LEXICON_WEIGHTS["en"]

HIGH_SUPPORT_LANGUAGES = {
    "en",
    "es",
    "fr",
    "pt",
    "de",
    "it",
    "nl",
    "sv",
    "no",
    "da",
}

MEDIUM_SUPPORT_LANGUAGES = {
    "ar",
    "bem",
    "hi",
    "tr",
    "ny",
    "sw",
    "toi",
    "id",
    "ms",
    "ru",
    "uk",
    "pl",
    "ro",
    "vi",
    "tl",
    "zh",
    "ja",
    "ko",
}

LANGUAGE_THRESHOLD_SCALE = {
    "high": 1.00,
    "medium": 0.96,
    "low": 0.92,
}

DEFAULT_AGE_POLICIES = (
    {
        "max_age": 12,
        "thresholds": {
            "profanity": 0.28,
            "violence": 0.35,
            "sexual_content": 0.20,
            "drug_use": 0.22,
            "overall": 0.25,
        },
    },
    {
        "max_age": 16,
        "thresholds": {
            "profanity": 0.45,
            "violence": 0.55,
            "sexual_content": 0.42,
            "drug_use": 0.45,
            "overall": 0.45,
        },
    },
    {
        "max_age": 150,
        "thresholds": {
            "profanity": 0.78,
            "violence": 0.82,
            "sexual_content": 0.78,
            "drug_use": 0.80,
            "overall": 0.78,
        },
    },
)

DEFAULT_OVERALL_WEIGHTS: Dict[str, float] = {
    "profanity": 0.35,
    "violence": 0.15,
    "sexual_content": 0.30,
    "drug_use": 0.20,
}


@dataclass(frozen=True)
class LanguageDetection:
    code: str = "und"
    name: str = "Unknown"
    confidence: float = 0.0
    support_level: str = "low"
    source: str = "unknown"


@dataclass(frozen=True)
class ModelCategoryAssessment:
    score: float
    evidence: List[str] = field(default_factory=list)
    rationale: str = ""


@dataclass(frozen=True)
class LexicalCategoryAssessment:
    score: float
    matched_terms: List[str] = field(default_factory=list)
    evidence_lines: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class CategoryResult:
    model_score: float
    lexical_score: float
    combined_score: float
    matched_terms: List[str] = field(default_factory=list)
    evidence_lines: List[str] = field(default_factory=list)
    model_rationale: str = ""


@dataclass(frozen=True)
class SongAnalysisResult:
    song_title: str
    artist_name: str
    child_age: int
    lines_analyzed: int
    language_code: str
    language_name: str
    language_confidence: float
    language_support_level: str
    language_source: str
    lexical_language: str
    threshold_scale: float
    appropriate: bool
    confidence: str
    model_name: str
    model_used: bool
    overall_risk: float
    thresholds: Dict[str, float]
    category_results: Dict[str, CategoryResult]
    warnings: List[str] = field(default_factory=list)


def validate_weights(weights: Mapping[str, float], categories: Sequence[str]) -> None:
    missing = [category for category in categories if category not in weights]
    if missing:
        raise ValueError(f"Missing overall weights for categories: {missing}")

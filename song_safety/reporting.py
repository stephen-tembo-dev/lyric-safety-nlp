from __future__ import annotations

from song_safety.domain import RISK_CATEGORIES, SongAnalysisResult


class ConsoleReporter:
    def print(self, result: SongAnalysisResult) -> None:
        status = "YES" if result.appropriate else "NO"

        print("\n" + "=" * 78)
        print(f"EXPLAINABLE SAFETY REPORT: '{result.song_title}' by {result.artist_name}")
        print(f"Target age: {result.child_age} | Appropriate: {status}")
        print(f"Model backend: {result.model_name}")
        print(
            f"Language: {result.language_name} ({result.language_code}) | "
            f"confidence={result.language_confidence:.2f} | "
            f"support={result.language_support_level} | source={result.language_source}"
        )
        print(
            f"Lexical dictionary: {result.lexical_language} | "
            f"threshold scale: {result.threshold_scale:.2f}"
        )
        print(
            f"Overall risk score: {result.overall_risk:.2f} "
            f"(threshold: {result.thresholds['overall']:.2f})"
        )

        if result.warnings:
            for warning in result.warnings:
                print(f"Warning: {warning}")

        print("=" * 78)

        for category in RISK_CATEGORIES:
            item = result.category_results[category]
            threshold = result.thresholds[category]
            flagged = item.combined_score >= threshold
            verdict = "FLAGGED" if flagged else "OK"

            print(
                f"{category.replace('_', ' ').title():16} {verdict:7} "
                f"score={item.combined_score:.2f} threshold={threshold:.2f}"
            )
            print(
                f"  model={item.model_score:.2f} | lexical={item.lexical_score:.2f} | "
                f"terms={', '.join(item.matched_terms) if item.matched_terms else 'none'}"
            )

            if item.model_rationale:
                print(f"  rationale: {item.model_rationale}")

            if item.evidence_lines:
                print("  evidence:")
                for line in item.evidence_lines:
                    print(f"    - {line}")

        print("=" * 78 + "\n")

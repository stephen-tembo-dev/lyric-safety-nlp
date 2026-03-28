from __future__ import annotations

import argparse
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, Iterable, Tuple

from song_safety.reporting import ConsoleReporter
from song_safety.service import SongSafetyAnalyzer, build_default_analyzer

DEFAULT_EXAMPLES: Tuple[Tuple[str, str, int], ...] = (

    ("pop that", "french montana", 17),
)

_ANALYZER: SongSafetyAnalyzer | None = None
_REPORTER = ConsoleReporter()


def get_analyzer() -> SongSafetyAnalyzer:
    global _ANALYZER
    if _ANALYZER is None:
        _ANALYZER = build_default_analyzer()
    return _ANALYZER


def analyze_song_for_child(
    song_title: str,
    artist_name: str,
    child_age: int,
    lyrics_override: str | None = None,
    print_report: bool = True,
) -> Dict[str, Any] | None:
    analyzer = get_analyzer()

    try:
        result = analyzer.analyze_song_for_child(
            song_title=song_title,
            artist_name=artist_name,
            child_age=child_age,
            lyrics_override=lyrics_override,
        )
    except Exception as exc:
        print(f"Error while analyzing song: {exc}\n")
        return None

    if print_report:
        _REPORTER.print(result)

    return asdict(result)


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Explainable song safety analyzer (Gemini + lexical).")
    parser.add_argument("--song", type=str, help="Song title")
    parser.add_argument("--artist", type=str, help="Artist name")
    parser.add_argument("--age", type=int, help="Target child age")
    parser.add_argument(
        "--lyrics-file",
        type=str,
        help="Optional path to a local text file with lyrics (bypasses online lyrics lookup).",
    )
    return parser


def run_examples(examples: Iterable[Tuple[str, str, int]]) -> None:
    for song, artist, age in examples:
        print(f"Fetching lyrics for '{song}' by {artist}...")
        result = analyze_song_for_child(song, artist, age, print_report=True)

        if result is None:
            continue

        lines = int(result.get("lines_analyzed", 0))
        print(f"Completed analysis for '{song}' ({lines} non-empty lines).")


def read_lyrics_file(file_path: str) -> str:
    path = Path(file_path)
    if not path.exists():
        raise ValueError(f"Lyrics file not found: {file_path}")
    if not path.is_file():
        raise ValueError(f"Lyrics path is not a file: {file_path}")
    return path.read_text(encoding="utf-8")


def main() -> None:
    parser = build_argument_parser()
    args = parser.parse_args()

    single_request = any([args.song, args.artist, args.age is not None, args.lyrics_file])
    if single_request:
        missing = [
            name
            for name, value in (("--song", args.song), ("--artist", args.artist), ("--age", args.age))
            if value is None
        ]
        if missing:
            parser.error(f"When running a single request, provide all fields: {', '.join(missing)}")

        lyrics_override = None
        if args.lyrics_file:
            try:
                lyrics_override = read_lyrics_file(args.lyrics_file)
            except Exception as exc:
                parser.error(str(exc))

        if lyrics_override is None:
            print(f"Fetching lyrics for '{args.song}' by {args.artist}...")
        else:
            print(f"Loading local lyrics from '{args.lyrics_file}'...")

        result = analyze_song_for_child(
            args.song,
            args.artist,
            args.age,
            lyrics_override=lyrics_override,
            print_report=True,
        )

        if result:
            lines = int(result.get("lines_analyzed", 0))
            print(f"Completed analysis for '{args.song}' ({lines} non-empty lines).")
        return

    run_examples(DEFAULT_EXAMPLES)


if __name__ == "__main__":
    main()

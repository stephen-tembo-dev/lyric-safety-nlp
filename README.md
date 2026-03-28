# Song Safety Analyzer

An explainable NLP project that evaluates whether song lyrics are appropriate for a target age.

It combines:
- Gemini-based semantic analysis
- Multilingual lexical rule-based scoring
- Language detection with confidence + support tiering
- Age-based risk thresholds
- Language-aware threshold calibration for low-resource scenarios
- Transparent evidence and rationale in the final report

## Quick Start

```bash
python -m venv venv
# PowerShell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python song_analyzer.py --song "Minefields" --artist "Faouzia" --age 12
```

## Project Structure

- `song_analyzer.py`: CLI entrypoint and backward-compatible `analyze_song_for_child(...)` function
- `song_safety/config.py`: runtime settings from environment variables
- `song_safety/clients.py`: LRCLIB lyrics client and Gemini API client
- `song_safety/scoring.py`: lexical scoring, hybrid score combination, and policy engine
- `song_safety/service.py`: orchestration service (`SongSafetyAnalyzer`)
- `song_safety/reporting.py`: console report renderer
- `song_safety/domain.py`: domain models and defaults
- `song_safety/language.py`: language detection heuristics and support-tier mapping

## Requirements

- Python 3.10+
- `requests`
- Internet access (for LRCLIB and Gemini API)
- Gemini API key

## Setup

### 1) Create and activate a virtual environment (recommended)

PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 2) Install dependencies

```bash
pip install -r requirements.txt
```

### 3) Configure Gemini credentials

Current terminal session only:

PowerShell:

```powershell
$env:GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
$env:GEMINI_MODEL = "gemini-2.0-flash"
```

macOS/Linux:

```bash
export GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
export GEMINI_MODEL="gemini-2.0-flash"
```

Persistent on Windows (new terminals):

```powershell
setx GEMINI_API_KEY "YOUR_GEMINI_API_KEY"
setx GEMINI_MODEL "gemini-2.0-flash"
```

Note: `setx` updates future shells. If you use it, open a new terminal after running it.

## Run

### Run built-in examples

```bash
python song_analyzer.py
```

### Analyze one song

```bash
python song_analyzer.py --song "Minefields" --artist "Faouzia" --age 12
```

### Analyze with local lyrics file (recommended when catalog lookup fails)

```bash
python song_analyzer.py --song "Kale Naleka" --artist "Jae Cash" --age 15 --lyrics-file "lyrics\\kale_naleka.txt"
```

## Programmatic Usage

```python
from song_analyzer import analyze_song_for_child

result = analyze_song_for_child("Minefields", "Faouzia", 12, print_report=True)
print(result["appropriate"])
```

## Output

The console report includes:
- Overall risk score and age threshold
- Detected language, detection confidence, and support tier
- Lexical dictionary used and threshold scaling factor
- Per-category scores (`profanity`, `violence`, `sexual_content`, `drug_use`)
- Model score, lexical score, and combined score
- Evidence lines and Gemini rationale
- Fallback warnings if Gemini is unavailable

Example output:

```text
==============================================================================
EXPLAINABLE SAFETY REPORT: 'Minefields' by Faouzia
Target age: 12 | Appropriate: YES
Model backend: gemini-2.0-flash
Language: English (en) | confidence=0.90 | support=high | source=gemini
Lexical dictionary: en | threshold scale: 1.00
Overall risk score: 0.12 (threshold: 0.25)
...
==============================================================================
```

## Multilingual Notes

- The analyzer first attempts language detection via Gemini, then can fall back to a heuristic detector.
- Lexical scoring is language-aware for selected languages (`en`, `es`, `fr`, `pt`, `sw`, `bem`, `ny`, `toi`).
- Zambia-focused coverage is included for:
  - English (`en`)
  - Bemba (`bem`)
  - Nyanja/Chichewa (`ny`)
  - Tonga Zambia (`toi`)
- For unsupported languages, lexical scoring may fall back or be unavailable, and the report will warn you.
- Thresholds are automatically scaled by language support tier and language-detection confidence.

## Troubleshooting

### `Missing GEMINI_API_KEY`

- Set `GEMINI_API_KEY` in your current shell.
- If you used `setx`, open a new terminal.

### `ModuleNotFoundError: No module named 'requests'`

Install dependencies in the same Python environment you use to run the script:

```bash
pip install -r requirements.txt
```

### Gemini unavailable during run

The analyzer automatically falls back to lexical-only scoring and prints a warning.

### Song exists but lookup still fails

Lyrics databases are incomplete, especially for regional catalogs. Use `--lyrics-file` to analyze local lyrics text directly.

## Limitations And Responsible Use

- This tool is decision support, not definitive safety certification.
- Results can be wrong for slang, code-switching, metaphor, sarcasm, or missing context.
- Lyrics providers are incomplete, especially for regional catalogs.
- For sensitive/high-stakes decisions, use human review alongside this tool.
- Do not commit API keys or secrets to source control.

## License

This project is licensed under the MIT License. See `LICENSE`.

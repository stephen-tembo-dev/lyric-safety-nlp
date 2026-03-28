from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass


DEFAULT_GEMINI_MODEL = "gemini-2.0-flash"


@dataclass(frozen=True)
class AnalyzerSettings:
    gemini_api_key: str | None
    gemini_model: str = DEFAULT_GEMINI_MODEL
    gemini_timeout_seconds: int = 60
    lyrics_timeout_seconds: int = 20
    prompt_max_lines: int = 500
    prompt_max_chars: int = 28000

    @classmethod
    def from_environment(cls) -> "AnalyzerSettings":
        api_key = _read_env_or_windows_user("GEMINI_API_KEY")
        model = _read_env_or_windows_user("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
        return cls(gemini_api_key=api_key, gemini_model=model)


def _read_env_or_windows_user(name: str) -> str | None:
    value = os.getenv(name, "").strip()
    if value:
        return value

    if os.name != "nt":
        return None

    try:
        cmd = f"[Environment]::GetEnvironmentVariable('{name}','User')"
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        user_value = result.stdout.strip()
        if user_value:
            os.environ[name] = user_value
            return user_value
    except Exception:
        return None

    return None

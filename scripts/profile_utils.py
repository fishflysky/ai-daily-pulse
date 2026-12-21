#!/usr/bin/env python3
"""Zero-dependency lightweight YAML subset loader for user-profile.local.yaml."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any


def load_dotenv(env_path: str | Path | None = None) -> None:
    """Zero-dependency .env loader (never overrides already-set environment variables)."""
    candidates = [Path(env_path)] if env_path else [Path(".env"), Path(__file__).resolve().parent.parent / ".env"]
    for p in candidates:
        if not p.is_file():
            continue
        for raw_line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            key = k.strip()
            val = v.strip().strip('"').strip("'")
            if key and key not in os.environ and val:
                os.environ[key] = val
        break


def parse_simple_yaml(text: str) -> dict[str, Any]:
    """Parse flat key: value and key:\n  - item YAML without PyYAML."""
    data: dict[str, Any] = {}
    current_list_key: str | None = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("- ") and current_list_key is not None:
            val = line[2:].strip().strip('"').strip("'")
            if val:
                data[current_list_key].append(val)
            continue
        if ":" in line:
            key, val_raw = line.split(":", 1)
            key = key.strip()
            val = val_raw.strip()
            if val == "" or val == "[]":
                data[key] = []
                current_list_key = key
            else:
                current_list_key = None
                # Remove inline comments outside quotes
                if val.startswith(('"', "'")):
                    quote = val[0]
                    end_idx = val.find(quote, 1)
                    val = val[1:end_idx] if end_idx != -1 else val.strip(quote)
                else:
                    val = val.split("#", 1)[0].strip()
                data[key] = val
    return data


def load_user_profile(profile_path: str | Path | None = None) -> dict[str, Any]:
    """Load local personal profile if present; otherwise return empty dict."""
    candidates: list[Path] = []
    if profile_path:
        candidates.append(Path(profile_path))
    else:
        candidates.append(Path("config/user-profile.local.yaml"))

    for path in candidates:
        if path.exists():
            return parse_simple_yaml(path.read_text(encoding="utf-8"))
    return {}

"""Configuration loader for Homeschool Agent Starter."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT_DIR / "config"
PROMPTS_DIR = ROOT_DIR / "prompts"
DATA_DIR = ROOT_DIR / "data"
SECRETS_DIR = ROOT_DIR / "secrets"

DB_PATH = Path(os.environ.get("SCHOOL_DB_PATH") or (DATA_DIR / "school_agent.db"))
SCHED_LOG_PATH = DATA_DIR / "schedule.jsonl"
SCHED_OFF_PATH = DATA_DIR / "SCHED_OFF"

HOST = os.environ.get("SCHOOL_APP_HOST", "127.0.0.1")
PORT = int(os.environ.get("SCHOOL_APP_PORT", "18290"))
PUBLIC_URL = os.environ.get("SCHOOL_PUBLIC_URL", "http://127.0.0.1:18290").rstrip("/")


def _load_json(primary: Path, fallback: Path, default: Any) -> Any:
    for path in (primary, fallback):
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    return default


def load_courses_config() -> dict[str, Any]:
    return _load_json(CONFIG_DIR / "courses.json", CONFIG_DIR / "courses.example.json", {"courses": []})


def load_breaks() -> list[dict[str, str]]:
    return _load_json(CONFIG_DIR / "breaks.json", CONFIG_DIR / "breaks.example.json", [])


def load_family_roles() -> dict[str, Any]:
    return _load_json(CONFIG_DIR / "family_roles.json", CONFIG_DIR / "family_roles.example.json", {"allowlist": {}})


def load_prompt(name: str, replacements: dict[str, str] | None = None) -> str:
    text = (PROMPTS_DIR / name).read_text(encoding="utf-8")
    cfg = load_courses_config()
    vals = {
        "STUDENT_NAME": str(cfg.get("student_name") or "Student"),
        "GRADE_LEVEL": str(cfg.get("grade_level") or "Middle School"),
        "SCHOOL_NAME": str(cfg.get("school_name") or "Your School"),
    }
    if replacements:
        vals.update(replacements)
    for key, val in vals.items():
        text = text.replace("{{" + key + "}}", val)
    return text

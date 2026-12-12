#!/usr/bin/env python3
"""Starter Canvas LMS REST sync -> deterministic 7-state classifier -> SQLite snapshot.

Supports either a Canvas API token (`CANVAS_API_TOKEN`) or a local sample mode (`--demo`)
so you can test the entire pipeline before plugging in real school credentials.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import classifier, config
from app.db import SchoolDB, utc_now


def fetch_canvas_json(base_url: str, token: str, path: str) -> Any:
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}{path}",
        headers={"Authorization": f"Bearer {token}", "User-Agent": "HomeschoolAgentStarter/1.0"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_demo_assignments() -> list[dict[str, Any]]:
    now = dt.datetime.now(dt.timezone.utc)
    return [
        {
            "id": 5001,
            "course_id": 1001,
            "course_short": "Math",
            "name": "Lesson 14 Practice Quiz",
            "points_possible": 20,
            "submission_types": ["online_quiz"],
            "due_at": (now + dt.timedelta(days=1)).isoformat(),
            "submission": {"workflow_state": "unsubmitted"},
        },
        {
            "id": 5002,
            "course_id": 1002,
            "course_short": "History",
            "name": "IN CLASS Bellringer Week 8",
            "points_possible": 10,
            "submission_types": ["online_text_entry"],
            "due_at": (now - dt.timedelta(days=1)).isoformat(),
            "submission": {"workflow_state": "unsubmitted", "missing": True},
        },
        {
            "id": 5003,
            "course_id": 1003,
            "course_short": "English",
            "name": "NoRedInk Comma Practice",
            "points_possible": 15,
            "submission_types": ["external_tool"],
            "due_at": (now + dt.timedelta(days=2)).isoformat(),
            "submission": {"workflow_state": "unsubmitted"},
        },
        {
            "id": 5004,
            "course_id": 1004,
            "course_short": "Science",
            "name": "Lab Safety Check",
            "points_possible": 10,
            "submission_types": ["online_quiz"],
            "due_at": (now + dt.timedelta(days=1)).isoformat(),
            "submission": {
                "workflow_state": "graded",
                "score": 10,
                "submitted_at": (now - dt.timedelta(hours=3)).isoformat(),
            },
        },
    ]


def run_sync(db: SchoolDB, *, demo: bool = False) -> dict[str, Any]:
    cfg = config.load_courses_config()
    base_url = os.environ.get("CANVAS_BASE_URL") or cfg.get("canvas_base_url", "https://school.instructure.com")
    token = os.environ.get("CANVAS_API_TOKEN", "").strip()
    overrides = db.get_paper_overrides()

    raw_items: list[dict[str, Any]] = []
    courses_summary: dict[str, dict[str, Any]] = {}

    if demo or not token:
        raw_items = build_demo_assignments()
        for c in cfg.get("courses", []):
            courses_summary[str(c["id"])] = {"short": c["short"], "current_score": 92.0, "graded_count": 4}
    else:
        for c in cfg.get("courses", []):
            cid = c["id"]
            items = fetch_canvas_json(base_url, token, f"/api/v1/courses/{cid}/assignments?include[]=submission&per_page=100")
            for item in items:
                item["course_id"] = cid
                item["course_short"] = c["short"]
                raw_items.append(item)
            courses_summary[str(cid)] = {"short": c["short"], "current_score": None, "graded_count": 0}

    classified = [
        classifier.classify_assignment(item, canvas_base_url=base_url, paper_overrides=overrides)
        for item in raw_items
    ]
    snap = {
        "synced_at": utc_now(),
        "lms_ok": True,
        "demo": demo or not token,
        "courses": courses_summary,
        "assignments": classified,
        "wins": classifier.extract_wins(classified),
    }
    db.save_snapshot(snap)
    return snap


def main() -> None:
    p = argparse.ArgumentParser(description="Sync LMS assignments into the deterministic 7-state classifier.")
    p.add_argument("--demo", action="store_true", help="Run with sample assignments (no LMS token needed)")
    args = p.parse_args()
    snap = run_sync(SchoolDB(), demo=args.demo)
    print(json.dumps({
        "synced_at": snap["synced_at"],
        "demo": snap["demo"],
        "total": len(snap["assignments"]),
        "online_open": sum(1 for a in snap["assignments"] if a["category"] == classifier.CAT_ONLINE_OPEN),
        "in_class_filtered": sum(1 for a in snap["assignments"] if a["category"] == classifier.CAT_IN_CLASS),
        "wins": len(snap["wins"]),
    }, indent=2))


if __name__ == "__main__":
    main()

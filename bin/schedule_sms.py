#!/usr/bin/env python3
"""Break-aware scheduled parent check-ins (morning rundown, midday progress diff, EOD wrap).

Features:
- Automatically skips official school break dates in config/breaks.json.
- 1-step pause switch: `touch data/SCHED_OFF` (resume with `rm data/SCHED_OFF`).
- Pluggable notifier: wire to iMessage, Twilio, Pushover, Discord, or email in `send_notification()`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import classifier, config
from app.db import SchoolDB, utc_now


def _log(entry: dict[str, Any]) -> None:
    config.SCHED_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with config.SCHED_LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": utc_now(), **entry}) + "\n")


def build_morning_message(snap: dict[str, Any], student_name: str, now_local: dt.datetime) -> str:
    day = now_local.strftime("%a %b %d")
    if not snap.get("lms_ok"):
        return f"{student_name} {day}: LMS session needs sign-in before live assignments can sync."
    courses = snap.get("courses") or {}
    grades = [f"{c['short'][:4]} {c['current_score']:.0f}%" for c in courses.values() if c.get("current_score") is not None]
    asgns = snap.get("assignments") or []
    open_online = [a for a in asgns if a["category"] == classifier.CAT_ONLINE_OPEN]
    unver = [a for a in asgns if a["category"] == classifier.CAT_EXTERNAL_UNVERIFIED]
    retakes = [a for a in asgns if a.get("retake_eligible")]
    wins = snap.get("wins") or []

    open_titles = ", ".join(f"{a['course_short']} {a['title'][:22]}" for a in open_online[:3]) or "none"
    win_str = f" Win: {wins[0]['course_short']} {wins[0]['title'][:24]}." if wins else ""
    retake_str = f" Top retake: {retakes[0]['course_short']} {retakes[0]['title'][:20]}." if retakes else ""
    unver_str = f" {len(unver)} ext unverified." if unver else ""
    return (
        f"{student_name} {day}: {' | '.join(grades) or 'grades pending'}. "
        f"Open online ({len(open_online)}): {open_titles}.{unver_str}{retake_str}{win_str}"
    )


def build_progress_message(snap: dict[str, Any], student_name: str, now_local: dt.datetime, label: str, tz: ZoneInfo) -> str:
    day = now_local.strftime("%a %b %d")
    today_str = now_local.date().isoformat()
    asgns = snap.get("assignments") or []
    done_today = []
    for a in asgns:
        sub_dt = classifier.parse_iso(a.get("submitted_at"), tz=tz)
        if sub_dt and sub_dt.date().isoformat() == today_str:
            sc = f" ({a['score']}/{a['points_possible']})" if a.get("score") is not None else " (submitted)"
            done_today.append(f"{a['course_short']} {a['title'][:22]}{sc}")
    open_online = [a for a in asgns if a["category"] == classifier.CAT_ONLINE_OPEN]
    done_str = ", ".join(done_today[:4]) if done_today else "none shown in LMS yet"
    open_str = ", ".join(f"{a['course_short']} {a['title'][:20]}" for a in open_online[:3]) or "none"
    return f"{student_name} {day} {label}: Done today ({len(done_today)}): {done_str}. Still open online ({len(open_online)}): {open_str}."


def send_notification(body: str, *, dry_run: bool = False) -> dict[str, Any]:
    """Replace this stub with your preferred notification transport (iMessage, Twilio, Pushover, etc.)."""
    if dry_run:
        return {"ok": True, "dry_run": True, "body": body}
    return {"ok": True, "dry_run": False, "transport": "stdout", "body": body}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["morning", "midday", "eod"])
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--ignore-break", action="store_true")
    args = p.parse_args()

    if config.SCHED_OFF_PATH.exists() and not args.dry_run:
        _log({"mode": args.mode, "skipped": "SCHED_OFF"})
        print("Skipped: data/SCHED_OFF is present")
        return

    cfg = config.load_courses_config()
    tz = ZoneInfo(cfg.get("timezone") or "America/Denver")
    now_local = dt.datetime.now(tz)
    brk = classifier.check_school_break(now_local.date(), config.load_breaks())
    if brk and not args.ignore_break:
        _log({"mode": args.mode, "skipped": f"school_break:{brk['name']}"})
        print(f"Skipped: {brk['name']} ({brk['start']} to {brk['end']})")
        return

    db = SchoolDB()
    snap = db.latest_snapshot() or {"lms_ok": False, "assignments": [], "courses": {}, "wins": []}
    student_name = str(cfg.get("student_name") or "Student")

    if args.mode == "morning":
        body = build_morning_message(snap, student_name, now_local)
    elif args.mode == "midday":
        body = build_progress_message(snap, student_name, now_local, "12pm check", tz)
    else:
        body = build_progress_message(snap, student_name, now_local, "4pm wrap", tz)

    res = send_notification(body, dry_run=args.dry_run)
    _log({"mode": args.mode, "dry_run": args.dry_run, "body": body})
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()

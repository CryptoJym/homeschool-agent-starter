"""Deterministic 7-state school assignment classifier, retake ranker, and wins extractor.

Core design pattern:
Run deterministic classification in Python BEFORE any LLM sees LMS data.
This prevents hallucinations like calling in-class bellringers, paper worksheets,
future-locked modules, or lagging external LTI tools "missing homework."
"""
from __future__ import annotations

import datetime as dt
import re
from typing import Any
from zoneinfo import ZoneInfo

DEFAULT_TZ = ZoneInfo("America/Denver")

# Hard classification states
CAT_ONLINE_OPEN = "online_open"
CAT_SUBMITTED = "submitted"
CAT_IN_CLASS = "in_class_inconclusive"
CAT_PAPER = "paper_not_visible"
CAT_EXTERNAL_UNVERIFIED = "external_tool_unverified"
CAT_LOCKED = "locked_upcoming"
CAT_PARENT_DONE = "parent_confirmed_done"
CAT_ZERO_PT_NOOP = "zero_point_noop"

IN_CLASS_PATTERNS = re.compile(
    r"(?i)\b(in\s*-?\s*class|bell\s*-?\s*ringer|class\s+participation|in\s+class\s+participation|"
    r"spelling\s+test|spelling\s+pre-?test|warm\s*-?\s*up)\b"
)
AT_HOME_PATTERN = re.compile(r"(?i)\b(at\s*-?\s*home)\b")
ZERO_PT_NOOP_PATTERN = re.compile(r"(?i)\b(catch\s*-?\s*up|check\s*-?\s*in\s+day)\b")
EXTERNAL_TOOL_HINTS = ("noredink", "nri ", "stemscopes", "stemscopedia", "tuva", "phet", "ixl", "khan")
PAPER_TITLE_HINTS = re.compile(
    r"(?i)\b(daily\s+prompt|writing\s+prompt\s*#|prompt\s*#|word\s+search|practice\s+test|"
    r"worksheet\s+[a-z]?\d+|ws\s+[a-z]?\d+|poster\s+project)\b"
)


def parse_iso(ts: str | None, tz: ZoneInfo = DEFAULT_TZ) -> dt.datetime | None:
    if not ts:
        return None
    s = str(ts).strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        d = dt.datetime.fromisoformat(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=dt.timezone.utc)
        return d.astimezone(tz)
    except ValueError:
        return None


def norm_title(title: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", (title or "").lower())).strip()


def _matches_override(assignment: dict[str, Any], overrides: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    aid = str(assignment.get("id") or "")
    cid = str(assignment.get("course_id") or "")
    if cid and aid and f"canvas:{cid}:{aid}" in overrides:
        return overrides[f"canvas:{cid}:{aid}"]
    nt = norm_title(str(assignment.get("name") or assignment.get("title") or ""))
    for key, ov in overrides.items():
        if key.startswith("title:"):
            needle = norm_title(key[6:])
            if needle and needle in nt:
                return ov
    return None


def classify_assignment(
    raw: dict[str, Any],
    *,
    now: dt.datetime | None = None,
    tz: ZoneInfo = DEFAULT_TZ,
    canvas_base_url: str = "https://school.instructure.com",
    paper_overrides: dict[str, dict[str, Any]] | None = None,
    external_verifications: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Deterministically classify one LMS assignment into a safe state."""
    now_local = now.astimezone(tz) if now else dt.datetime.now(tz)
    overrides = paper_overrides or {}
    ext_map = external_verifications or {}

    course_id = int(raw.get("course_id") or 0)
    aid = int(raw.get("id") or 0)
    title = str(raw.get("name") or raw.get("title") or "").strip()
    html_url = str(raw.get("html_url") or f"{canvas_base_url.rstrip('/')}/courses/{course_id}/assignments/{aid}")
    points = raw.get("points_possible")
    submission_types = list(raw.get("submission_types") or [])
    sub = raw.get("submission") or {}
    workflow = str(sub.get("workflow_state") or "unsubmitted").lower()
    score = sub.get("score")
    submitted_at = sub.get("submitted_at")
    excused = bool(sub.get("excused"))
    missing_flag = bool(sub.get("missing"))
    late_flag = bool(sub.get("late"))
    attempt = sub.get("attempt") or 0
    allowed_attempts = raw.get("allowed_attempts")

    due_dt = parse_iso(raw.get("due_at"), tz=tz)
    unlock_dt = parse_iso(raw.get("unlock_at"), tz=tz)
    lock_dt = parse_iso(raw.get("lock_at"), tz=tz)
    locked_for_user = bool(raw.get("locked_for_user"))

    dom = raw.get("dom_probe") or {}
    dom_button = dom.get("submit_button_text")
    dom_has_button = dom.get("has_submit_button")

    comments = [
        {
            "author": c.get("author_name") or "Teacher",
            "created_at": c.get("created_at") or "",
            "comment": str(c.get("comment")).strip(),
        }
        for c in (sub.get("submission_comments") or [])
        if isinstance(c, dict) and (c.get("comment") or "").strip()
    ]

    has_in_class_label = bool(IN_CLASS_PATTERNS.search(title)) and not bool(AT_HOME_PATTERN.search(title))
    is_paper_type = (
        set(submission_types).issubset({"on_paper", "none", "not_graded", "attendance"})
        or (not submission_types and bool(PAPER_TITLE_HINTS.search(title)))
    )
    is_external = (
        "external_tool" in submission_types
        or any(h in title.lower() for h in EXTERNAL_TOOL_HINTS)
    )
    is_zero_noop = (points == 0 or points == 0.0) and bool(ZERO_PT_NOOP_PATTERN.search(title))
    is_future_locked = (
        (unlock_dt is not None and unlock_dt > now_local)
        or (locked_for_user and (lock_dt is None or lock_dt > now_local))
    )
    is_past_locked = locked_for_user and (lock_dt is not None and lock_dt <= now_local)

    has_submitted = (
        excused
        or bool(submitted_at)
        or workflow in ("submitted", "pending_review")
        or (workflow == "graded" and score is not None and (float(score) > 0 or not missing_flag))
    )
    is_zero_missing_unsubmitted = (
        not submitted_at
        and not excused
        and score is not None
        and float(score) == 0.0
        and (missing_flag or workflow == "graded")
    )
    if is_zero_missing_unsubmitted:
        has_submitted = False

    ext_key = f"canvas:{course_id}:{aid}"
    ext_check = ext_map.get(ext_key)

    is_open_external_zero = (
        is_external
        and not excused
        and not is_past_locked
        and not is_future_locked
        and points is not None
        and float(points) > 0
        and score is not None
        and float(score) == 0.0
    )
    if is_open_external_zero:
        has_submitted = False

    ov = _matches_override(raw, overrides)

    category: str
    reason: str
    student_safe_actionable = False

    if is_zero_noop:
        category = CAT_ZERO_PT_NOOP
        reason = "0-point catch-up / non-submission placeholder."
    elif ov and not has_submitted:
        category = CAT_PARENT_DONE
        reason = f"Confirmed done on paper ({ov.get('confirmed_by', 'parent')})."
    elif has_submitted:
        category = CAT_SUBMITTED
        if excused:
            reason = "Excused in LMS."
        elif score is not None and points:
            reason = f"Graded {score}/{points}."
        elif submitted_at:
            reason = f"Submitted {submitted_at}."
        else:
            reason = f"Status: {workflow}."
    elif is_future_locked:
        category = CAT_LOCKED
        unlock_str = unlock_dt.strftime("%a %b %d") if unlock_dt else "later"
        reason = f"Not open yet (unlocks {unlock_str}). Never treat as missing."
    elif has_in_class_label:
        category = CAT_IN_CLASS
        reason = "In-class item: LMS status is inconclusive. Never mark undone or send to student."
    elif is_paper_type:
        category = CAT_PAPER
        reason = "Paper submission: LMS cannot verify completion until teacher grades it."
    elif is_external:
        ext_detail = str((ext_check or {}).get("detail") or "").strip()
        if ext_check and ext_check.get("status") == "completed":
            category = CAT_SUBMITTED
            reason = ext_detail or f"Verified completed in {ext_check.get('tool', 'external tool')}."
        elif ext_check and ext_check.get("status") == "incomplete" and not is_past_locked:
            category = CAT_ONLINE_OPEN
            student_safe_actionable = True
            reason = ext_detail or f"Verified incomplete inside {ext_check.get('tool', 'external tool')}."
        elif is_open_external_zero:
            category = CAT_EXTERNAL_UNVERIFIED
            reason = f"External tool graded 0/{points} while open; verify inside external tool."
        else:
            category = CAT_EXTERNAL_UNVERIFIED
            reason = "External tool may lag syncing to LMS; verify directly inside the tool."
    elif is_past_locked:
        category = CAT_PAPER if is_paper_type else CAT_EXTERNAL_UNVERIFIED
        reason = f"Locked as of {lock_dt.strftime('%b %d') if lock_dt else 'past lock date'}; ask teacher about makeup."
    else:
        if dom_has_button is False:
            category = CAT_EXTERNAL_UNVERIFIED
            reason = "Page loaded with no active submit/quiz button."
        else:
            category = CAT_ONLINE_OPEN
            student_safe_actionable = True
            reason = f"Verified open online (button: {dom_button})." if dom_button else (
                f"Open online ({', '.join(submission_types) or 'online'})."
            )

    retake_eligible = False
    retake_note = ""
    potential_gain_pts = 0.0
    if points and float(points) > 0 and not is_future_locked and not is_past_locked and not has_in_class_label:
        pts_f = float(points)
        if category == CAT_SUBMITTED and score is not None and not excused:
            sc_f = float(score)
            pct = (sc_f / pts_f) * 100.0
            attempts_left = (
                allowed_attempts == -1
                or (isinstance(allowed_attempts, int) and allowed_attempts > 1 and int(attempt) < allowed_attempts)
            )
            if pct < 85.0 and attempts_left:
                retake_eligible = True
                potential_gain_pts = round(pts_f - sc_f, 2)
                rem = "unlimited" if allowed_attempts == -1 else f"{int(allowed_attempts) - int(attempt)} left"
                retake_note = f"Scored {score}/{points} ({pct:.0f}%), attempts remaining: {rem}."
        elif category == CAT_ONLINE_OPEN and is_zero_missing_unsubmitted:
            retake_eligible = True
            potential_gain_pts = pts_f
            retake_note = f"Currently 0/{points} with online submit still open."

    return {
        "assignment_key": f"canvas:{course_id}:{aid}",
        "course_id": course_id,
        "assignment_id": aid,
        "course_short": raw.get("course_short") or str(course_id),
        "title": title,
        "html_url": html_url,
        "points_possible": points,
        "score": score,
        "workflow_state": workflow,
        "submission_types": submission_types,
        "due_at": raw.get("due_at"),
        "due_local": due_dt.strftime("%a %b %d, %I:%M %p") if due_dt else "No due date",
        "submitted_at": submitted_at,
        "missing_flag": missing_flag,
        "late_flag": late_flag,
        "excused": excused,
        "attempt": attempt,
        "allowed_attempts": allowed_attempts,
        "category": category,
        "reason": reason,
        "student_safe_actionable": student_safe_actionable,
        "comments": comments,
        "retake_eligible": retake_eligible,
        "retake_note": retake_note,
        "potential_gain_pts": potential_gain_pts,
    }


def extract_wins(
    classified: list[dict[str, Any]],
    *,
    days: int = 10,
    now: dt.datetime | None = None,
    tz: ZoneInfo = DEFAULT_TZ,
) -> list[dict[str, Any]]:
    """Surface concrete wins (strong scores, early/on-time submissions, retake effort)."""
    now_local = now.astimezone(tz) if now else dt.datetime.now(tz)
    cutoff = now_local - dt.timedelta(days=days)
    wins: list[dict[str, Any]] = []
    for item in classified:
        if item["category"] != CAT_SUBMITTED or item.get("excused"):
            continue
        sub_dt = parse_iso(item.get("submitted_at"), tz=tz)
        due_dt = parse_iso(item.get("due_at"), tz=tz)
        score = item.get("score")
        pts = item.get("points_possible")
        recent = sub_dt is not None and sub_dt >= cutoff
        if not recent:
            continue
        badges = []
        if score is not None and pts and float(pts) > 0:
            pct = (float(score) / float(pts)) * 100.0
            if pct >= 85.0:
                badges.append(f"Strong score {score}/{pts} ({pct:.0f}%)")
        if sub_dt and due_dt and sub_dt < due_dt - dt.timedelta(hours=12):
            badges.append("Submitted early")
        elif not item.get("late_flag"):
            badges.append("Submitted on time")
        if (item.get("attempt") or 0) > 1 or "retake" in item["title"].lower():
            badges.append("Retake / Redo effort")
        if badges:
            wins.append({
                "course_short": item["course_short"],
                "title": item["title"],
                "score": score,
                "points_possible": pts,
                "submitted_at": item.get("submitted_at"),
                "badges": badges,
                "html_url": item["html_url"],
            })
    wins.sort(key=lambda x: x.get("submitted_at") or "", reverse=True)
    return wins[:12]


def check_school_break(date_local: dt.date, breaks: list[dict[str, str]]) -> dict[str, str] | None:
    iso = date_local.isoformat()
    for b in breaks:
        if b["start"] <= iso <= b["end"]:
            return b
    return None

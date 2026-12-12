"""Build role-scoped LLM context blocks (Parent full view vs Student do-only view)."""
from __future__ import annotations

from typing import Any

from app import classifier


def build_parent_context(snap: dict[str, Any]) -> str:
    """Rich parent context: wins first, grades with counts, verified open online, external unverified, retakes."""
    lines: list[str] = ["## Live School Snapshot (Parent View)"]
    wins = snap.get("wins") or []
    if wins:
        lines.append("\n### Recent Wins")
        for w in wins[:6]:
            lines.append(f"- {w['course_short']}: {w['title']} ({', '.join(w['badges'])})")

    courses = snap.get("courses") or {}
    if courses:
        lines.append("\n### Course Grades")
        for c in courses.values():
            score = f"{c['current_score']:.1f}%" if c.get("current_score") is not None else "Pending"
            graded = c.get("graded_count", "?")
            lines.append(f"- {c['short']}: {score} ({graded} graded items)")

    asgns = snap.get("assignments") or []
    open_online = [a for a in asgns if a["category"] == classifier.CAT_ONLINE_OPEN]
    ext_unver = [a for a in asgns if a["category"] == classifier.CAT_EXTERNAL_UNVERIFIED]
    retakes = sorted(
        [a for a in asgns if a.get("retake_eligible")],
        key=lambda x: x.get("potential_gain_pts", 0),
        reverse=True,
    )

    lines.append(f"\n### Verified Open Online ({len(open_online)})")
    for a in open_online:
        lines.append(f"- [{a['course_short']}] {a['title']} (Due: {a['due_local']}) -> {a['html_url']}")

    if ext_unver:
        lines.append(f"\n### External Tool Unverified ({len(ext_unver)})")
        for a in ext_unver:
            lines.append(f"- [{a['course_short']}] {a['title']}: {a['reason']}")

    if retakes:
        lines.append(f"\n### High-ROI Retakes / Makeups ({len(retakes)})")
        for a in retakes[:5]:
            lines.append(f"- [{a['course_short']}] {a['title']}: {a['retake_note']} (+{a['potential_gain_pts']} pts)")

    return "\n".join(lines)


def build_student_context(snap: dict[str, Any]) -> str:
    """Strict student-safe context: ONLY verified online open items. Zero grades, zeroes, or parent notes."""
    asgns = [a for a in (snap.get("assignments") or []) if a.get("student_safe_actionable")]
    lines: list[str] = ["## Next Up Online (Student Study Coach View)"]
    if not asgns:
        lines.append("- No open online assignments right now. Great job staying caught up!")
    else:
        for a in asgns:
            lines.append(f"- [{a['course_short']}] {a['title']} (Due: {a['due_local']}) -> {a['html_url']}")
    return "\n".join(lines)

"""Unit tests for the deterministic 7-state school assignment classifier."""
from __future__ import annotations

import datetime as dt
import unittest
from zoneinfo import ZoneInfo

from app import classifier

MT = ZoneInfo("America/Denver")


class ClassifierTests(unittest.TestCase):
    def test_in_class_never_marked_undone(self) -> None:
        res = classifier.classify_assignment(
            {
                "id": 1,
                "course_id": 1002,
                "course_short": "History",
                "name": "IN CLASS Bellringer Week 4",
                "points_possible": 10,
                "submission_types": ["online_text_entry"],
                "submission": {"workflow_state": "unsubmitted", "missing": True},
            }
        )
        self.assertEqual(res["category"], classifier.CAT_IN_CLASS)
        self.assertFalse(res["student_safe_actionable"])

    def test_paper_override_wins_over_missing(self) -> None:
        res = classifier.classify_assignment(
            {
                "id": 2,
                "course_id": 1001,
                "course_short": "Math",
                "name": "Worksheet E61",
                "points_possible": 10,
                "submission_types": ["on_paper"],
                "submission": {"workflow_state": "unsubmitted", "missing": True},
            },
            paper_overrides={"title:worksheet e61": {"confirmed_by": "Parent"}},
        )
        self.assertEqual(res["category"], classifier.CAT_PARENT_DONE)
        self.assertFalse(res["student_safe_actionable"])

    def test_external_tool_zero_stays_unverified(self) -> None:
        res = classifier.classify_assignment(
            {
                "id": 3,
                "course_id": 1003,
                "course_short": "English",
                "name": "NoRedInk Growth Quiz",
                "points_possible": 20,
                "submission_types": ["external_tool"],
                "submission": {"workflow_state": "graded", "score": 0, "submitted_at": "2026-10-01T12:00:00Z"},
            }
        )
        self.assertEqual(res["category"], classifier.CAT_EXTERNAL_UNVERIFIED)

    def test_open_online_is_student_safe_actionable(self) -> None:
        res = classifier.classify_assignment(
            {
                "id": 4,
                "course_id": 1001,
                "course_short": "Math",
                "name": "Lesson 12 Online Check",
                "points_possible": 15,
                "submission_types": ["online_quiz"],
                "submission": {"workflow_state": "unsubmitted"},
            }
        )
        self.assertEqual(res["category"], classifier.CAT_ONLINE_OPEN)
        self.assertTrue(res["student_safe_actionable"])

    def test_break_detection(self) -> None:
        breaks = [{"name": "Winter Break", "start": "2026-12-21", "end": "2027-01-01"}]
        self.assertIsNotNone(classifier.check_school_break(dt.date(2026, 12, 24), breaks))
        self.assertIsNone(classifier.check_school_break(dt.date(2026, 12, 15), breaks))


if __name__ == "__main__":
    unittest.main()

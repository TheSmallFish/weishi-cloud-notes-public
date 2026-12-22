"""Check outstanding work independently of the database and of course-wide counts."""
from datetime import datetime, timezone
from types import SimpleNamespace
import unittest

from app.labs.planning import report_owed


class ReportOwedTests(unittest.TestCase):
    def test_first_submission(self):
        course = SimpleNamespace(archived_at=None)
        for state in (None, "draft", "submitted", "reviewing", "graded", "returned"):
            with self.subTest(state=state):
                self.assertEqual(report_owed(course, "published", None, True, False, state), state in (None, "draft"))

    def test_excluded_members_and_tasks(self):
        now = datetime.now(timezone.utc)
        defaults = dict(course=SimpleNamespace(archived_at=None), task_status="published",
                        left_at=None, enabled=True, exempt=False, report_state="draft")
        for change in (dict(course=SimpleNamespace(archived_at=now)), dict(left_at=now), dict(enabled=False),
                       dict(exempt=True), dict(task_status="draft"), dict(task_status="withdrawn")):
            with self.subTest(change=change):
                self.assertFalse(report_owed(**{**defaults, **change}))


if __name__ == "__main__":
    unittest.main()

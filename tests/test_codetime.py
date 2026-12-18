import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.codetime import (
    IDLE_SECONDS,
    Session,
    Watcher,
    infer_language,
    merge_sessions,
    read_sessions,
)


class SessionMergeTests(unittest.TestCase):
    def test_sessions_within_two_minutes_merge(self):
        sessions = [
            Session("alpha", 100.0, 130.0, {"Python": 1}),
            Session("alpha", 240.0, 300.0, {"Python": 1}),
        ]
        merged = merge_sessions(sessions)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0].start, 100.0)
        self.assertEqual(merged[0].end, 300.0)
        self.assertEqual(merged[0].languages["Python"], 2)

    def test_sessions_beyond_gap_remain_separate(self):
        sessions = [
            Session("alpha", 100.0, 130.0),
            Session("alpha", 251.0, 300.0),
        ]
        self.assertEqual(len(merge_sessions(sessions)), 2)

    def test_different_projects_never_merge(self):
        sessions = [
            Session("alpha", 100.0, 130.0),
            Session("beta", 131.0, 150.0),
        ]
        self.assertEqual(len(merge_sessions(sessions)), 2)

    def test_gap_constant_is_two_minutes(self):
        self.assertEqual(IDLE_SECONDS, 120)


class WatcherTests(unittest.TestCase):
    def test_watcher_starts_ends_and_uses_idle_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            project.mkdir()
            source = project / "main.py"
            source.write_text("first")
            clock = [100.0]
            saved = []
            watcher = Watcher(project, poll_seconds=1, idle_seconds=120,
                              now=lambda: clock[0],
                              writer=lambda session: saved.append(session) or Path(tmp))
            source.write_text("changed")
            clock[0] = 101.0
            self.assertEqual(watcher.check_once(), [source])
            clock[0] = 222.0
            watcher.check_once()
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0].project, "project")
            self.assertEqual(saved[0].languages, {"Python": 1})

    def test_initial_snapshot_does_not_create_activity(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            (project / "a.py").write_text("x")
            watcher = Watcher(project, now=lambda: 10.0)
            self.assertEqual(watcher.check_once(), [])
            self.assertIsNone(watcher.session_start)


class UtilityTests(unittest.TestCase):
    def test_language_inference(self):
        self.assertEqual(infer_language("main.py"), "Python")
        self.assertEqual(infer_language("app.tsx"), "TypeScript")
        self.assertEqual(infer_language("README"), "Other")

    def test_read_sessions_ignores_malformed_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sessions.jsonl"
            path.write_text('not json\n{"start":1,"end":2,"project":"ok"}\n')
            sessions = read_sessions(path)
            self.assertEqual(len(sessions), 1)
            self.assertEqual(sessions[0].project, "ok")


if __name__ == "__main__":
    unittest.main()

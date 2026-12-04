import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from jarvis import filesystem, planner, terminal

class WorkspaceFileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.patch = patch.dict(os.environ, {"JARVIS_WORKSPACE": self.temp.name})
        self.patch.start()
    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()
    def test_write_read_and_list(self):
        filesystem.write_file("notes/test.md", "# Hello")
        self.assertEqual(filesystem.read_file("notes/test.md")["content"], "# Hello")
        self.assertEqual(filesystem.list_files("notes")["entries"][0]["name"], "test.md")
    def test_rejects_path_traversal(self):
        with self.assertRaises(PermissionError):
            filesystem.write_file("../outside.txt", "no")
    def test_rejects_non_text_extension(self):
        with self.assertRaises(PermissionError):
            filesystem.write_file("payload.exe", "no")

class PlannerTests(unittest.TestCase):
    def test_plan_progress(self):
        plan = planner.create_plan("Test task", ["Inspect", "Verify"])
        updated = planner.update_step(plan["task_id"], 1, "completed", "Inspection passed",
                                       verified=True, verification="Read-back inspection matched expected state")
        self.assertEqual(updated["steps"][0]["status"], "completed")
        self.assertEqual(updated["status"], "in_progress")
        finished = planner.update_step(
            plan["task_id"], 2, "completed", "Verification passed",
            verified=True,
            verification="Observed the expected final task state"
        )
        self.assertEqual(finished["status"], "completed")

class TerminalAllowlistTests(unittest.TestCase):
    def test_rejects_arbitrary_commands(self):
        with self.assertRaises(PermissionError):
            terminal.run_task("powershell Remove-Item")

if __name__ == "__main__":
    unittest.main()

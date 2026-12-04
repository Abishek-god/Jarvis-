import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from jarvis import planner

class PersistentPlannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.patch = patch("jarvis.planner._path", return_value=Path(self.temp.name) / "tasks.sqlite3")
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def test_plan_persists_in_sqlite(self):
        plan = planner.create_plan("Persistence", ["Inspect", "Verify"])
        self.assertEqual(planner.get_plan(plan["task_id"])["goal"], "Persistence")

    def test_completion_requires_verification(self):
        plan = planner.create_plan("Verification", ["Open app"])
        with self.assertRaises(PermissionError):
            planner.update_step(plan["task_id"], 1, "completed", "Action returned")
        done = planner.update_step(plan["task_id"], 1, "completed", "Expected state observed",
                                   verified=True, verification="Inspected visible window title")
        self.assertEqual(done["status"], "completed")
        self.assertTrue(done["steps"][0]["verified"])

if __name__ == "__main__":
    unittest.main()

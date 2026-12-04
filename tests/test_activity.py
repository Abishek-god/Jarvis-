import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from jarvis import activity

class ActivityLogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.patch = patch("jarvis.activity._database_path", return_value=Path(self.temp.name) / "events.sqlite3")
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def test_log_excludes_sensitive_payload_values(self):
        activity.record("browser_fill_field", {"label":"Email", "value":"private-value"}, "success", "filled")
        event = activity.recent(1)[0]
        self.assertEqual(event["tool"], "browser_fill_field")
        self.assertNotIn("value", event["target"])

if __name__ == "__main__":
    unittest.main()

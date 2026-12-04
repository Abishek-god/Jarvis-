import unittest

from jarvis.permission import authorize_tool


class PermissionGateTests(unittest.TestCase):
    def test_read_only_inspection_is_allowed_without_callback(self):
        authorize_tool("desktop_screenshot", {})
        authorize_tool("browser_inspect", {})
        authorize_tool("workspace_read", {"relative_path": "notes.txt"})

    def test_mutating_action_fails_closed_without_callback(self):
        with self.assertRaisesRegex(PermissionError, "failed closed"):
            authorize_tool("click", {"x": 20, "y": 30})

    def test_mutating_action_requires_explicit_true(self):
        with self.assertRaisesRegex(PermissionError, "not approved"):
            authorize_tool("workspace_write", {"relative_path": "a.txt", "content": "x"},
                           lambda _description: False)
        authorize_tool("workspace_write", {"relative_path": "a.txt", "content": "x"},
                       lambda _description: True)

    def test_sensitive_intent_cannot_be_overridden(self):
        with self.assertRaisesRegex(PermissionError, "safety policy"):
            authorize_tool("browser_click_text", {"label": "Submit payment"},
                           lambda _description: True)

    def test_approval_callback_failure_denies_action(self):
        def broken(_description):
            raise RuntimeError("dialog unavailable")
        with self.assertRaisesRegex(PermissionError, "denied"):
            authorize_tool("uia_click", {"control_name": "Save"}, broken)


if __name__ == "__main__":
    unittest.main()

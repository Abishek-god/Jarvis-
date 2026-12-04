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

    def test_sensitive_content_is_blocked_before_dialog(self):
        with self.assertRaisesRegex(PermissionError, "safety policy"):
            authorize_tool(
                "workspace_write",
                {"relative_path": "notes.txt", "content": "store my access token"},
                lambda _details: True,
            )

    def test_approval_prompt_contains_action_target_and_hides_url_query(self):
        seen = []
        authorize_tool(
            "browser_navigate",
            {"url": "https://example.com/path?access_token=private"},
            lambda details: seen.append(details) or True,
        )
        self.assertIn("browser_navigate", seen[0])
        self.assertIn("https://example.com/path", seen[0])
        self.assertNotIn("private", seen[0])

    def test_browser_tab_changes_require_approval(self):
        with self.assertRaisesRegex(PermissionError, "failed closed"):
            authorize_tool("browser_select_tab", {"index": 1})
        seen = []
        authorize_tool("browser_select_tab", {"index": 1},
                       lambda details: seen.append(details) or True)
        self.assertIn("index", seen[0])
        self.assertIn("1", seen[0])

    def test_approval_callback_failure_denies_action(self):
        def broken(_description):
            raise RuntimeError("dialog unavailable")
        with self.assertRaisesRegex(PermissionError, "denied"):
            authorize_tool("uia_click", {"control_name": "Save"}, broken)


if __name__ == "__main__":
    unittest.main()

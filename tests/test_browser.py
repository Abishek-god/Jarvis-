import unittest
from jarvis import browser

class _FakePage:
    def __init__(self, name):
        self.name = name
        self.closed = False
    def close(self):
        self.closed = True
    def is_closed(self):
        return self.closed
    @property
    def url(self):
        return "about:blank"
    def title(self):
        return self.name

class _FakeContext:
    def new_page(self):
        return _FakePage("replacement")

class BrowserTabTests(unittest.TestCase):
    def setUp(self):
        self.old = (browser._context, browser._pages, browser._active)
        browser._context = _FakeContext()
        browser._pages = [_FakePage("zero"), _FakePage("one"), _FakePage("two")]
        browser._active = 2

    def tearDown(self):
        browser._context, browser._pages, browser._active = self.old

    def test_closing_tab_before_active_keeps_same_active_page(self):
        browser.close_tab(0)
        self.assertEqual(browser._active, 1)
        self.assertEqual(browser._pages[1].name, "two")

    def test_closing_last_tab_creates_blank_replacement(self):
        browser.close_tab(2)
        self.assertEqual(len(browser._pages), 2)
        self.assertEqual(browser._active, 1)

    def test_only_http_urls_are_accepted(self):
        self.assertEqual(browser._valid_url("https://example.com"), "https://example.com")
        with self.assertRaises(ValueError):
            browser._valid_url("file:///C:/secret.txt")

if __name__ == "__main__":
    unittest.main()

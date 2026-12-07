import unittest

from core import rules, safety


class RulesTests(unittest.TestCase):
    def test_open_app(self):
        p = rules.match_local("Open Chrome")
        self.assertEqual(p["actions"], [{"type": "open_app", "name": "chrome"}])

    def test_open_site(self):
        p = rules.match_local("open youtube")
        self.assertEqual(p["actions"][0]["type"], "open_url")

    def test_wake_word_stripped(self):
        p = rules.match_local("Hey VoxPilot, scroll down")
        self.assertEqual(p["actions"], [{"type": "scroll", "amount": -500}])

    def test_multistep_goes_to_llm(self):
        self.assertIsNone(rules.match_local("open chrome and search for cats"))

    def test_describe_screen(self):
        self.assertEqual(rules.match_local("what's on my screen?")["actions"][0]["type"], "describe_screen")

    def test_unknown_goes_to_llm(self):
        self.assertIsNone(rules.match_local("put the browser on the left and notepad on the right"))


class SafetyTests(unittest.TestCase):
    def test_unknown_type_rejected(self):
        self.assertFalse(safety.validate({"type": "format_disk"})[0])

    def test_shell_injection_rejected(self):
        self.assertFalse(safety.validate({"type": "open_app", "name": "notepad & del /s C:\\"})[0])
        self.assertFalse(safety.validate({"type": "open_app", "name": 'x" && calc && "'})[0])

    def test_bad_url_rejected(self):
        self.assertFalse(safety.validate({"type": "open_url", "url": "file:///C:/secret"})[0])
        self.assertFalse(safety.validate({"type": "open_url", "url": "javascript:alert(1)"})[0])
        self.assertTrue(safety.validate({"type": "open_url", "url": "https://example.com"})[0])

    def test_scroll_clamped(self):
        ok, a = safety.validate({"type": "scroll", "amount": 999999})
        self.assertTrue(ok)
        self.assertEqual(a["amount"], 3000)

    def test_risky_hotkey_needs_confirmation(self):
        ok, a = safety.validate({"type": "hotkey", "keys": ["ALT", "F4"]})
        self.assertTrue(ok)
        self.assertIsNotNone(safety.risk_reason(a))

    def test_safe_hotkey_no_confirmation(self):
        ok, a = safety.validate({"type": "hotkey", "keys": ["ctrl", "t"]})
        self.assertIsNone(safety.risk_reason(a))

    def test_close_window_risky(self):
        ok, a = safety.validate({"type": "window", "op": "close"})
        self.assertIsNotNone(safety.risk_reason(a))


if __name__ == "__main__":
    unittest.main()


class BrowserAndSearchTests(unittest.TestCase):
    def test_open_site_in_browser(self):
        p = rules.match_local("open google in chrome")
        self.assertEqual(p["actions"], [{"type": "open_url", "url": "https://www.google.com", "browser": "chrome"}])

    def test_search_in_browser(self):
        p = rules.match_local("search for cats on edge")
        self.assertEqual(p["actions"], [{"type": "search", "query": "cats", "browser": "edge"}])

    def test_pc_search_goes_to_llm(self):
        self.assertIsNone(rules.match_local("search google in windows in my pc"))
        self.assertIsNone(rules.match_local("search for google in search bar and click on it it opens google"))

    def test_plain_search_still_local(self):
        self.assertEqual(rules.match_local("search for transformer architecture")["actions"][0]["query"], "transformer architecture")

    def test_browser_validated(self):
        ok, a = safety.validate({"type": "open_url", "url": "https://example.com", "browser": "chrome"})
        self.assertEqual(a["browser"], "chrome")
        ok, a = safety.validate({"type": "open_url", "url": "https://example.com", "browser": "calc.exe & del"})
        self.assertNotIn("browser", a)

    def test_describe_question_kept(self):
        ok, a = safety.validate({"type": "describe_screen", "question": "is the chrome icon visible?"})
        self.assertEqual(a["question"], "is the chrome icon visible?")

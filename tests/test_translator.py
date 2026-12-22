import importlib.util
import json
import os
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location(
    "translator", os.path.join(ROOT, "translator.pyw"))
translator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(translator)


class FakeResponse:
    def __init__(self, payload):
        self._data = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TranslateTests(unittest.TestCase):
    def test_empty_text_returns_empty(self):
        self.assertEqual(translator.translate("   ", "ru"), ("", ""))

    def test_parses_list_response_with_detected_language(self):
        payload = [["Hello", "en"]]
        with mock.patch.object(translator.urllib.request, "urlopen",
                               return_value=FakeResponse(payload)):
            text, detected = translator.translate("Hello", "ru")
        self.assertEqual(text, "Hello")
        self.assertEqual(detected, "en")

    def test_parses_plain_string_response(self):
        payload = ["Hola"]
        with mock.patch.object(translator.urllib.request, "urlopen",
                               return_value=FakeResponse(payload)):
            text, detected = translator.translate("Hello", "es")
        self.assertEqual(text, "Hola")
        self.assertEqual(detected, "")

    def test_unexpected_response_raises(self):
        with mock.patch.object(translator.urllib.request, "urlopen",
                               return_value=FakeResponse({"oops": 1})):
            with self.assertRaises(ValueError):
                translator.translate("Hello", "ru")


class LanguageTests(unittest.TestCase):
    def test_codes_are_unique(self):
        codes = [code for _, code in translator.LANGUAGES]
        self.assertEqual(len(codes), len(set(codes)))

    def test_core_languages_are_present(self):
        codes = {code for _, code in translator.LANGUAGES}
        for code in ["ru", "en", "hi", "ar", "fa", "zh-CN"]:
            self.assertIn(code, codes)

    def test_lang_name_is_case_insensitive(self):
        self.assertEqual(translator.lang_name("en"), "English")
        self.assertEqual(translator.lang_name("zh-cn"), "Chinese")


class StateTests(unittest.TestCase):
    def test_save_and_load_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_file = os.path.join(tmp, "state.json")
            with mock.patch.object(translator, "STATE_DIR", tmp), \
                    mock.patch.object(translator, "STATE_FILE", state_file):
                translator.save_state({
                    "languages": {"my": "English", "their": "Russian"},
                    "history": [{"source": "a", "translated": "b"}],
                })
                loaded = translator.load_state()
        self.assertEqual(loaded["languages"]["their"], "Russian")
        self.assertEqual(len(loaded["history"]), 1)


if __name__ == "__main__":
    unittest.main()

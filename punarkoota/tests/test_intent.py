import json
import unittest

from app.catalog import Catalog, DATA_DIR
from app.intent import classify, detect_language

CAT = Catalog()


class IntentTests(unittest.TestCase):
    def test_expected_messages(self):
        cases = json.loads((DATA_DIR / "messages_expected.json").read_text(encoding="utf-8"))
        wrong = []
        for c in cases:
            got = classify(c["text"], CAT).intent
            if got != c["intent"]:
                wrong.append((c["text"], c["intent"], got))
        self.assertEqual(wrong, [])

    def test_language_detection(self):
        self.assertEqual(detect_language("ನನಗೆ ಅಕ್ಕಿ ಬೇಕು"), "kn")
        self.assertEqual(detect_language("నాకు బియ్యం కావాలి"), "te")
        self.assertIsNone(detect_language("5 kg rice"))


if __name__ == "__main__":
    unittest.main()

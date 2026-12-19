"""Intent classification: decide what the villager is doing BEFORE reading items."""
from __future__ import annotations

from dataclasses import dataclass

from .catalog import Catalog
from .extract import ExtractResult, extract

GREETINGS = {"hi", "hii", "hello", "hey", "namaste", "namaskara", "namaskaram", "namaskar",
             "vanakkam", "ನಮಸ್ಕಾರ", "నమస్కారం"}
REMOVE_WORDS = {"remove", "delete", "drop", "hata", "hatao", "beda", "vaddu", "ತೆಗೆ", "తీసివేయి"}
CANCEL_WORDS = {"cancel", "raddu", "ರದ್ದು", "రద్దు"}
HELP_PHRASES = ["help", "complaint", "problem", "not received", "did not come", "didn't come",
                "didnt come", "not come", "wrong item", "damaged", "sahaya", "sahayam", "madad"]
STATUS_PHRASES = ["where is my order", "order status", "status of my order", "my order status",
                  "when will", "delivery", "yelli", "ekkada", "kahan"]
PRICE_PHRASES = ["how much", "price", "rate", "save", "saving", "discount", "cost",
                 "bele", "dhara", "kitna", "ಬೆಲೆ", "ధర"]
CHITCHAT_PHRASES = ["what are you doing", "who are you", "what do you do", "how are you", "your name",
                    "are you a robot", "are you real", "joke", "song", "weather", "enu madtha",
                    "neenu yaaru", "nuvvu evaru", "em chestunnav", "kaun ho", "kya kar rahe", "tum kaun",
                    "ನೀನು ಯಾರು", "నువ్వు ఎవరు",
                    "how do you do", "good morning", "good evening", "thank you", "thanks",
                    "ಹೇಗಿದ್ದೀರಾ", "ನೀವು ಹೇಗಿದ್ದೀರಿ", "ಏನು ಮಾಡ್ತಾ ಇದ್ದೀರಾ", "ನೀವು ಯಾರು",
                    "ఎలా ఉన్నారు", "ఏం చేస్తున్నారు", "మీరు ఎవరు",
                    "कैसे हो", "कैसे हैं", "आप कौन", "आप क्या कर रहे", "तुम क्या कर रहे"]
NEED_WORDS = {"need", "want", "beku", "kavali", "chahiye", "venum", "ಬೇಕು", "కావాలి", "चाहिए", "चाहिये"}
NOISE_WORDS = {"hmm", "hm", "um", "umm", "uh", "ah", "oh", "mm"}


@dataclass
class Classification:
    intent: str
    confidence: float
    extraction: ExtractResult


def detect_language(text: str, default: str | None = None) -> str | None:
    for ch in text or "":
        code = ord(ch)
        if 0x0C80 <= code <= 0x0CFF:
            return "kn"
        if 0x0C00 <= code <= 0x0C7F:
            return "te"
        if 0x0900 <= code <= 0x097F:
            return "hi"
        if 0x0B80 <= code <= 0x0BFF:
            return "ta"
    return default


def _has_phrase(padded: str, phrases) -> bool:
    return any(f" {p} " in padded for p in phrases)


def classify(text: str, cat: Catalog) -> Classification:
    tokens = cat.tokenize(text)
    empty = ExtractResult()
    if not tokens or all(t in NOISE_WORDS for t in tokens):
        return Classification("unclear", 0.9, empty)

    padded = " " + " ".join(tokens) + " "
    token_set = set(tokens)
    ex = extract(text, cat)
    has_items = bool(ex.items or ex.missing_qty)

    if has_items and token_set & REMOVE_WORDS:
        return Classification("remove_items", 0.9, ex)
    if has_items:
        conf = min([i.confidence for i in ex.items], default=0.5)
        return Classification("order", conf, ex)
    if token_set & CANCEL_WORDS or token_set & REMOVE_WORDS:
        return Classification("cancel_order", 0.85, empty)
    if _has_phrase(padded, HELP_PHRASES):
        return Classification("help", 0.8, empty)
    if _has_phrase(padded, STATUS_PHRASES):
        return Classification("order_status", 0.8, empty)
    if _has_phrase(padded, PRICE_PHRASES):
        return Classification("price_question", 0.8, empty)
    if tokens[0] in GREETINGS and len(tokens) <= 3:
        return Classification("greeting", 0.9, empty)
    if _has_phrase(padded, CHITCHAT_PHRASES):
        return Classification("chitchat", 0.85, empty)
    if token_set & NEED_WORDS:
        return Classification("unsupported_item", 0.7, empty)
    if "?" in (text or "") or "you" in token_set:
        return Classification("chitchat", 0.5, empty)
    return Classification("unclear", 0.5, empty)

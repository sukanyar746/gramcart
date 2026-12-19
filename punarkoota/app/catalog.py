"""Item catalog, tokenizer and alias matching for Kannada, Telugu, Hindi and English."""
from __future__ import annotations

import json
import os
import math
import re
import unicodedata
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_EDGE = ".,;:!?()[]{}\"'`~@#$%^&*_+=<>\\|-।॥…"
_NUMBER_RE = re.compile(r"^\d+(\.\d+)?(/\d+(\.\d+)?)?$")


def load_json(name: str):
    path = DATA_DIR / name
    if name == "price_sheet.json" and os.environ.get("PUNARKOOTA_PRICE_SHEET"):   # tests point this at a fixed sheet
        path = Path(os.environ["PUNARKOOTA_PRICE_SHEET"])
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class Catalog:
    def __init__(self, raw: dict | None = None):
        raw = raw or load_json("catalog.json")
        self.items: dict = raw["items"]
        self.units: dict[str, str] = {}
        for canon, words in raw["units"].items():
            for w in words:
                self.units[self._norm(w)] = canon
        self.numbers: dict[str, float] = {}
        for val, words in raw["number_words"].items():
            for w in words:
                self.numbers[self._norm(w)] = float(val)
        self._alias: dict[tuple, str] = {}
        for item_id, spec in self.items.items():
            for alias in spec["aliases"]:
                self._alias[tuple(self.tokenize(alias))] = item_id
        self._max_alias_len = max(len(k) for k in self._alias)
        self._words = sorted({t for k in self._alias for t in k if len(t) >= 4 and not t.isdigit()})
        self._known = set(self.units) | set(self.numbers) | {t for k in self._alias for t in k}

    @classmethod
    def from_store(cls, store) -> "Catalog":
        """Build the catalog from database tables. Units and number words (language data) stay in JSON."""
        store.ensure_seeded()
        base = load_json("catalog.json")
        return cls({"items": store.get_items(), "units": base["units"], "number_words": base["number_words"]})

    @staticmethod
    def _norm(text: str) -> str:
        return unicodedata.normalize("NFC", text).replace("\u200c", "").replace("\u200d", "").lower()

    @classmethod
    def tokenize(cls, text: str) -> list[str]:
        text = cls._norm(text or "")
        text = re.sub(r"(\d)([A-Za-z])", r"\1 \2", text)
        text = text.replace(",", " ")
        tokens = []
        for tok in text.split():
            tok = tok.strip(_EDGE)
            if tok:
                tokens.append(tok)
        return tokens

    SUFFIXES = ("ಅನ್ನು", "ಯನ್ನು", "ವನ್ನು", "ಗಳು", "ను", "ని", "లు", "ும்", "ை", "ஐ", "கள்", "ன்", "का", "की", "के")

    def correct(self, tokens: list[str], protect: set[str] | None = None) -> list[str]:
        """Repair small spelling/speech-to-text slips: strip a regional case suffix, or fix one-letter typos
        (sakare -> sakkare). Conservative: only words of 4+ letters that start like the match."""
        import difflib
        protect = protect or set()
        out = []
        for tok in tokens:
            if tok in self._known or tok in protect or tok.isdigit() or len(tok) < 4 or _NUMBER_RE.match(tok):
                out.append(tok)
                continue
            fixed = None
            for suf in self.SUFFIXES:
                if tok.endswith(suf) and tok[:-len(suf)] in self._known and len(tok) - len(suf) >= 2:
                    fixed = tok[:-len(suf)]
                    break
            if fixed is None:
                near = [w for w in difflib.get_close_matches(tok, self._words, n=2, cutoff=0.86)
                        if w[0] == tok[0] and abs(len(w) - len(tok)) <= 1]
                if len(near) == 1 or (near and difflib.SequenceMatcher(None, tok, near[0]).ratio() > 0.92):
                    fixed = near[0]
            out.append(fixed or tok)
        return out

    def parse_number(self, token: str) -> float | None:
        if token in self.numbers:
            return self.numbers[token]
        if not _NUMBER_RE.match(token):
            return None
        try:
            if "/" in token:
                a, b = token.split("/", 1)
                value = float(a) / float(b)
            else:
                value = float(token)
        except (ValueError, ZeroDivisionError):
            return None
        return value if math.isfinite(value) and value > 0 else None

    def find_items(self, tokens: list[str]) -> list[tuple[int, int, str]]:
        """Return (start, end, item_id) spans, longest alias first, no overlaps."""
        found = []
        i = 0
        while i < len(tokens):
            for n in range(min(self._max_alias_len, len(tokens) - i), 0, -1):
                item_id = self._alias.get(tuple(tokens[i:i + n]))
                if item_id:
                    found.append((i, i + n, item_id))
                    i += n
                    break
            else:
                i += 1
        return found

    def name(self, item_id: str, lang: str = "en") -> str:
        names = self.items[item_id]["name"]
        return names.get(lang) or names["en"]

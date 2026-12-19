"""Rule-based order extraction: turns a transcript into (item, qty, unit) lines.

This is the offline fallback. An LLM agent (for example Lyzr) can replace or
back it up; see app/llm_backend.py for the output validator.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

from .catalog import Catalog

FILLERS = {"of", "ka", "ki", "ke", "da", "ku", "ge", "by", "to"}
# "dal"/"bele" alone means toor dal, but these words in front make it a different pulse we do not stock
OTHER_PULSES = {"urad", "udad", "uddina", "chana", "channa", "moong", "mung", "masoor", "kadale", "hesaru",
                "ಉದ್ದಿನ", "ಕಡಲೆ", "ಹೆಸರು", "ಹೆಸರುಬೇಳೆ", "उड़द", "उरद", "चना", "मूंग", "मसूर", "మినప", "పెసర", "శనగ"}


@dataclass
class ExtractedItem:
    item_id: str
    qty: float
    unit: str
    confidence: float
    note: str = ""


@dataclass
class ExtractResult:
    items: list[ExtractedItem] = field(default_factory=list)
    missing_qty: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"items": [asdict(i) for i in self.items], "missing_qty": self.missing_qty}


def _look_back(tokens, start, used, cat):
    i = start - 1
    if i >= 0 and tokens[i] in FILLERS and i not in used:
        i -= 1
    unit = None
    idx = set()
    if i >= 0 and i not in used and tokens[i] in cat.units:
        unit = cat.units[tokens[i]]
        idx.add(i)
        i -= 1
    if i >= 0 and i not in used:
        qty = cat.parse_number(tokens[i])
        if qty is not None:
            idx.add(i)
            return qty, unit, idx
    return None


def _look_forward(tokens, end, used, cat):
    i = end
    if i < len(tokens) and tokens[i] in FILLERS:
        i += 1
    if i < len(tokens) and i not in used:
        qty = cat.parse_number(tokens[i])
        if qty is not None:
            idx = {i}
            unit = None
            if i + 1 < len(tokens) and (i + 1) not in used and tokens[i + 1] in cat.units:
                unit = cat.units[tokens[i + 1]]
                idx.add(i + 1)
            return qty, unit, idx
    return None


def _build(item_id: str, qty: float, unit: str | None, cat: Catalog) -> ExtractedItem:
    spec = cat.items[item_id]
    base, pack = spec["unit"], spec.get("pack_amount", 1)
    conf, note = 0.95, ""
    if unit is None:
        unit, conf, note = base, 0.75, "unit assumed"
        if pack < 1:  # tea and coffee are sold in small packs, so a bare number means packs
            qty, note = qty * pack, "assumed packs"
    elif unit == base:
        pass
    elif unit == "g" and base == "kg":
        qty, unit = qty / 1000.0, "kg"
    elif unit == "ml" and base == "litre":
        qty, unit = qty / 1000.0, "litre"
    elif unit == "packet" and pack < 1:
        qty, unit = qty * pack, base
    elif unit == "packet":
        unit, conf, note = base, 0.7, "packet size assumed to be 1"
    else:
        unit, conf, note = base, 0.5, "unit does not match item"
    if qty > 500:
        conf, note = 0.3, "unusually large quantity"
    return ExtractedItem(item_id, round(qty, 3), unit, conf, note)


def extract(text: str, cat: Catalog) -> ExtractResult:
    from .vocab import all_words
    tokens = cat.correct(cat.tokenize(text), all_words())
    used: set[int] = set()
    merged: dict[str, ExtractedItem] = {}
    missing: list[str] = []
    for start, end, item_id in cat.find_items(tokens):
        if item_id == "toor_dal" and start > 0 and tokens[start - 1] in OTHER_PULSES:
            continue
        used.update(range(start, end))
        found = _look_back(tokens, start, used, cat) or _look_forward(tokens, end, used, cat)
        if not found and start > 0 and (start - 1) not in used and tokens[start - 1] not in FILLERS \
                and tokens[start - 1] not in cat.units and cat.parse_number(tokens[start - 1]) is None:
            found = _look_back(tokens, start - 1, used, cat)  # skip one brand word: "3 kg GRB ghee"
        if not found:
            if item_id not in missing:
                missing.append(item_id)
            continue
        qty, unit, idx = found
        used.update(idx)
        built = _build(item_id, qty, unit, cat)
        if item_id in merged:
            merged[item_id].qty = round(merged[item_id].qty + built.qty, 3)
            merged[item_id].confidence = min(merged[item_id].confidence, built.confidence)
        else:
            merged[item_id] = built
    missing = [m for m in missing if m not in merged]
    named = {cat.items[i].get("category") for i in merged}  # 'sunpure oil' already answers 'which oil'
    missing = [m for m in missing if m not in named]
    return ExtractResult(items=list(merged.values()), missing_qty=missing)

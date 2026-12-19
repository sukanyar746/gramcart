"""Optional LLM extraction (for example a Lyzr agent) with strict validation.

The rule-based extractor in extract.py is the default. If you add an LLM, make it
return JSON in the shape below and pass it through `from_llm_json`, which rejects
anything outside the catalog. Never trust raw LLM output.

Expected JSON:
  {"intent": "order", "items": [{"item_id": "rice", "qty": 5, "unit": "kg"}]}

`call_lyzr_agent` is intentionally not implemented: fill it in from the Lyzr
API reference once your agent exists.
"""
from __future__ import annotations

from .catalog import Catalog
from .extract import ExtractedItem, ExtractResult, _build


def from_llm_json(obj: dict, cat: Catalog) -> ExtractResult | None:
    """Validate and convert LLM output. Returns None if the output cannot be trusted."""
    if not isinstance(obj, dict) or not isinstance(obj.get("items"), list):
        return None
    items: list[ExtractedItem] = []
    for raw in obj["items"]:
        if not isinstance(raw, dict) or raw.get("item_id") not in cat.items:
            return None
        qty = raw.get("qty")
        if isinstance(qty, bool) or not isinstance(qty, (int, float)) or qty <= 0:
            return None
        unit = raw.get("unit")
        if unit is not None and unit not in cat.units.values():
            return None
        items.append(_build(raw["item_id"], float(qty), unit, cat))
    return ExtractResult(items=items)


def call_lyzr_agent(transcript: str) -> dict:  # pragma: no cover
    raise NotImplementedError("Connect your Lyzr agent here (see the Lyzr API reference).")

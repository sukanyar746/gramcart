
import os as _os
from pathlib import Path as _P
# Most tests use a fixed copy of the earlier price sheet (it still has onion, tomato...) so they do not change
# whenever the team's Excel changes. tests/test_sheet.py checks the real data/price_sheet.json.
_os.environ.setdefault("PUNARKOOTA_PRICE_SHEET", str(_P(__file__).parent / "fixtures" / "price_sheet_v2.json"))

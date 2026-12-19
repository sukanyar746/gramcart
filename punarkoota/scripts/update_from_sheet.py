"""Update data/price_sheet.json from the team's newer Excel layout (price sheet v2.1).

  python scripts/update_from_sheet.py data/punarkoota_price_sheet_v2_1.xlsx

Layout of sheet "Prices": A English category, B Hindi, C Telugu, D Kannada, E Tamil, F variety/brand, G unit, H shop low, I shop high,
K-M distributor prices, S image link. Only the rows in the sheet stay orderable; older items that are no longer in it (the vegetables)
are removed from the price sheet. Existing item ids, aliases and Hindi/Telugu/Kannada variety names are kept.
Distributor prices in the sheet are ESTIMATES unless the status column says otherwise.
"""
import json
import re
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "price_sheet.json"
URLS = ROOT / "data" / "image_urls.json"
ZW = dict.fromkeys([0x200C, 0x200D, 0x200B], None)


def clean(x):
    return str(x).translate(ZW).strip() if x is not None else ""


def num(x):
    return float(x) if isinstance(x, (int, float)) else None


def main(path):
    sheet = json.loads(OUT.read_text(encoding="utf-8"))
    old_ids = list(sheet["varieties"])
    ws = openpyxl.load_workbook(path)["Prices"]
    rows = [r for r in ws.iter_rows(min_row=2, values_only=True) if r[0] and r[5]]
    keep, urls, ta_cat = [], {}, {}
    for i, r in enumerate(rows):
        vid = old_ids[i]                       # same order as the earlier sheet; checked below
        v = sheet["varieties"][vid]
        brand, cat = clean(r[5]).lower(), clean(r[0]).lower()
        words = re.sub(r"[^a-z0-9 ]", "", (v["name"]["en"] + " " + v["category"]).lower().replace("_", " "))
        ok = (brand in v["name"]["en"].lower() or brand in ("regular", "bru") or cat.split()[0] in words)
        if not ok:
            raise SystemExit(f"Row {i + 2} ({clean(r[0])} / {clean(r[5])}) does not match item {vid}; check the sheet order.")
        low, high = num(r[7]), num(r[8])
        dists = [d for d in (num(r[10]), num(r[11]), num(r[12])) if d is not None]
        v.update(shop_low=low, shop_high=high, shop_avg=(low + high) / 2, distributors=dists, best=min(dists) if dists else None)
        if clean(r[18]).startswith("http"):
            urls[vid] = clean(r[18])
        if clean(r[4]):
            ta_cat[v["category"]] = clean(r[4])
        for lang, col in (("hi", 1), ("te", 2), ("kn", 3), ("ta", 4)):
            if v["category"] in sheet["categories"] and clean(r[col]):
                c = sheet["categories"][v["category"]]
                c["name"][lang] = clean(r[col])
                if clean(r[col]) not in c["aliases"]:
                    c["aliases"].append(clean(r[col]))
        keep.append(vid)
    for vid in old_ids:
        if vid not in keep:
            del sheet["varieties"][vid]
    used = {v["category"] for v in sheet["varieties"].values()}
    sheet["categories"] = {k: c for k, c in sheet["categories"].items() if k in used}
    sheet["source"] = "price sheet v2.1 (distributor prices are estimates unless marked as real quotes)"
    OUT.write_text(json.dumps(sheet, ensure_ascii=False, indent=1), encoding="utf-8")
    URLS.write_text(json.dumps(urls, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(keep)} items kept, {len(old_ids) - len(keep)} removed, {len(urls)} image links saved")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data" / "punarkoota_price_sheet_v2_1.xlsx")

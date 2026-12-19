"""Turn the team's price sheet (Excel) into data/price_sheet.json, which the ordering bot reads.

  python scripts/import_price_sheet.py data/punarkoota_price_sheet_v2.xlsx

Re-run it whenever the sheet changes (new prices, real distributor quotes, new varieties).
Sheet "Prices": Category, Item/variety (English, Hindi, Telugu, Kannada), Unit, shop LOW and HIGH,
Distributor 1-3 prices. Shop average and best distributor price are computed here, not read from formulas.
"""
import json
import re
import sys
from pathlib import Path

import openpyxl

OUT = Path(__file__).resolve().parent.parent / "data" / "price_sheet.json"
INVISIBLE = dict.fromkeys([0x200C, 0x200D, 0x200B], None)  # joiners that speech to text and typing often drop

# Extra ways people say a category (the sheet's own names in 4 languages are added automatically).
CATEGORY_WORDS = {
    "Rice": ["rice", "akki", "chawal", "biyyam", "ಅಕ್ಕಿ", "బియ్యం", "चावल"],
    "Toor dal": ["toor dal", "tur dal", "toor", "arhar dal", "dal", "thogari bele", "kandipappu", "ತೊಗರಿ ಬೇಳೆ",
                 "ಬೇಳೆ", "కందిపప్పు", "కంది పప్పు", "పప్పు", "तूर दाल", "अरहर दाल", "तुअर दाल", "दाल"],
    "Sunflower oil": ["sunflower oil", "oil", "cooking oil", "edible oil", "enne", "nune", "ಎಣ್ಣೆ", "ಅಡುಗೆ ಎಣ್ಣೆ",
                      "నూనె", "వంట నూనె", "तेल", "खाने का तेल", "सूरजमुखी तेल"],
    "Sugar": ["sugar", "sakkare", "panchadara", "cheeni", "shakkar", "ಸಕ್ಕರೆ", "పంచదార", "చక్కెర", "चीनी", "शक्कर"],
    "Wheat flour": ["wheat flour", "atta", "aata", "godhi hittu", "godhuma pindi", "ಗೋಧಿ ಹಿಟ್ಟು", "గోధుమ పిండి",
                    "आटा", "गेहूं का आटा", "गेहूँ का आटा"],
    "Salt": ["salt", "uppu", "namak", "ಉಪ್ಪು", "ఉప్పు", "नमक"],
    "Moong dal": ["moong dal", "mung dal", "hesaru bele", "pesarapappu", "ಹೆಸರು ಬೇಳೆ", "పెసరపప్పు", "మూంగ్ దాల్", "मूंग दाल"],
    "Chana dal": ["chana dal", "kadale bele", "sanagapappu", "ಕಡಲೆ ಬೇಳೆ", "శనగపప్పు", "चना दाल"],
    "Jaggery": ["jaggery", "bella", "bellam", "gud", "gur", "ಬೆಲ್ಲ", "బెల్లం", "गुड़", "गुड"],
    "Tea powder": ["tea", "tea powder", "chai", "chaha", "ಚಹಾ", "ಟೀ", "ಚಹಾ ಪುಡಿ", "టీ", "టీ పొడి", "चाय", "चाय पत्ती"],
    "Coffee powder": ["coffee", "coffee powder", "kaapi", "ಕಾಫಿ", "ಕಾಫಿ ಪುಡಿ", "కాఫీ", "కాఫీ పొడి", "कॉफी", "कॉफ़ी",
                      "कॉफ़ी पाउडर"],
    "Red chilli powder": ["chilli powder", "red chilli powder", "chili powder", "mirchi powder", "karam", "ಮೆಣಸಿನ ಪುಡಿ",
                          "ಮೆಣಸಿನಪುಡಿ", "కారం", "लाल मिर्च पाउडर", "मिर्च पाउडर", "मिर्ची पाउडर"],
    "Onion": ["onion", "onions", "eerulli", "ullipaya", "pyaz", "ಈರುಳ್ಳಿ", "ఉల్లిపాయ", "ఉల్లిపాయలు", "ఉల్లిగడ్డ", "प्याज",
              "प्याज़"],
    "Tomato": ["tomato", "tomatoes", "tamata", "tamatar", "ಟೊಮೆಟೊ", "ಟೊಮೇಟೊ", "టమాటా", "టమోటా", "टमाटर"],
    "Brinjal": ["brinjal", "brinjals", "eggplant", "baingan", "badanekayi", "vankaya", "ಬದನೆಕಾಯಿ", "వంకాయ", "बैंगन"],
    "Potato": ["potato", "potatoes", "aloo", "alu", "batate", "bangaladumpa", "ಆಲೂಗಡ್ಡೆ", "బంగాళదుంప", "బంగాళాదుంప",
               "బంగాళదుంపలు", "आलू"],
    "Carrot": ["carrot", "carrots", "gajar", "ಕ್ಯಾರೆಟ್", "క్యారెట్", "गाजर"],
}
# Brand names that the automatic rule cannot find (tea and coffee names do not end in the category name).
VARIETY_WORDS = {
    "Sona Masoori Rice": ["sona masoori", "sona masuri", "sonamasuri", "ಸೋನಾ ಮಸೂರಿ", "సోనా మసూరి", "सोना मसूरी"],
    "Basmati Rice": ["basmati", "ಬಾಸ್ಮತಿ", "బాస్మతి", "बासमती"],
    "Idli Rice": ["idli rice", "idly rice"],
    "Tata Salt": ["tata salt", "tata namak"],
    "Tata Tea": ["tata tea", "tata chai", "tata tea powder", "ಟಾಟಾ ಟೀ", "టాటా టీ", "टाटा टी", "टाटा चाय"],
    "Red Label Tea": ["red label", "red label tea", "ರೆಡ್ ಲೇಬಲ್", "రెడ్ లేబుల్", "रेड लेबल"],
    "3 Roses Tea": ["3 roses", "3 roses tea", "three roses", "three roses tea", "ತ್ರೀ ರೋಸಸ್", "త్రీ రోజెస్", "थ्री रोज़ेज़"],
}
# A brand name that is also an ordinary word, or that two products share, must not stand alone.
NOT_ALONE = {"tata", "टाटा", "టాటా", "ಟಾಟಾ", "idli", "ఇడ్లీ", "ಇಡ್ಲಿ", "इडली"}


def clean(text):
    return str(text).translate(INVISIBLE).strip() if text is not None else ""


def slug(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def parse_unit(text):
    """'kg' -> (kg, 1); '100 g' -> (kg, 0.1); 'litre' -> (litre, 1)."""
    m = re.match(r"^\s*(\d+(?:\.\d+)?)?\s*(kg|g|litre|l|ml)\s*$", str(text).lower())
    if not m:
        raise ValueError(f"Unit not understood: {text!r} (use kg, litre, or a pack such as '100 g')")
    amount, unit = float(m.group(1) or 1), m.group(2)
    if unit == "g":
        return "kg", amount / 1000
    if unit == "ml":
        return "litre", amount / 1000
    return ("litre" if unit == "l" else unit), amount


def number(cell):
    return float(cell) if isinstance(cell, (int, float)) else None


def build(path):
    wb = openpyxl.load_workbook(path)
    cats_sheet = {clean(r[0]): [clean(c) for c in r[:4]] for r in wb["Categories"].iter_rows(min_row=2, values_only=True) if r[0]}
    rows = []
    for r in wb["Prices"].iter_rows(min_row=2, values_only=True):
        if not r[0] or not r[1]:
            continue
        low, high = number(r[6]), number(r[7])
        dists = [d for d in (number(r[9]), number(r[10]), number(r[11])) if d is not None]
        if low is None or high is None:
            raise ValueError(f"Row '{clean(r[1])}' needs both a LOW and a HIGH shop price")
        unit, pack = parse_unit(r[5])
        rows.append({"category": clean(r[0]), "names": [clean(r[i]) for i in (1, 2, 3, 4)], "unit": unit, "pack": pack,
                     "low": low, "high": high, "dists": dists})
    per_cat: dict[str, list] = {}
    for r in rows:
        per_cat.setdefault(r["category"], []).append(r)

    langs = ["en", "hi", "te", "kn"]
    brand_count: dict[str, int] = {}
    for r in rows:
        r["brands"] = []
        cat_names = cats_sheet.get(r["category"], [r["category"]] * 4)
        for name, cname in zip(r["names"], cat_names):
            if cname and name.lower().endswith(cname.lower()) and len(name) > len(cname):
                r["brands"].append(name[: len(name) - len(cname)].strip())
        for b in set(x.lower() for x in r["brands"]):
            brand_count[b] = brand_count.get(b, 0) + 1

    varieties, categories = {}, {}
    for cat_name, group in per_cat.items():
        multi = len(group) > 1
        cat_id = slug(cat_name)
        cnames = dict(zip(langs, cats_sheet.get(cat_name, [cat_name] * 4)))
        cat_aliases = [cat_name, *cnames.values(), *CATEGORY_WORDS.get(cat_name, [])]
        ids = []
        for r in group:
            vid = slug(r["names"][0]) if multi else cat_id
            ids.append(vid)
            aliases = list(r["names"]) + VARIETY_WORDS.get(r["names"][0], [])
            aliases += [b for b in r["brands"] if b and b.lower() not in NOT_ALONE and brand_count[b.lower()] == 1]
            if not multi:
                aliases += cat_aliases
            shop_avg = (r["low"] + r["high"]) / 2
            varieties[vid] = {
                "category": cat_id, "name": dict(zip(langs, r["names"])), "unit": r["unit"], "pack_amount": r["pack"],
                "shop_low": r["low"], "shop_high": r["high"], "shop_avg": shop_avg,
                "distributors": r["dists"], "best": min(r["dists"]) if r["dists"] else None,
                "aliases": sorted({clean(a) for a in aliases if clean(a)}, key=str.lower)}
        if multi:
            categories[cat_id] = {"name": cnames, "unit": group[0]["unit"], "varieties": ids,
                                  "aliases": sorted({clean(a) for a in cat_aliases if clean(a)}, key=str.lower)}
    return {"_note": "Generated by scripts/import_price_sheet.py. Do not edit by hand: edit the Excel sheet and re-run it. "
                     "Distributor prices are ESTIMATES until real quotes replace them in the sheet.",
            "source": Path(path).name, "categories": categories, "varieties": varieties}


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else str(OUT.parent / "punarkoota_price_sheet_v2.xlsx")
    data = build(src)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Read {len(data['varieties'])} varieties in {len({v['category'] for v in data['varieties'].values()})} categories -> {OUT}")
    for cid, c in data["categories"].items():
        print(f"  {c['name']['en']}: ask which of {len(c['varieties'])} varieties")


if __name__ == "__main__":
    main()

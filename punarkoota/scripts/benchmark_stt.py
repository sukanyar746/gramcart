"""Role B2: benchmark Whisper settings against the ground-truth sheet.

Usage (from the project root):
  python scripts/benchmark_stt.py --audio AUDIO_DIR --truth PunarKoota_Ground_Truth.xlsx
  add --check-extractor to score the extractor on the typed transcripts only (no Whisper).
"""
import argparse, csv, os, platform, sys, time, types, unicodedata
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.catalog import Catalog
from app.intent import classify
from app.stt import restricted_language

HINTS = {"kannada": "kn", "telugu": "te", "hindi": "hi", "hinglish": "hi", "english": "en"}
# Names typed in the sheet -> catalog ids. Anything else is not in the catalog.
ITEM_IDS = {"rice": "rice", "dal": "toor_dal", "toor dal": "toor_dal", "sugar": "sugar", "oil": "cooking_oil",
            "cooking oil": "cooking_oil", "atta": "wheat_flour", "wheat flour": "wheat_flour",
            "wheat floar": "wheat_flour", "salt": "salt", "onion": "onion", "ragi": "ragi",
            "jaggery": "jaggery", "tea": "tea", "tea powder": "tea", "coconut oil": "coconut_oil"}


class Sarvam:
    """Sarvam speech-to-text (not translation). The key is read only from SARVAM_API_KEY."""

    def __init__(self):
        self.key = os.environ.get("SARVAM_API_KEY", "").strip()
        if not self.key:
            raise RuntimeError("SARVAM_API_KEY is not set")

    def transcribe(self, path, language=None):
        import requests
        with open(path, "rb") as f:
            data = f.read()
        # Some .mp3 files are really Ogg, so label the upload by its content
        name, mime = ("audio.ogg", "audio/ogg") if data[:4] == b"OggS" else ("audio.mp3", "audio/mpeg")
        r = requests.post("https://api.sarvam.ai/speech-to-text", headers={"api-subscription-key": self.key},
                          data={"model": "saaras:v4", "mode": "transcribe",
                                "language_code": f"{language}-IN" if language else "unknown"},
                          files={"file": (name, data, mime)}, timeout=60)
        if r.status_code != 200:
            raise RuntimeError(f"Sarvam HTTP {r.status_code}: {r.text[:200]}")
        body = r.json()
        return [types.SimpleNamespace(text=body.get("transcript") or "")], types.SimpleNamespace(
            language=body.get("language_code") or "")


def load_model(size, sample):
    if size == "sarvam":
        return Sarvam()
    from faster_whisper import WhisperModel
    model = WhisperModel(size, device="cpu", compute_type="int8")  # same precision as app/stt.py
    list(model.transcribe(sample)[0])  # warm-up, not timed
    return model


def norm(text):
    text = unicodedata.normalize("NFC", text or "").lower()
    # drop punctuation, symbols and invisible joiners; keep Indian-script vowel signs
    text = "".join("" if c in "‌‍" else " " if unicodedata.category(c)[0] in "PS" else c for c in text)
    return " ".join(text.split())


def distance(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def qty_value(v):
    s = str(v or "").strip().lower()
    if s == "half":
        return 0.5
    try:
        return float(s)
    except ValueError:
        return None


def expected_order(row):
    """Catalog items the bot should extract: {(item_id, qty, unit)}, plus names outside the catalog."""
    triples = [(row.get(f"Expected Item {n}"), row.get(f"Quantity {n}"), row.get(f"Unit {n}")) for n in (1, 2)]
    for part in str(row.get("Additional Items (if any)") or "").split(";"):
        bits = [b.strip() for b in part.split(",")]
        if len(bits) == 3:
            triples.append(tuple(bits))
    want, outside = set(), []
    for item, qty, unit in triples:
        name = str(item or "").strip().lower()
        if name in ("", "none"):
            continue
        if name in ITEM_IDS:
            want.add((ITEM_IDS[name], qty_value(qty), str(unit or "").strip().lower()))
        else:
            outside.append(str(item).strip())
    return want, outside


def predicted_order(text, cat):
    cls = classify(text, cat)
    if cls.intent != "order":
        return set()
    got = {(i.item_id, float(i.qty), i.unit) for i in cls.extraction.items}
    return got | {(m, None, "") for m in cls.extraction.missing_qty}


def same_order(want, got):
    strip = lambda s: {(i, q, u if q is not None else "") for i, q, u in s}
    return strip(want) == strip(got)


def load_truth(path):
    values = openpyxl.load_workbook(path, data_only=True)["Ground Truth"].iter_rows(values_only=True)
    head = next(values)
    return [dict(zip(head, r)) for r in values if r[1]]


def show(order):
    return "; ".join(f"{i} {'?' if q is None else q} {u}".strip() for i, q, u in sorted(order, key=str)) or "no order"


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in r) + " |" for r in rows]
    return "\n".join(out) + "\n"


def summary(rows):
    n = len(rows)
    ref_w = sum(r["ref_words"] for r in rows) or 1
    ref_c = sum(r["ref_chars"] for r in rows) or 1
    ok = sum(r["order_correct"] for r in rows)
    real = [r for r in rows if r["expected"] != "no order"]
    return [n, f"{100 * sum(r['word_errors'] for r in rows) / ref_w:.1f}%",
            f"{100 * sum(r['char_errors'] for r in rows) / ref_c:.1f}%", f"{ok}/{n}",
            f"{sum(r['order_correct'] for r in real)}/{len(real)}", f"{sum(r['seconds'] for r in rows) / n:.1f}"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True)
    ap.add_argument("--truth", required=True)
    ap.add_argument("--models", nargs="+", default=["small", "medium"])
    ap.add_argument("--out", default="docs")
    ap.add_argument("--check-extractor", action="store_true")
    args = ap.parse_args()

    cat = Catalog()
    truth = load_truth(args.truth)
    files = {p.name: p for p in Path(args.audio).rglob("*") if p.suffix.lower() in (".mp3", ".ogg", ".wav", ".m4a")}
    names = [r["File Name"] for r in truth]
    problems = [f"No audio for sheet row {n}" for n in names if n not in files]
    problems += [f"Audio not in sheet: {n}" for n in files if n not in names]
    problems += [f"No verified transcript, skipped: {r['File Name']}" for r in truth
                 if r["Verification Status"] != "Verified" or not r["Exact Words Spoken"]]
    usable = [r for r in truth if r["File Name"] in files and r["Verification Status"] == "Verified"
              and r["Exact Words Spoken"]]
    print(f"{len(usable)} of {len(truth)} recordings usable")
    for p in problems:
        print("WARNING:", p)

    if args.check_extractor:
        ok = 0
        for r in usable:
            want, outside = expected_order(r)
            got = predicted_order(r["Exact Words Spoken"], cat)
            good = same_order(want, got)
            ok += good
            print(f"{r['Audio ID']} {'OK  ' if good else 'FAIL'} expected [{show(want)}] got [{show(got)}]"
                  + (f" not in catalog: {', '.join(outside)}" if outside else ""))
        print(f"Extractor on typed transcripts: {ok}/{len(usable)}")
        return

    results, load_errors = [], []
    for size in args.models:
        try:
            model = load_model(size, str(files[usable[0]["File Name"]]))
        except Exception as exc:
            load_errors.append(f"{size}: {type(exc).__name__}: {exc}")
            print("COULD NOT RUN", load_errors[-1])
            continue
        for mode in (("auto", "hint") if size == "sarvam" else ("auto", "auto4", "hint")):
            for r in usable:
                lang = HINTS.get(str(r["Language"]).lower()) if mode == "hint" else None
                path = str(files[r["File Name"]])
                text, detected, error = "", "", ""
                start = time.perf_counter()
                try:
                    if mode == "auto4":
                        lang = restricted_language(model, path)
                    segments, info = model.transcribe(path, language=lang)
                    text = " ".join(s.text.strip() for s in segments).strip()
                    detected = info.language
                except Exception as exc:
                    error = f"{type(exc).__name__}: {exc}"
                seconds = time.perf_counter() - start
                ref, hyp = norm(r["Exact Words Spoken"]), norm(text)
                want, outside = expected_order(r)
                got = predicted_order(text, cat)
                results.append({
                    "model": size, "mode": mode, "file": r["File Name"], "language": r["Language"],
                    "type": r["Recording Type"], "truth": r["Exact Words Spoken"], "transcript": text,
                    "detected": detected, "seconds": round(seconds, 2), "ref_words": len(ref.split()),
                    "word_errors": distance(ref.split(), hyp.split()), "ref_chars": len(ref),
                    "char_errors": distance(ref, hyp), "expected": show(want), "extracted": show(got),
                    "not_in_catalog": ", ".join(outside),
                    "order_correct": int(not error and bool(hyp) and same_order(want, got)), "error": error})
                print(f"{size:6} {mode:4} {r['File Name']} {seconds:5.1f}s {text}")

    if not results:
        sys.exit("No model could run. No results written.")
    out = Path(args.out)
    out.mkdir(exist_ok=True)
    with open(out / "stt_results.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=results[0].keys())
        w.writeheader()
        w.writerows(results)

    configs = sorted({(r["model"], r["mode"]) for r in results}, key=lambda c: (args.models.index(c[0]), c[1]))
    pick = lambda c: [r for r in results if (r["model"], r["mode"]) == c]
    cols = ["Files", "WER", "CER", "Correct result", "Correct order (order files only)", "Avg seconds"]
    md = ["# Speech-to-text results\n", "## Dataset\n",
          f"{len(usable)} of {len(truth)} recordings used, matched to the sheet by file name.\n"]
    md += [f"- {p}" for p in problems]
    md += ["\n## Method\n",
           f"- Models requested: {', '.join(args.models)}. Whisper: faster-whisper, CPU, int8, default decoding. "
           "sarvam: saaras:v4 online API, transcribe mode; its time includes the network.",
           "- auto = Whisper detects the language. auto4 = Whisper detects it but only among kn, te, hi, en. hint = kn, te, hi or en taken from the sheet (Hinglish uses hi).",
           "- WER and CER ignore case and punctuation. Digits versus number words still count as errors.",
           "- Correct result = extracted catalog items, quantities and units match the sheet; items outside the "
           "catalog must not be ordered.",
           f"- Timing excludes model loading. Machine: {platform.platform()}, not necessarily the demo laptop.\n",
           "## Comparison\n",
           table(["Model", "Language"] + cols, [[*c] + summary(pick(c)) for c in configs])]
    if load_errors:
        md += ["Could not run:"] + [f"- {e}" for e in load_errors]
    for title, key in (("By language", "language"), ("By recording type (includes clean versus noisy)", "type")):
        rows = [[*c, v] + summary([r for r in pick(c) if r[key] == v])
                for c in configs for v in sorted({str(r[key]) for r in results}) if any(r[key] == v for r in pick(c))]
        md += [f"## {title}\n", table(["Model", "Mode", key.title()] + cols, rows)]
    best = max(configs, key=lambda c: (sum(r["order_correct"] for r in pick(c)),
                                       -sum(r["char_errors"] for r in pick(c)), -sum(r["seconds"] for r in pick(c))))
    md += ["## Provisional selection\n",
           f"**{best[0]} / {best[1]}**: most correct results, ties broken by CER then speed. "
           "Confirm its speed and memory use on the demo laptop before changing app/stt.py.\n",
           "## Limitations\n",
           "- Very small dataset; each file moves a language score a lot. One speaker per language, so speaker and "
           "language effects cannot be separated.",
           "- Very few noisy recordings. Results do not show how it performs in a real village.",
           "- " + ("Sarvam AI was not tested. " if not any(r["model"] == "sarvam" for r in results) else "")
           + "Bhashini was not tested.\n",
           "## Every transcript\n",
           table(["File", "Model", "Mode", "Detected", "Seconds", "Ground truth", "Whisper", "Extracted", "Correct",
                  "Error"],
                 [[r["file"], r["model"], r["mode"], r["detected"], r["seconds"], r["truth"], r["transcript"],
                   r["extracted"], "yes" if r["order_correct"] else "no", r["error"]] for r in results])]
    (out / "stt_results.md").write_text("\n".join(md), encoding="utf-8")
    print("Wrote", out / "stt_results.md")


if __name__ == "__main__":
    main()

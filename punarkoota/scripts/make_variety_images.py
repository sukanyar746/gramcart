"""Draw simple generic illustrations for every variety in data/price_sheet.json -> data/images/<variety_id>.png.

These are plain drawings (a pile of rice, a bottle, a packet ...), NOT brand packaging or logos.
To use a real product photo, save it as data/images/<variety_id>.jpg: the bot uses .jpg before .png.
Run: python scripts/make_variety_images.py        (needs: pip install pillow)
"""
import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "images"
W = H = 400
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# colour per variety (grain / liquid / powder colour); falls back to the category colour
COLOURS = {
    "sona_masoori_rice": "#f1ead6", "basmati_rice": "#f6f0dc", "idli_rice": "#e8dcc0",
    "angoor_toor_dal": "#e3b23c", "shivalinga_toor_dal": "#d79a2b",
    "sunpure_sunflower_oil": "#f2c230", "gold_winner_sunflower_oil": "#f5cf47", "freedom_sunflower_oil": "#eab820",
    "tata_salt": "#f4f4f4", "annapurna_salt": "#ecebe6", "msp_salt": "#e2e0d6",
    "tata_tea": "#6b3f1d", "red_label_tea": "#7a2f1b", "3_roses_tea": "#56331a",
    "gayatri_coffee_powder": "#4a2c17", "green_label_coffee_powder": "#5e3a1f",
    "sugar": "#fafafa", "wheat_flour": "#efe0bd", "moong_dal": "#c6c55a", "chana_dal": "#e0a830",
    "jaggery": "#a8631a", "red_chilli_powder": "#c62818", "onion": "#b8567a", "tomato": "#d8301f",
    "brinjal": "#5b2a6b", "potato": "#b99560", "carrot": "#ee7a1c",
}
SHAPE = {"rice": "pile", "toor_dal": "pile", "salt": "pile", "sugar": "pile", "wheat_flour": "pile", "moong_dal": "pile",
         "chana_dal": "pile", "red_chilli_powder": "pile", "tea_powder": "pile", "coffee_powder": "pile",
         "sunflower_oil": "bottle", "jaggery": "block", "onion": "onion", "tomato": "round", "potato": "round",
         "brinjal": "brinjal", "carrot": "carrot"}
GRAIN = {"rice": "long", "basmati": "long", "moong_dal": "dot", "toor_dal": "dot", "chana_dal": "dot"}


def shade(hexcol, f):
    c = [int(hexcol[i:i + 2], 16) for i in (1, 3, 5)]
    return tuple(max(0, min(255, int(x * f))) for x in c)


def draw_pile(d, col, kind, rnd):
    d.ellipse((60, 250, 340, 330), fill=shade(col, 0.8))
    d.polygon([(70, 290), (200, 110), (330, 290)], fill=col)
    d.ellipse((70, 255, 330, 325), fill=col)
    for _ in range(260):
        x, y = rnd.randint(95, 305), rnd.randint(150, 300)
        if abs(x - 200) > (y - 110) * 0.72 + 8:
            continue
        if kind == "long":
            d.line((x, y, x + 9, y + 3), fill=shade(col, 0.82), width=3)
        else:
            d.ellipse((x, y, x + 7, y + 6), fill=shade(col, 0.82 if rnd.random() < .5 else 1.12))


def draw_bottle(d, col):
    d.rounded_rectangle((135, 150, 265, 340), 22, fill=shade(col, 1.0), outline=(90, 90, 90), width=3)
    d.rectangle((175, 90, 225, 150), fill=shade(col, 0.95), outline=(90, 90, 90), width=3)
    d.rectangle((172, 70, 228, 92), fill=(220, 40, 40))
    d.rectangle((150, 215, 250, 290), fill=(255, 255, 255))
    d.ellipse((185, 232, 215, 272), fill=col)


def draw_veg(d, kind, col):
    if kind == "carrot":
        d.polygon([(130, 120), (270, 150), (110, 330)], fill=col)
        for x in (130, 160, 190):
            d.ellipse((x - 20, 70, x + 20, 150), fill=(60, 150, 60))
    elif kind == "brinjal":
        d.ellipse((120, 130, 290, 340), fill=col)
        d.polygon([(190, 130), (250, 100), (230, 150)], fill=(70, 140, 60))
    elif kind == "block":
        d.polygon([(100, 200), (250, 170), (320, 220), (170, 260)], fill=shade(col, 1.2))
        d.polygon([(100, 200), (170, 260), (170, 330), (100, 270)], fill=col)
        d.polygon([(170, 260), (320, 220), (320, 290), (170, 330)], fill=shade(col, 0.8))
    else:
        d.ellipse((90, 120, 310, 330), fill=col)
        if kind == "round":
            d.ellipse((165, 105, 235, 150), fill=(60, 150, 60))
        if kind == "onion":
            d.polygon([(190, 130), (200, 70), (210, 130)], fill=shade(col, 0.8))


def make(vid, v):
    rnd = random.Random(vid)
    col = COLOURS.get(vid, "#cccccc")
    img = Image.new("RGB", (W, H), (250, 247, 240))
    d = ImageDraw.Draw(img)
    shape = SHAPE.get(v["category"], "pile")
    if shape == "pile":
        draw_pile(d, col, "long" if "rice" in v["category"] else "dot", rnd)
    elif shape == "bottle":
        draw_bottle(d, col)
    else:
        draw_veg(d, shape, col)
    name = v["name"]["en"]
    f = ImageFont.truetype(FONT, 24 if len(name) < 24 else 19)
    d.text((W // 2, 372), name, font=f, fill=(40, 40, 40), anchor="mm")
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / f"{vid}.png")


if __name__ == "__main__":
    sheet = json.load(open(ROOT / "data" / "price_sheet.json", encoding="utf-8"))
    for vid, v in sheet["varieties"].items():
        make(vid, v)
    print(f"Wrote {len(sheet['varieties'])} images to {OUT}")

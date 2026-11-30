#!/usr/bin/env python3
"""Слайди для каруселей Instagram у стилі «дерзкий психолог» (до НР 2027: червоний / зелений / кремовий).

Використання з коду:
    from ig_slides import photo, text_slide
    photo("05-медіа/...", "out.jpg")
    text_slide("out.jpg", bg="green", lines=[("Заголовок", "h"), ("акцент", "accent"), ("текст", "body")])

Стилі рядків: h — великий заголовок; accent — курсив червоним на кремовій плашці;
body — звичайний текст; small — дрібний підпис; hand — рукописний.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1350
FONTS = Path(__file__).resolve().parent / "fonts"
RED, GREEN, CREAM, GOLD, INK = (158, 27, 34), (24, 52, 40), (246, 240, 230), (201, 162, 91), (40, 30, 30)
BG = {"red": RED, "green": GREEN, "cream": CREAM}
HANDLE = "@irina_artcouch_psy"

def font(name, size, weight):
    f = ImageFont.truetype(str(FONTS / name), size)
    try: f.set_variation_by_axes([weight])
    except Exception: pass
    return f

def fit(src):
    im = Image.open(src).convert("RGB")
    s = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    l, t = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((l, t, l + W, t + H))

def wrap(d, text, f, maxw):
    out = []
    for para in text.split("\n"):
        cur = ""
        for w in para.split():
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) <= maxw: cur = t
            else: out.append(cur); cur = w
        out.append(cur)
    return out

def photo(src, out):
    fit(src).save(out, "JPEG", quality=93)

def text_slide(out, lines, bg="green", photo_bg=None, darken=150, num=None):
    """lines: [(текст, стиль)]. bg: red|green|cream. photo_bg: картинка під текстом (затемнюється)."""
    if photo_bg:
        im = fit(photo_bg).convert("RGBA")
        im = Image.alpha_composite(im, Image.new("RGBA", (W, H), BG[bg] + (darken,)))
    else:
        im = Image.new("RGBA", (W, H), BG[bg] + (255,))
    d = ImageDraw.Draw(im)
    light = bg != "cream" or photo_bg
    fg = CREAM if light else INK
    st = {
        "h": (font("PlayfairDisplay-VF.ttf", 82, 800), fg, 100),
        "accent": (font("PlayfairDisplay-Italic-VF.ttf", 86, 700), RED if bg != "red" else CREAM, 104),
        "body": (font("Montserrat-VF.ttf", 44, 400), fg, 64),
        "small": (font("Montserrat-VF.ttf", 32, 500), GOLD, 46),
        "hand": (font("Caveat-VF.ttf", 84, 600), GOLD if light else RED, 96),
    }
    X, MAXW = 90, W - 180
    blocks = []
    for text, kind in lines:
        if kind in (None, "gap"): blocks.append(("gap", None, None, 36)); continue
        f, c, lh = st[kind]
        for l in wrap(d, text, f, MAXW): blocks.append((l, f, c, lh, kind))
    total = sum(b[3] for b in blocks)
    y = max(140, (H - total) // 2)
    for b in blocks:
        if b[0] == "gap": y += b[3]; continue
        l, f, c, lh, kind = b
        if kind == "accent" and bg != "red":
            bb = d.textbbox((X, y), l, font=f)
            d.rectangle((bb[0] - 16, bb[1] - 10, bb[2] + 16, bb[3] + 14), fill=CREAM if not (bg == "cream" and not photo_bg) else (255, 255, 255))
        d.text((X, y), l, font=f, fill=c); y += lh
    d.text((X, H - 110), HANDLE, font=font("Caveat-VF.ttf", 44, 600), fill=GOLD if light else RED)
    if num: d.text((W - 90 - d.textlength(num, font=st["small"][0]), H - 100), num, font=st["small"][0], fill=GOLD)
    im.convert("RGB").save(out, "JPEG", quality=93)

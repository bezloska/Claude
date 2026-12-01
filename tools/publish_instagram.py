#!/usr/bin/env python3
"""Публікація в Instagram @irina_artcouch_psy з файлу чернетки.

  python3 tools/publish_instagram.py <чернетка.md> <ранок|день|вечір> --photo 05-медіа/... [--photo ...] [--story] [--dry]

Розділ шукається за заголовком '## 📸 Instagram <ранок|день|вечір>' (без цього заголовка — помилка).
Одна --photo → звичайний пост, 2–10 → карусель, --story → сторіз (одна картинка, без підпису).
Картинки конвертуються в JPG у ig/ (латинські назви), пушаться в публічний репозиторій,
Instagram забирає їх за посиланням raw.githubusercontent.com.
Ключ підставляє проксі середовища для graph.facebook.com (маркер системного користувача Meta).
"""
import json, os, re, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path

API = "https://graph.facebook.com/v21.0"
IG_USER = "17841402200085494"  # irina_artcouch_psy
REPO_RAW = "https://raw.githubusercontent.com/bezloska/Claude"
ROOT = Path(__file__).resolve().parent.parent
JPG_DIR = ROOT / "ig"  # латиницею: Instagram не забирає файли з кириличних шляхів
CAPTION_LIMIT = 2200

def section(path, key):
    t = open(path, encoding="utf-8").read()
    m = re.search(r"^## [^\n]*Instagram[^\n]*%s[^\n]*\n(.*?)(?=^## |\Z)" % key, t, re.S | re.M | re.I)
    if not m: sys.exit(f"Розділ 'Instagram {key}' не знайдено")
    return m.group(1).strip()

def call(path, data=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(f"{API}/{path}", data=body,
                                 headers={"Authorization": "Bearer " + os.environ.get("IG_ACCESS_TOKEN", "proxy-injected")})
    try:
        return json.load(urllib.request.urlopen(req))
    except urllib.error.HTTPError as e:
        sys.exit(f"Instagram API {e.code}: {e.read().decode()}")

def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], check=True, capture_output=True, text=True).stdout.strip()

def to_jpg(src):
    from PIL import Image
    src = (ROOT / src) if not Path(src).is_absolute() else Path(src)
    rel = src.relative_to(ROOT / "05-медіа").with_suffix(".jpg")
    tr = dict(zip("абвгґдеєжзиіїйклмнопрстуфхцчшщьюя'", "a b v h g d e ie zh z y i i i k l m n o p r s t u f kh ts ch sh shch  iu ia ".split(" ")))
    name = "".join(tr.get(c, c) for c in "-".join(rel.parts).lower())
    dst = JPG_DIR / re.sub(r"[^a-z0-9.\-]+", "-", name)
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:  # перегенерувати, якщо слайд змінився
        JPG_DIR.mkdir(parents=True, exist_ok=True)
        im = Image.open(src).convert("RGB")
        w, h = im.size  # Instagram: співвідношення від 4:5 до 1.91:1
        if h / w > 1.25:
            nh = int(w * 1.25); top = (h - nh) // 2; im = im.crop((0, top, w, top + nh))
        elif w / h > 1.91:
            nw = int(h * 1.91); left = (w - nw) // 2; im = im.crop((left, 0, left + nw, h))
        im.save(dst, "JPEG", quality=92)
    return dst

def publish_files(files):
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    git("add", *[str(f) for f in files])
    if git("diff", "--cached", "--name-only"):
        git("commit", "-m", "Instagram: картинки до публікації")
    for i in range(4):
        try: git("push", "-u", "origin", branch); break
        except subprocess.CalledProcessError:
            time.sleep(2 ** (i + 1))
    else: sys.exit("Не вдалося запушити картинки")
    sha = git("rev-parse", "HEAD")  # посилання на конкретний коміт — без застарілого кешу raw.githubusercontent
    urls = [f"{REPO_RAW}/{sha}/" + urllib.parse.quote(str(f.relative_to(ROOT))) for f in files]
    for u in urls:  # чекаємо, поки GitHub віддасть файл
        for _ in range(20):
            try:
                if urllib.request.urlopen(urllib.request.Request(u, method="HEAD")).status == 200: break
            except Exception: pass
            time.sleep(3)
        else: sys.exit(f"Картинка недоступна за посиланням: {u}")
    return urls

def wait_ready(cid):
    for _ in range(30):
        s = call(f"{cid}?fields=status_code,status").get("status_code")
        if s == "FINISHED": return
        if s in ("ERROR", "EXPIRED"): sys.exit(f"Контейнер {cid}: {s}")
        time.sleep(3)
    sys.exit(f"Контейнер {cid} не обробився вчасно")

def main():
    a = sys.argv[1:]; dry = "--dry" in a; story = "--story" in a
    photos = [a[i + 1] for i, x in enumerate(a) if x == "--photo"]
    path, key = a[0], a[1]
    if not photos: sys.exit("Instagram потребує хоча б одну --photo")
    if story and len(photos) > 1: sys.exit("Сторіз — одна картинка")
    if len(photos) > 10: sys.exit("Карусель — до 10 картинок")
    caption = ""
    if not story:
        caption = section(path, key)
        caption = "\n".join(l for l in caption.splitlines() if not l.startswith("(")).strip()
        caption = re.sub(r"\*\*(.+?)\*\*", r"\1", caption)
        if len(caption) > CAPTION_LIMIT: sys.exit(f"Підпис {len(caption)} симв. > {CAPTION_LIMIT}")
        if caption.count("#") > 30: sys.exit("Більше 30 хештегів")
    jpgs = [to_jpg(p) for p in photos]
    kind = "STORY" if story else ("CAROUSEL" if len(jpgs) > 1 else "POST")
    print(f"{kind}: {len(jpgs)} картинк., підпис {len(caption)} симв.")
    if dry:
        print(caption); print([str(j.relative_to(ROOT)) for j in jpgs]); return
    urls = publish_files(jpgs)
    if kind == "STORY":
        cid = call(f"{IG_USER}/media", {"image_url": urls[0], "media_type": "STORIES"})["id"]
    elif kind == "POST":
        cid = call(f"{IG_USER}/media", {"image_url": urls[0], "caption": caption})["id"]
    else:
        kids = [call(f"{IG_USER}/media", {"image_url": u, "is_carousel_item": "true"})["id"] for u in urls]
        for k in kids: wait_ready(k)
        cid = call(f"{IG_USER}/media", {"media_type": "CAROUSEL", "children": ",".join(kids), "caption": caption})["id"]
    wait_ready(cid)
    mid = call(f"{IG_USER}/media_publish", {"creation_id": cid})["id"]
    print(mid, call(f"{mid}?fields=permalink").get("permalink", ""))

main()

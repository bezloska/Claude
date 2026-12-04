#!/usr/bin/env python3
"""TikTok вручну: надіслати Ірині в особистий чат із ботом @pidtrimkaMAK_bot карусель і текст,
щоб вона сама виставила пост у TikTok.

  python3 tools/send_tiktok.py <чернетка.md> <ранок|день|вечір> --photo 05-медіа/... [--photo ...] [--title "..."] [--dry]

Текст береться з розділу '## 🎵 TikTok <слот>', а якщо його немає — з '## 📸 Instagram <слот>' (без **).
Картинки йдуть альбомом (до 10 в одному), текст — окремим повідомленням, щоб його було легко скопіювати.
Токен бота — у TELEGRAM_BOT_TOKEN (не друкувати).
"""
import argparse, json, os, re, sys, urllib.request, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHAT = 648652439  # особистий чат Ірини з ботом

def section(path, key):
    t = open(path, encoding="utf-8").read()
    for net in ("TikTok", "Instagram"):
        m = re.search(r"^## [^\n]*%s[^\n]*%s[^\n]*\n(.*?)(?=^## |\Z)" % (net, key), t, re.S | re.M | re.I)
        if m: return m.group(1).strip().replace("**", "")
    sys.exit(f"Розділ 'TikTok/Instagram {key}' не знайдено")

def api(method, fields, files=None):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/{method}"
    b = uuid.uuid4().hex; body = b""
    for k, v in fields.items():
        body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for k, p in (files or {}).items():
        body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{k}.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode()
        body += Path(p).read_bytes() + b"\r\n"
    body += f"--{b}--\r\n".encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    try:
        r = json.load(urllib.request.urlopen(req))
    except urllib.error.HTTPError as e:
        sys.exit(f"Telegram {e.code}: {e.read().decode()}")
    if not r.get("ok"): sys.exit(f"Telegram: {r}")
    return r["result"]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("draft"); ap.add_argument("slot")
    ap.add_argument("--photo", action="append", default=[])
    ap.add_argument("--title", default="")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    text = section(a.draft, a.slot)
    photos = [ROOT / p if not Path(p).is_absolute() else Path(p) for p in a.photo]
    for p in photos:
        if not p.exists(): sys.exit(f"Немає файлу: {p}")
    head = f"🎵 TikTok на сьогодні{(' · ' + a.title) if a.title else ''}\nКарусель — {len(photos)} фото (по порядку), текст — наступним повідомленням. Музику додай у TikTok."
    if a.dry:
        print(head, "\n---\n", text, f"\n---\n{len(text)} симв.", [str(p) for p in photos]); return
    api("sendMessage", {"chat_id": CHAT, "text": head})
    for i in range(0, len(photos), 10):
        chunk = photos[i:i + 10]
        if len(chunk) == 1:
            api("sendPhoto", {"chat_id": CHAT}, {"photo": chunk[0]})
        else:
            media = [{"type": "photo", "media": f"attach://p{j}"} for j in range(len(chunk))]
            api("sendMediaGroup", {"chat_id": CHAT, "media": json.dumps(media)}, {f"p{j}": p for j, p in enumerate(chunk)})
    m = api("sendMessage", {"chat_id": CHAT, "text": text})
    print("OK, message_id", m["message_id"])

if __name__ == "__main__":
    main()

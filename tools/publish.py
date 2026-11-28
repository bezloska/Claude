#!/usr/bin/env python3
"""Публікація в Telegram-канал з файлу чернетки.

  python3 tools/publish.py <чернетка.md> <ранок|день|вечір> [--photo шлях] [--dry]

Розділ шукається за заголовком '## <emoji> Ранок/День/Вечір'.
Для 'день' з рядком 'Питання:' і пунктами '- ' публікується анонімне опитування.
**жирний** -> <b>. Підпис до фото ≤1024 символів, інакше фото і текст окремо.
Токен — зі змінної TELEGRAM_BOT_TOKEN.
"""
import html, json, os, re, sys, urllib.request, uuid

CHAT = "@psy_mak_infa"
KEYS = {"ранок": "Ранок", "день": "День", "вечір": "Вечір"}

def section(path, key):
    t = open(path, encoding="utf-8").read()
    m = re.search(r"^## [^\n]*%s[^\n]*\n(.*?)(?=^## |\Z)" % KEYS[key], t, re.S | re.M)
    if not m: sys.exit(f"Розділ {key} не знайдено")
    return m.group(1).strip()

def to_html(s):
    s = html.escape(s, quote=False)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)

def call(method, data=None, files=None):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/{method}"
    if files:
        b = uuid.uuid4().hex; body = b""
        for k, v in data.items():
            body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        for k, p in files.items():
            body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="img.png"\r\nContent-Type: image/png\r\n\r\n'.encode() + open(p, "rb").read() + b"\r\n"
        body += f"--{b}--\r\n".encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    else:
        req = urllib.request.Request(url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req))
    if not r.get("ok"): sys.exit(r)
    return r["result"]["message_id"]

def main():
    a = sys.argv[1:]; dry = "--dry" in a
    photo = a[a.index("--photo") + 1] if "--photo" in a else None
    path, key = a[0], a[1]
    text = section(path, key)
    text = "\n".join(l for l in text.splitlines() if not l.startswith("(")).strip()
    ids = []
    if key == "день" and "Питання:" in text:
        q = re.search(r"Питання:\s*(.+)", text).group(1).strip()
        opts = [l[2:].strip() for l in text.splitlines() if l.startswith("- ")]
        if dry: print("POLL", q, opts); return
        ids.append(call("sendPoll", {"chat_id": CHAT, "question": q, "options": [{"text": o} for o in opts], "is_anonymous": True}))
    else:
        h = to_html(text)
        if dry: print(len(h), "chars, photo:", photo); print(h[:300]); return
        if photo and len(h) <= 1024:
            ids.append(call("sendPhoto", {"chat_id": CHAT, "caption": h, "parse_mode": "HTML"}, {"photo": photo}))
        else:
            if photo: ids.append(call("sendPhoto", {"chat_id": CHAT}, {"photo": photo}))
            ids.append(call("sendMessage", {"chat_id": CHAT, "text": h, "parse_mode": "HTML"}))
    for i in ids: print(f"https://t.me/psy_mak_infa/{i}")

main()

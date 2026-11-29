#!/usr/bin/env python3
"""Публікація в Telegram-канал з файлу чернетки.

  python3 tools/publish.py <чернетка.md> <ранок|день|вечір> [--photo шлях] [--threads] [--image-url URL] [--dry]

--threads — також опублікувати в Threads (@irina_artcouch_psy): довгий текст — ланцюжком по ≤480 символів.
--only-threads — тільки Threads. --image-url — публічне посилання на картинку для Threads (кілька через кому = карусель).
Публічні картинки — репозиторій bezloska/irina-media (/home/user/irina-media), посилання https://raw.githubusercontent.com/bezloska/irina-media/main/<шлях>.
Ключ Threads підставляє проксі (network secret для graph.threads.net).

Розділ шукається за заголовком '## <emoji> Ранок/День/Вечір'.
Для 'день' з рядком 'Питання:' і пунктами '- ' публікується анонімне опитування.
**жирний** -> <b>. Підпис до фото ≤1024 символів, інакше фото і текст окремо.
Токен — зі змінної TELEGRAM_BOT_TOKEN.
"""
import html, json, os, re, sys, time, urllib.parse, urllib.request, uuid

CHAT = "@psy_mak_infa"
KEYS = {"ранок": "Ранок", "день": "День", "вечір": "Вечір", "пост": "Пост"}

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
            body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="img{'.png' if p.endswith('.png') else '.jpg'}"\r\nContent-Type: {'image/png' if p.endswith('.png') else 'image/jpeg'}\r\n\r\n'.encode() + open(p, "rb").read() + b"\r\n"
        body += f"--{b}--\r\n".encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    else:
        req = urllib.request.Request(url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req))
    if not r.get("ok"): sys.exit(r)
    res = r["result"]
    return res[0]["message_id"] if isinstance(res, list) else res["message_id"]

LIMIT = 480
TG_CTA = "Ще більше технік з картами — у моєму Telegram-каналі 👉 https://t.me/psy_mak_infa"

def threads_chunks(text):
    """Розбити текст на шматки ≤LIMIT символів по рядках (для ланцюжка в Threads)."""
    plain = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    out, cur = [], ""
    for line in plain.split("\n"):
        while len(line) > LIMIT:
            cut = line.rfind(". ", 0, LIMIT) + 1 or LIMIT
            if cur.strip(): out.append(cur.strip()); cur = ""
            out.append(line[:cut].strip()); line = line[cut:].strip()
        if cur and len(cur) + 1 + len(line) > LIMIT:
            out.append(cur.strip()); cur = line
        else:
            cur = (cur + "\n" + line) if cur else line
    if cur.strip(): out.append(cur.strip())
    return out

def th_post(path, data):
    req = urllib.request.Request("https://graph.threads.net/v1.0/" + path, data=urllib.parse.urlencode(data).encode())
    try:
        return json.load(urllib.request.urlopen(req))
    except urllib.error.HTTPError as e:
        sys.exit("Threads: " + e.read().decode())

def threads_publish(text, image_url=None, dry=False):
    chunks = threads_chunks(text)
    urls = image_url.split(",") if image_url else []
    if dry:
        print("Threads images:", urls)
        for c in chunks: print(f"--- [{len(c)}]\n{c}")
        return
    reply_to, first = None, None
    for i, c in enumerate(chunks):
        d = {"media_type": "TEXT", "text": c}
        if i == 0 and len(urls) == 1: d = {"media_type": "IMAGE", "image_url": urls[0], "text": c}
        if i == 0 and len(urls) > 1:
            kids = [th_post("me/threads", {"media_type": "IMAGE", "image_url": u, "is_carousel_item": "true"})["id"] for u in urls]
            time.sleep(10)
            d = {"media_type": "CAROUSEL", "children": ",".join(kids), "text": c}
        if reply_to: d["reply_to_id"] = reply_to
        cid = th_post("me/threads", d)["id"]
        time.sleep(10 if i == 0 and urls else 3)
        pid = th_post("me/threads_publish", {"creation_id": cid})["id"]
        reply_to = pid; first = first or pid
    link = json.load(urllib.request.urlopen(f"https://graph.threads.net/v1.0/{first}?fields=permalink"))["permalink"]
    print(link)

def main():
    a = sys.argv[1:]; dry = "--dry" in a
    only_threads = "--only-threads" in a
    image_url = a[a.index("--image-url") + 1] if "--image-url" in a else None
    photo = a[a.index("--photo") + 1] if "--photo" in a else None
    album = a[a.index("--album") + 1].split(",") if "--album" in a else None
    path, key = a[0], a[1]
    text = section(path, key)
    text = "\n".join(l for l in text.splitlines() if not l.startswith("(")).strip()
    ids = []
    if only_threads or "--threads" in a:
        th = text
        if key == "день" and "Питання:" in text:
            # Опитування в Threads — питанням з варіантами, відповідь у коментарях
            q = re.search(r"Питання:\s*(.+)", text).group(1).strip()
            opts = [l[2:].strip() for l in text.splitlines() if l.startswith("- ")]
            th = q + "\n\n" + "\n".join(f"{i}. {o}" for i, o in enumerate(opts, 1)) + "\n\nНапиши в коментарях цифру — або свій варіант 💛"
        if key == "вечір":
            th = th.rstrip() + "\n\n" + TG_CTA
        threads_publish(th, image_url, dry)
        if only_threads: return
    if key == "день" and "Питання:" in text:
        q = re.search(r"Питання:\s*(.+)", text).group(1).strip()
        opts = [l[2:].strip() for l in text.splitlines() if l.startswith("- ")]
        if dry: print("POLL", q, opts); return
        ids.append(call("sendPoll", {"chat_id": CHAT, "question": q, "options": [{"text": o} for o in opts], "is_anonymous": True}))
    else:
        h = to_html(text)
        if dry: print(len(h), "chars, photo:", photo); print(h[:300]); return
        if album:
            media = [{"type": "photo", "media": f"attach://p{i}"} for i in range(len(album))]
            if len(h) <= 1024:
                media[0].update(caption=h, parse_mode="HTML")
            files = {f"p{i}": f for i, f in enumerate(album)}
            mid = call("sendMediaGroup", {"chat_id": CHAT, "media": json.dumps(media)}, files)
            ids.append(mid)
            if len(h) > 1024:
                ids.append(call("sendMessage", {"chat_id": CHAT, "text": h, "parse_mode": "HTML"}))
        elif photo and len(h) <= 1024:
            ids.append(call("sendPhoto", {"chat_id": CHAT, "caption": h, "parse_mode": "HTML"}, {"photo": photo}))
        else:
            if photo: ids.append(call("sendPhoto", {"chat_id": CHAT}, {"photo": photo}))
            ids.append(call("sendMessage", {"chat_id": CHAT, "text": h, "parse_mode": "HTML"}))
    for i in ids: print(f"https://t.me/psy_mak_infa/{i}")

main()

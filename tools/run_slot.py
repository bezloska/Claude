#!/usr/bin/env python3
"""Публікує всі пости слоту з 03-чернетки/схеми-14-17.json.
  python3 tools/run_slot.py 2026-12-14 07:00 [--dry]
Ідемпотентно: якщо в журналі вже є мітка [slot ДАТА ЧАС мережа] — пропускає.
Telegram: «Питання:» → анонімне опитування; photo → картинка з підписом (≤1024) одним постом.
Threads: текст (+ одна картинка за image_url) і перший коментар-відповідь (comment)."""
import html, json, os, re, sys, time, urllib.parse, urllib.request, uuid
D, T = sys.argv[1], sys.argv[2]; DRY = "--dry" in sys.argv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = os.path.join(ROOT, "04-опубліковано/журнал.md")
data = json.load(open(os.path.join(ROOT, "03-чернетки/схеми-14-17.json"), encoding="utf-8"))
CHAT = "@psy_mak_infa"

def tg(method, data, files=None):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/{method}"
    if files:
        b = uuid.uuid4().hex; body = b""
        for k, v in data.items():
            body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        for k, p in files.items():
            body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="img.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode() + open(p, "rb").read() + b"\r\n"
        body += f"--{b}--\r\n".encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    else:
        req = urllib.request.Request(url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req)); assert r["ok"], r
    return r["result"]["message_id"]

def th(path, d):
    req = urllib.request.Request("https://graph.threads.net/v1.0/" + path, data=urllib.parse.urlencode(d).encode())
    try: return json.load(urllib.request.urlopen(req))
    except urllib.error.HTTPError as e: sys.exit("Threads: " + e.read().decode())

def th_post(d, wait=4):
    cid = th("me/threads", d)["id"]; time.sleep(wait)
    return th("me/threads_publish", {"creation_id": cid})["id"]

def html_(s): return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(s, quote=False))
def plain(s): return re.sub(r"\*\*(.+?)\*\*", r"\1", s)

journal = open(J, encoding="utf-8").read()
for s in data.get(D, []):
    if s["time"] != T: continue
    mark = f"[slot {D} {T} {s['net']}]"
    if mark in journal: print("skip (вже є):", mark); continue
    if DRY: print("DRY", mark, len(s["text"]), s.get("photo") or s.get("image_url") or "", "| comment:", bool(s.get("comment"))); continue
    if s["net"] == "telegram":
        t = s["text"]
        if t.startswith("Питання:"):
            q = t.split("\n")[0][len("Питання:"):].strip()
            opts = [l[2:].strip() for l in t.splitlines() if l.startswith("- ")]
            mid = tg("sendPoll", {"chat_id": CHAT, "question": q, "options": [{"text": o} for o in opts], "is_anonymous": True})
        elif s.get("photos"):
            fl={f"p{i}":os.path.join(ROOT,x) for i,x in enumerate(s["photos"])}
            media=[{"type":"photo","media":f"attach://p{i}"} for i in range(len(fl))]
            long_=len(t)>1000
            if not long_: media[0].update({"caption":html_(t),"parse_mode":"HTML"})
            url=f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/sendMediaGroup"
            b=uuid.uuid4().hex; body=f'--{b}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{CHAT}\r\n--{b}\r\nContent-Disposition: form-data; name="media"\r\n\r\n{json.dumps(media)}\r\n'.encode()
            for k,fp in fl.items():
                body+=f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{k}.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode()+open(fp,"rb").read()+b"\r\n"
            body+=f"--{b}--\r\n".encode()
            r=json.load(urllib.request.urlopen(urllib.request.Request(url,data=body,headers={"Content-Type":f"multipart/form-data; boundary={b}"})))
            assert r["ok"], r; mid=r["result"][0]["message_id"]
            if long_: tg("sendMessage", {"chat_id": CHAT, "text": html_(t), "parse_mode": "HTML", "link_preview_options": {"is_disabled": True}})
        elif s.get("photo"):
            mid = tg("sendPhoto", {"chat_id": CHAT, "caption": html_(t), "parse_mode": "HTML"}, {"photo": os.path.join(ROOT, s["photo"])})
        else:
            mid = tg("sendMessage", {"chat_id": CHAT, "text": html_(t), "parse_mode": "HTML"})
        link = f"https://t.me/psy_mak_infa/{mid}"
    else:
        d = {"media_type": "TEXT", "text": plain(s["text"])}
        if s.get("image_url"): d = {"media_type": "IMAGE", "image_url": s["image_url"], "text": plain(s["text"])}
        pid = th_post(d, 10 if s.get("image_url") else 4)
        if s.get("comment"):
            time.sleep(3); th_post({"media_type": "TEXT", "text": s["comment"], "reply_to_id": pid})
        link = json.load(urllib.request.urlopen(f"https://graph.threads.net/v1.0/{pid}?fields=permalink"))["permalink"]
    first = s["text"].split("\n")[0].replace("**", "")[:60]
    line = f"| {D} | {'Telegram @psy_mak_infa' if s['net']=='telegram' else 'Threads @irina_artcouch_psy'} | {T} схеми: {first} {mark} | {link} |\n"
    open(J, "a", encoding="utf-8").write(line); journal += line
    print(link)

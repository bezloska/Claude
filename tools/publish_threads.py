#!/usr/bin/env python3
"""Публікація в Threads з файлу чернетки.

  python3 tools/publish_threads.py <чернетка.md> <ранок|день|вечір> [--image-url URL] [--dry]

Розділ шукається за заголовком '## 🧵 Threads <ранок|день|вечір>'.
Рядок '---' ділить текст на ланцюжок: перший пост + відповіді на нього.
Кожна частина ≤500 символів (ліміт Threads). **жирний** знімається — Threads не має форматування.
Картинка — лише за публічним посиланням (--image-url), до першого поста.
Токен — THREADS_ACCESS_TOKEN або ключ, який підставляє проксі середовища для graph.threads.net.
"""
import json, os, re, sys, time, urllib.parse, urllib.request

API = "https://graph.threads.net/v1.0"
LIMIT = 500

def section(path, key):
    t = open(path, encoding="utf-8").read()
    m = re.search(r"^## [^\n]*Threads[^\n]*%s[^\n]*\n(.*?)(?=^## |\Z)" % key, t, re.S | re.M | re.I)
    if not m: sys.exit(f"Розділ 'Threads {key}' не знайдено")
    return m.group(1).strip()

def call(path, data=None):
    token = os.environ.get("THREADS_ACCESS_TOKEN", "proxy-injected")
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(f"{API}/{path}", data=body, headers={"Authorization": f"Bearer {token}"})
    try:
        return json.load(urllib.request.urlopen(req))
    except urllib.error.HTTPError as e:
        sys.exit(f"Threads API {e.code}: {e.read().decode()}")

def main():
    a = sys.argv[1:]; dry = "--dry" in a
    image = a[a.index("--image-url") + 1] if "--image-url" in a else None
    path, key = a[0], a[1]
    text = section(path, key)
    text = "\n".join(l for l in text.splitlines() if not l.startswith("(")).strip()
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    parts = [p.strip() for p in re.split(r"^---\s*$", text, flags=re.M) if p.strip()]
    for i, p in enumerate(parts, 1):
        print(f"[{i}/{len(parts)}] {len(p)} симв." + (" — ЗАДОВГО!" if len(p) > LIMIT else ""))
    if any(len(p) > LIMIT for p in parts): sys.exit("Скороти частини до 500 символів")
    if dry:
        for p in parts: print("-" * 20); print(p)
        print("image:", image); return
    reply_to, first = None, None
    for i, p in enumerate(parts):
        d = {"media_type": "TEXT", "text": p}
        if i == 0 and image: d.update(media_type="IMAGE", image_url=image)
        if reply_to: d["reply_to_id"] = reply_to
        cid = call("me/threads", d)["id"]
        time.sleep(30 if d["media_type"] == "IMAGE" else 3)  # Meta радить чекати, поки контейнер обробиться
        reply_to = call("me/threads_publish", {"creation_id": cid})["id"]
        first = first or reply_to
    print(call(f"{first}?fields=permalink").get("permalink", first))

main()

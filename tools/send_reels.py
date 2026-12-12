#!/usr/bin/env python3
"""Reels (Ірина знімає сама): надіслати їй в особистий чат із ботом обкладинку і сценарій Reels.

  python3 tools/send_reels.py 03-чернетки/reels/<файл>.md --cover 05-медіа/instagram/reels/<обкладинка>.jpg [--dry]

Обкладинка — фото-документом (щоб Telegram не стискав), сценарій — окремим повідомленням без ** (легко скопіювати).
Токен бота — у TELEGRAM_BOT_TOKEN (не друкувати).
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from send_tiktok import api, CHAT, ROOT

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("draft"); ap.add_argument("--cover", required=True); ap.add_argument("--dry", action="store_true")
    ap.add_argument("--extra", action="append", default=[], help="додаткові картинки (документом), напр. кадр із картами")
    a = ap.parse_args()
    lines = open(a.draft, encoding="utf-8").read().strip().splitlines()
    title = lines[0].lstrip("# ").strip()
    body = "\n".join(l for l in lines[1:] if not l.startswith(("Обкладинка:", "Кадр із картами"))).strip().replace("**", "")
    cover = ROOT / a.cover if not Path(a.cover).is_absolute() else Path(a.cover)
    if not cover.exists(): sys.exit(f"Немає файлу: {cover}")
    head = f"🎬 Reels на сьогодні · {title}\nОбкладинка — у файлі (повна якість), сценарій і підпис — наступним повідомленням."
    if a.dry:
        print(head, "\n---\n", body, f"\n---\n{len(body)} симв.", cover, a.extra); return
    api("sendDocument", {"chat_id": CHAT, "caption": head}, {"document": cover})
    for e in a.extra:
        ep = ROOT / e if not Path(e).is_absolute() else Path(e)
        api("sendDocument", {"chat_id": CHAT, "caption": "Кадр для Reels"}, {"document": ep})
    m = api("sendMessage", {"chat_id": CHAT, "text": body})
    print("OK, message_id", m["message_id"])

if __name__ == "__main__":
    main()

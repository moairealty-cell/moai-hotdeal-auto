import json
import os
import random
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
QUEUE_PATH = os.path.join(os.path.dirname(__file__), "deals_queue.json")
STATE_PATH = os.path.join(os.path.dirname(__file__), "posted_state.json")


def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def post_telegram(method: str, payload_dict: dict) -> tuple[bool, str]:
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    payload = json.dumps(payload_dict).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            res = json.loads(r.read().decode("utf-8"))
            return bool(res.get("ok")), str(res)
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return False, f"HTTP {e.code}: {err_body}"


def send_telegram_deal(photo_url: str, caption: str) -> tuple[bool, str]:
    if photo_url:
        ok, msg = post_telegram("sendPhoto", {
            "chat_id": CHAT_ID,
            "photo": photo_url,
            "caption": caption,
        })
        if ok:
            return True, msg
        print("sendPhoto failed, falling back to sendMessage:", msg)

    return post_telegram("sendMessage", {
        "chat_id": CHAT_ID,
        "text": caption,
    })


def main():
    if not BOT_TOKEN or not CHAT_ID:
        raise RuntimeError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID secrets are required.")

    queue = load_json(QUEUE_PATH, [])
    state = load_json(STATE_PATH, {"posted_links": [], "last_run": ""})
    posted = set(state.get("posted_links", []))

    next_item = next((x for x in queue if x.get("link") not in posted), None)
    if not next_item:
        posted.clear()
        next_item = queue[0] if queue else None

    if not next_item:
        print("Queue is empty.")
        return

    story = (next_item.get("story") or "").strip()
    if story:
        caption = (
            f"{story}\n\n"
            f"📌 {next_item['title']}\n"
            f"지금 {next_item['price']} ({next_item.get('discount', '특가')}) · 로켓배송\n"
            f"{next_item['link']}\n\n"
            f"※ 이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
        )
    else:
        caption = (
            f"{next_item['title']}\n"
            f"지금 {next_item['price']} ({next_item.get('discount', '특가')}) · 로켓배송\n\n"
            f"{next_item['link']}\n\n"
            f"※ 이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
        )
    ok, msg = send_telegram_deal(next_item.get("photo", ""), caption)
    print("Telegram post:", ok, msg)
    if not ok:
        raise RuntimeError(f"Telegram API error: {msg}")

    posted.add(next_item["link"])
    state["posted_links"] = list(posted)
    state["last_run"] = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    save_json(STATE_PATH, state)


if __name__ == "__main__":
    main()

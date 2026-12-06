import json
import os
import random
import urllib.request
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
REPORT_CHAT_ID = os.environ.get("TELEGRAM_REPORT_CHAT_ID", "").strip()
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


def send_telegram_photo(photo_url: str, caption: str) -> tuple[bool, str]:
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
    payload = json.dumps({
        "chat_id": CHAT_ID,
        "photo": photo_url,
        "caption": caption,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        res = json.loads(r.read().decode("utf-8"))
        return bool(res.get("ok")), str(res)


def build_shorts_story_draft(item: dict) -> str:
    title = item["title"]
    price = item["price"]
    discount = item.get("discount", "")
    hook_options = [
        f"자취·살림하면서 진짜 잘 산 개꿀템 하나만 꼽자면 {title}이에요.\n원래 가격대 좀 있어서 고민했는데, 마침 오늘 {price}({discount}) 특가 떠서 바로 쟁여뒀습니다. 필요한 분들은 답글 참고하세요 👇",
        f"마트 갈 때마다 가격 보고 내려놓던 {title}, 써본 사람들은 결국 이것만 쓰더라고요.\n오늘 {price}({discount})까지 내려왔길래 두 개 쟁였습니다 👇",
        f"집안일 스트레스 확 줄여주는 찐템 {title}.\n정가 주고 사기엔 아까웠는데 마침 {price}({discount}) 핫딜 떴네요. 링크는 답글에 남겨뒀어요 👇",
    ]
    main_post = random.choice(hook_options)
    reply_post = (
        f"{title} ({price} · {discount})\n"
        f"👉 {item['link']}\n\n"
        f"생필품 핫딜 뜰 때마다 모아두는 방: https://t.me/moai_hotdeal_kr\n"
        f"※ 이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
    )
    return f"[스레드 본문]\n{main_post}\n\n[첫 답글]\n{reply_post}"


def main():
    if not BOT_TOKEN or not CHAT_ID:
        raise RuntimeError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID secrets are required.")

    queue = load_json(QUEUE_PATH, [])
    state = load_json(STATE_PATH, {"posted_links": [], "last_run": ""})
    posted = set(state.get("posted_links", []))

    next_item = next((x for x in queue if x.get("link") not in posted), None)
    if not next_item:
        # Cycle from the beginning if all queued items have been posted once
        posted.clear()
        next_item = queue[0] if queue else None

    if not next_item:
        print("Queue is empty.")
        return

    caption = (
        f"🔥 [오늘의 핫딜] {next_item['title']}\n\n"
        f"💰 특가: {next_item['price']} ({next_item.get('discount', '특가')})\n"
        f"🚚 로켓배송 무료배송\n\n"
        f"👉 바로 구매하기:\n{next_item['link']}\n\n"
        f"※ 이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
    )
    ok, msg = send_telegram_photo(next_item["photo"], caption)
    print("Telegram post:", ok, msg)
    if ok:
        posted.add(next_item["link"])
        state["posted_links"] = list(posted)
        state["last_run"] = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
        save_json(STATE_PATH, state)


if __name__ == "__main__":
    main()

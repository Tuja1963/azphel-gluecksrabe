
import json
import os
import re
import html
import urllib.request
from html.parser import HTMLParser

APP_ID = "3393110"
API_URL = (
    "https://api.steampowered.com/"
    "ISteamNews/GetNewsForApp/v2/"
    f"?appid={APP_ID}&count=100&maxlength=0"
)
STATE_FILE = "sent_codes.json"


class TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def fetch_news():
    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "AzphelGluecksrabe/1.0"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))

    items = data.get("appnews", {}).get("newsitems", [])

    print("Steam-Nachrichten geladen:", len(items))
    print("Neueste Titel:")
    for item in items[:10]:
        print("-", item.get("title", ""))

    coupon_posts = [
        item for item in items
        if "coupon" in item.get("title", "").lower()
    ]

    print("Coupon-Beiträge gefunden:", len(coupon_posts))

    for item in coupon_posts:
        print("Coupon-Titel:", item.get("title", ""))
        print("Coupon-Inhalt:")
        print(item.get("contents", "")[:3000])

    if not items:
        raise RuntimeError(
            "Steam hat keine AION2-Nachrichten geliefert."
        )

    return items


def extract_code(content):
    parser = TextParser()
    parser.feed(content or "")
    text = html.unescape(" ".join(parser.parts))
    text = re.sub(r"\s+", " ", text)

    match = re.search(
        r"Coupon\s*Code\s*[:：|｜]?\s*([A-Z0-9]{6,32})",
        text,
        re.IGNORECASE
    )

    return match.group(1).upper() if match else None


def read_state():
    if not os.path.exists(STATE_FILE):
        return None

    with open(STATE_FILE, "r", encoding="utf-8") as file:
        return set(json.load(file))


def save_state(codes):
    with open(STATE_FILE, "w", encoding="utf-8") as file:
        json.dump(sorted(codes), file, indent=2)


def send_discord(code, url):
    webhook = os.environ.get("DISCORD_WEBHOOK")

    if not webhook:
        raise RuntimeError("Das Discord-Geheimnis fehlt.")

    message = (
        "🐦‍⬛ **Azphel-Glücksrabe – neuer AION2-Geschenkcode!**\n"
        f"🎁 Code: `{code}`\n"
        f"Quelle: {url}"
    )

    payload = json.dumps(
        {"content": message}
    ).encode("utf-8")

    request = urllib.request.Request(
        webhook,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status not in (200, 204):
            raise RuntimeError(
                "Discord hat die Nachricht nicht bestätigt."
            )


def main():
    items = fetch_news()
    known = read_state()

    found = []

    for item in items:
        code = extract_code(item.get("contents", ""))

        if code:
            url = (
                "https://store.steampowered.com/news/app/"
                f"{APP_ID}/view/{item.get('gid', '')}"
            )
            found.append((code, url))
            print("Erkannten Geschenkcode:", code)

    print("Insgesamt erkannte Codes:", len(found))

    if known is None:
        known = {code for code, url in found}
        save_state(known)
        print("Erster Lauf: vorhandene Codes gespeichert.")
        print("Es wurden keine alten Codes verschickt.")
        return

    for code, url in reversed(found):
        if code in known:
            print("Bereits bekannt:", code)
            continue

        send_discord(code, url)
        known.add(code)
        save_state(known)
        print("Neuer Geschenkcode veröffentlicht:", code)

    print("Steam-Prüfung abgeschlossen.")


if __name__ == "__main__":
    main()

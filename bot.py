
import json
import os
import re
import urllib.request
from html.parser import HTMLParser

BASE = "https://lounge.plaync.com/"
WEBHOOK = os.environ["DISCORD_WEBHOOK"]
STATE_FILE = "sent_codes.json"


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href", "")
            if href:
                self.links.append(href)

    def handle_data(self, data):
        self.text.append(data)


def fetch(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 AzphelGluecksrabe/1.0"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="replace")


def read_state():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as file:
            return set(json.load(file))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def save_state(codes):
    with open(STATE_FILE, "w", encoding="utf-8") as file:
        json.dump(sorted(codes), file, indent=2)


def send_discord(code, url):
    message = (
        "🐦‍⬛ **Azphel-Glücksrabe – neuer AION2-Geschenkcode!**\n"
        f"🎁 Code: `{code}`\n"
        f"Quelle: {url}"
    )
    payload = json.dumps({"content": message}).encode("utf-8")
    request = urllib.request.Request(
        WEBHOOK,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status not in (200, 204):
            raise RuntimeError("Discord hat die Nachricht nicht bestätigt.")


def main():
    html = fetch(BASE)
    home = PageParser()
    home.feed(html)

    links = set()
    for link in home.links:
        match = re.search(r"/feed/\d+", link)
        if match:
            links.add("https://lounge.plaync.com" + match.group(0))

    if not links:
        raise RuntimeError("Keine PURPLE-Beiträge gefunden. Abruf prüfen.")

    sent = read_state()

    for url in sorted(links):
        page_html = fetch(url)
        page = PageParser()
        page.feed(page_html)
        text = " ".join(page.text)
        text = re.sub(r"\s+", " ", text)

        if "AION2" not in text.upper():
            continue

        if not any(author in text for author in
                   ("AION2 Official", "Trends Bot")):
            continue

        match = re.search(
            r"Coupon\s*Code\s*[:：]?\s*([A-Z0-9]{6,32})",
            text,
            re.IGNORECASE
        )

        if not match:
            continue

        code = match.group(1).upper()

        if code in sent:
            continue

        send_discord(code, url)
        sent.add(code)
        save_state(sent)
        print("Neuer Code veröffentlicht:", code)


if __name__ == "__main__":
    main()

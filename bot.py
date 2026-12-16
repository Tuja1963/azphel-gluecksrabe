
import json
import os
import re
import html
import urllib.request
import urllib.error

APP_ID = "3393110"

API_URL = (
    "https://api.steampowered.com/"
    "ISteamNews/GetNewsForApp/v2/"
    f"?appid={APP_ID}&count=100&maxlength=0"
)

STATE_FILE = "sent_codes.json"


def fetch_news():
    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "AzphelGluecksrabe/1.0"}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))

    items = data.get("appnews", {}).get("newsitems", [])

    print("Steam-Nachrichten geladen:", len(items))

    if not items:
        raise RuntimeError("Steam hat keine AION2-Nachrichten geliefert.")

    print("Neueste Titel:")
    for item in items[:10]:
        print("-", item.get("title", ""))

    return items


def clean_content(content):
    text = html.unescape(content or "")
    text = re.sub(r"<[^>]*>", " ", text)
    text = re.sub(r"\[[^\]]*\]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text


def extract_code(content):
    text = clean_content(content)

    match = re.search(
        r"Coupon\s*Code\s*[:：|｜]?\s*([A-Z0-9]{6,32})",
        text,
        re.IGNORECASE
    )

    if match:
        return match.group(1).upper()

    return None


def read_state():
    if not os.path.exists(STATE_FILE):
        return None

    with open(STATE_FILE, "r", encoding="utf-8") as file:
        return set(json.load(file))


def save_state(codes):
    with open(STATE_FILE, "w", encoding="utf-8") as file:
        json.dump(sorted(codes), file, indent=2)


def send_discord(code, url):
    token = os.environ.get("DISCORD_BOT_TOKEN")
    channel_id = os.environ.get("DISCORD_CHANNEL_ID")

    if not token:
        raise RuntimeError("DISCORD_BOT_TOKEN fehlt.")

    if not channel_id:
        raise RuntimeError("DISCORD_CHANNEL_ID fehlt.")

    message = (
        "🐦‍⬛ **Azphel-Glücksrabe – neuer AION2-Geschenkcode!**\n"
        f"🎁 Code: `{code}`\n"
        f"Quelle: {url}"
    )

    payload = json.dumps(
        {"content": message}
    ).encode("utf-8")

    request = urllib.request.Request(
        f"https://discord.com/api/v10/channels/{channel_id}/messages",
        data=payload,
        headers={
            "Authorization": f"Bot {token}",
            "Content-Type": "application/json",
            "User-Agent": "AzphelGluecksrabe/1.0"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            print("Discord-Antwort:", response.status)

            if response.status not in (200, 201):
                raise RuntimeError(
                    "Discord hat die Nachricht nicht bestätigt."
                )

    except urllib.error.HTTPError as error:
        print("DISCORD-FEHLER")
        print("HTTP-Status:", error.code)

        try:
            details = error.read().decode("utf-8", errors="replace")
            print("Antwort von Discord:", details)
        except Exception:
            print("Discord-Fehlerantwort konnte nicht gelesen werden.")

        raise RuntimeError(
            "Discord hat den Versand abgelehnt."
        ) from None

    except urllib.error.URLError as error:
        print("Verbindungsfehler zu Discord:", error.reason)

        raise RuntimeError(
            "Discord konnte nicht erreicht werden."
        ) from None


def main():
    items = fetch_news()
    known = read_state()

    found = []

    for item in items:
        code = extract_code(item.get("contents", ""))

        if code:
            article_url = (
                "https://store.steampowered.com/news/app/"
                f"{APP_ID}/view/{item.get('gid', '')}"
            )

            found.append((code, article_url))
            print("Erkannten Geschenkcode:", code)

    print("Insgesamt erkannte Codes:", len(found))

    if known is None:
        known = {code for code, url in found}
        save_state(known)

        print("Erster Lauf: vorhandene Codes gespeichert.")
        print("Es wurden keine alten Codes verschickt.")
        return

    for code, article_url in reversed(found):
        if code in known:
            print("Bereits bekannt:", code)
            continue

        print("Sende Code an Discord:", code)

        send_discord(code, article_url)

        known.add(code)
        save_state(known)

        print("Erfolgreich an Discord gesendet:", code)

    print("Steam-Prüfung abgeschlossen.")


if __name__ == "__main__":
    main()

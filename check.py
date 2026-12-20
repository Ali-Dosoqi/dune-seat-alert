"""Alert once when Dune: Part Three opens in IMAX after 6pm at VOX Almaza."""
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

SHOW_DATE = "20261227"
FILM = "dune-part-three"
CINEMA = "City Centre Almaza"
URL = "https://egy.voxcinemas.com/showtimes?c=city-centre-almaza&d="
CAIRO = timezone(timedelta(hours=2))  # Egypt is UTC+2 in winter


def wanted(text):
    """After 6:00pm, including late shows after midnight."""
    t = datetime.strptime(text.replace(" ", "").upper(), "%I:%M%p")
    minutes = t.hour * 60 + t.minute
    return minutes > 18 * 60 or minutes < 5 * 60


def find_times(html, date):
    """Return matching IMAX times, or [] when the date is not open."""
    if "voxcinemas" not in html or "/showtimes" not in html:
        raise RuntimeError("This is not the VOX showtimes page (blocked or changed?)")
    day = datetime.strptime(date, "%Y%m%d")
    if not re.search(rf"{day:%a}\w*\s+{day.day}\s+{day:%b}", html):
        return []
    for article in re.findall(r"<article.*?</article>", html, re.S):
        if f'data-slug="{FILM}"' not in article:
            continue
        for block in re.split(r"<h3[^>]*>", article)[1:]:
            if not block.strip().startswith(CINEMA):
                continue
            times = []
            for part in re.split(r"<strong>", block)[1:]:
                if part.split("</strong>")[0].strip().upper() == "IMAX":
                    times += re.findall(r">\s*(\d{1,2}:\d{2}\s*[ap]m)\s*<", part, re.I)
            return [t for t in times if wanted(t)]
    return []


def fetch(url):
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "seat-alert/1.0"})
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8", "replace")
        except Exception:
            if attempt == 2:
                raise
            time.sleep(10)


def notify(title, message, priority):
    body = {"topic": os.environ["NTFY_TOPIC"], "title": title, "message": message,
            "priority": priority, "click": URL + SHOW_DATE}
    request = urllib.request.Request(
        "https://ntfy.sh/", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        response.read()


def finish():
    """Tell the workflow to switch itself off."""
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write("done=true\n")


def main():
    if datetime.now(CAIRO).strftime("%Y%m%d") > SHOW_DATE:
        print("The date has passed.")
        return finish()
    times = find_times(fetch(URL + SHOW_DATE), SHOW_DATE)
    if times:
        notify("Dune 3 IMAX is OPEN", f"VOX Almaza, Sunday 27 Dec: {', '.join(times)}. Tap to book.", 5)
        print("Open:", times)
        return finish()
    print("Not open yet.")
    if "--test" in sys.argv:
        notify("Dune 3 is not ready yet",
               "Test alert: IMAX after 6pm at VOX Almaza on Sunday 27 Dec is not open yet.", 5)
        print("Test alert sent.")


if __name__ == "__main__":
    main()

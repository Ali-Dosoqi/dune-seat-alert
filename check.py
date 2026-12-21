"""Alert once when Dune: Part Three opens in IMAX after 6pm at VOX Almaza."""
import json
import os
import re
import subprocess
import sys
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
    nav = re.search(r'<nav[^>]*class="date-filter.*?</nav>', html, re.S)
    if not nav:
        raise RuntimeError("The date tabs are missing (page changed?)")
    # An open date is the highlighted tab (a span, not a link). Its label is
    # "Today", "Tomorrow" or like "Sun 27 Dec". A closed date has no such tab.
    tab = re.search(r"<span>\s*(.*?)\s*</span>", nav.group(), re.S)
    if not tab or not re.search(rf'name="d"\s+value="{date}"', html):
        return []
    day = datetime.strptime(date, "%Y%m%d")
    if tab.group(1) not in ("Today", "Tomorrow", f"{day:%a} {day.day} {day:%b}"):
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
    result = subprocess.run(
        ["curl", "-sS", "-L", "--fail", "--max-time", "15", "--retry", "1", url],
        capture_output=True)
    if result.returncode:
        raise RuntimeError("Could not read VOX: " + result.stderr.decode("utf-8", "replace").strip())
    return result.stdout.decode("utf-8", "replace")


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

"""Builds cards.json for couch-tv's custom cards: new and upcoming episodes of the shows in shows.json.

Data from TVmaze (https://www.tvmaze.com/api, free, no key). Python standard library only.
Run: python make_cards.py   (reads shows.json, writes cards.json next to this file)
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
TZ = ZoneInfo("Europe/Amsterdam")
NEW_DAYS = 7        # an episode that came out this many days ago or less counts as "New"
AHEAD_DAYS = 45     # look this far ahead for the next episode
MAX_CARDS = 8       # couch-tv shows at most 8

# Where a show streams (TVmaze's network or web channel name) -> the app OK opens on the TV.
APPS = {
    "netflix": "com.netflix.ninja",
    "prime video": "com.amazon.amazonvideo.livingroom",
    "amazon prime video": "com.amazon.amazonvideo.livingroom",
    "disney+": "com.disney.disneyplus",
    "apple tv": "com.apple.atve.androidtv.appletv",
    "apple tv+": "com.apple.atve.androidtv.appletv",
    "youtube": "com.google.android.youtube.tv",
    "skyshowtime": "skysh0WTIM.SkyShowtime",
    "hbo max": "com.wbd.stream",
    "max": "com.wbd.stream",
}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "couch-tv-show-cards"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code == 429:           # TVmaze rate limit: wait and try again
                time.sleep(3 + attempt * 3)
                continue
            raise
    return None


def find_show(entry):
    q = "embed[]=nextepisode&embed[]=previousepisode"
    if entry.get("tvmaze_id"):
        return get(f"https://api.tvmaze.com/shows/{int(entry['tvmaze_id'])}?{q}")
    name = urllib.parse.quote(entry["name"])
    return get(f"https://api.tvmaze.com/singlesearch/shows?q={name}&{q}")


def when(ep):
    stamp = ep.get("airstamp")
    if stamp:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(TZ)
    if ep.get("airdate"):
        return datetime.fromisoformat(ep["airdate"]).replace(tzinfo=TZ)
    return None


def day_word(d, today):
    diff = (d.date() - today).days
    if diff == 0:
        return "Today"
    if diff == 1:
        return "Tomorrow"
    if 1 < diff < 7:
        return d.strftime("%A")
    return d.strftime("%a %d %b").replace(" 0", " ")


def clip(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def card_for(entry, show, now):
    emb = show.get("_embedded") or {}
    where = (show.get("webChannel") or {}).get("name") or (show.get("network") or {}).get("name") or ""
    app = entry.get("app") or APPS.get(where.lower())
    image = ((show.get("image") or {}).get("medium") or "").replace("http://", "https://")
    title = entry.get("title") or show["name"]
    today = now.date()

    prev, nxt = emb.get("previousepisode"), emb.get("nextepisode")
    pick = None
    if prev and when(prev) and now - when(prev) <= timedelta(days=NEW_DAYS):
        ep, d = prev, when(prev)
        ago = (today - d.date()).days
        pick = (0, d, "New today" if ago <= 0 else "New yesterday" if ago == 1 else "New " + d.strftime("%A"))
    if pick is None and nxt and when(nxt) and when(nxt) - now <= timedelta(days=AHEAD_DAYS):
        ep, d = nxt, when(nxt)
        pick = (1, d, day_word(d, today))
    if pick is None:
        return None

    rank, d, value = pick
    code = f"S{ep.get('season')}E{ep.get('number')}" if ep.get("number") else "Special"
    sub = " · ".join(x for x in [code, ep.get("name") or "", where] if x)
    card = {"title": clip(title, 40), "value": clip(value, 24), "subtitle": clip(sub, 60)}
    if image.startswith("https://"):
        card["image"] = image
    if app:
        card["app"] = app
    return rank, d, card


def main():
    with open(os.path.join(HERE, "shows.json"), encoding="utf-8") as f:
        shows = json.load(f)
    now = datetime.now(timezone.utc).astimezone(TZ)
    found = []
    for entry in shows:
        if isinstance(entry, str):
            entry = {"name": entry}
        show = find_show(entry)
        if not show:
            print(f"not found on TVmaze: {entry.get('name')}", file=sys.stderr)
            continue
        c = card_for(entry, show, now)
        print(f"{show['name']}: {c[2]['value'] + ' - ' + c[2]['subtitle'] if c else 'nothing new or soon'}")
        if c:
            found.append(c)
        time.sleep(0.6)   # stay well under TVmaze's rate limit
    # New episodes first (newest first), then the soonest upcoming ones
    found.sort(key=lambda c: (c[0], -c[1].timestamp() if c[0] == 0 else c[1].timestamp()))
    cards = [c[2] for c in found[:MAX_CARDS]]
    out = {"cards": cards, "updated": now.strftime("%Y-%m-%d %H:%M")}
    with open(os.path.join(HERE, "cards.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"wrote {len(cards)} cards")


if __name__ == "__main__":
    main()

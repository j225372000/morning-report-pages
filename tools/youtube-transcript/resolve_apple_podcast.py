"""Resolve a public Apple Podcasts episode URL to one verified RSS enclosure.

No credentials, audio, or transcript content are written to the repository.
This experimental resolver intentionally fails closed on absent/ambiguous matches.
"""
import argparse
import datetime as dt
import email.utils
import json
import re
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"

def fetch(url, max_bytes=32_000_000):
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" or not u.hostname or u.username or u.password:
        raise ValueError("Expected a public HTTPS URL")
    request = urllib.request.Request(url, headers={"User-Agent": "KnowledgeNotesPodcastResolver/0.1", "Accept": "*/*"})
    with urllib.request.urlopen(request, timeout=45) as response:
        data = response.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise ValueError("Response too large")
        return data

def lookup(show_id, country, entity):
    url = "https://itunes.apple.com/lookup?" + urllib.parse.urlencode({
        "id": show_id, "country": country, "entity": entity, "limit": 200
    })
    return json.loads(fetch(url))["results"]

def parse_url(url):
    p = urllib.parse.urlparse(url)
    if p.scheme != "https" or p.hostname != "podcasts.apple.com":
        raise ValueError("Expected Apple Podcasts HTTPS share link")
    show = re.search(r"/id(\d+)(?:/|$)", p.path)
    country = re.match(r"/([a-z]{2})/podcast/", p.path)
    episode = urllib.parse.parse_qs(p.query).get("i", [])
    if not show or not country or len(episode) != 1 or not episode[0].isdigit():
        raise ValueError("Share link must identify both show and episode")
    return show.group(1), episode[0], country.group(1)

def normalize(title):
    return "".join(c for c in unicodedata.normalize("NFKC", title).casefold() if c.isalnum())

def rss_duration(value):
    if not value:
        return None
    parts = value.strip().split(":")
    try:
        return sum(float(p) * 60 ** i for i, p in enumerate(reversed(parts)))
    except ValueError:
        return None

def dates_match(a, b):
    try:
        apple = dt.datetime.fromisoformat(a.replace("Z", "+00:00"))
        rss = email.utils.parsedate_to_datetime(b)
        return abs((apple - rss).total_seconds()) <= 48 * 3600
    except (ValueError, TypeError, AttributeError):
        return False

def choose_episode(items, apple):
    guid = apple.get("episodeGuid")
    title = normalize(apple.get("trackName", ""))
    expected_seconds = (apple.get("trackTimeMillis") or 0) / 1000
    matches = []
    for item in items:
        enc = item.find("enclosure")
        if enc is None or not enc.get("url"):
            continue
        if not enc.get("type", "").startswith("audio/"):
            continue
        if urllib.parse.urlparse(enc.get("url")).scheme != "https":
            continue
        same_guid = bool(guid and item.findtext("guid") == guid)
        same_title = bool(title and normalize(item.findtext("title", "")) == title)
        same_date = dates_match(apple.get("releaseDate", ""), item.findtext("pubDate", ""))
        duration = rss_duration(item.findtext(ITUNES + "duration"))
        same_duration = bool(expected_seconds and duration and abs(expected_seconds - duration) <= max(90, expected_seconds * 0.05))
        if same_guid and same_title and same_date:
            matches.append((item, enc, duration, "guid_title_date"))
        elif same_title and same_date and same_duration:
            matches.append((item, enc, duration, "title_date_duration"))
    guid_matches = [m for m in matches if m[3] == "guid_title_date"]
    selection = guid_matches or matches
    if len(selection) != 1:
        raise ValueError(f"Need one verified RSS enclosure, got {len(selection)}")
    return selection[0]

def resolve(url):
    show_id, episode_id, country = parse_url(url)
    results = lookup(show_id, country, "podcastEpisode")
    shows = [r for r in results if r.get("kind") == "podcast" and str(r.get("collectionId")) == show_id and r.get("feedUrl")]
    if len(shows) != 1:
        shows = [r for r in lookup(show_id, country, "podcast") if r.get("kind") == "podcast" and str(r.get("collectionId")) == show_id and r.get("feedUrl")]
    if len(shows) != 1:
        raise ValueError("Apple show and RSS could not be verified")
    episodes = [r for r in results if str(r.get("trackId")) == episode_id and str(r.get("collectionId")) == show_id and r.get("kind") == "podcast-episode"]
    if len(episodes) != 1:
        # Some storefronts expose episode IDs independently of the recent list.
        episodes = [r for r in lookup(episode_id, country, "podcastEpisode") if str(r.get("trackId")) == episode_id and str(r.get("collectionId")) == show_id and r.get("kind") == "podcast-episode"]
    if len(episodes) != 1:
        raise ValueError("Requested Apple episode ID not uniquely found")
    apple = episodes[0]
    show = shows[0]
    feed_url = show["feedUrl"]
    root = ET.fromstring(fetch(feed_url))
    item, enc, duration, method = choose_episode(root.findall("./channel/item"), apple)
    return {"source_url":url, "show_id":show_id, "episode_id":episode_id,
            "show_title":show.get("collectionName"), "title":item.findtext("title"),
            "published":item.findtext("pubDate"), "duration_seconds":duration or apple["trackTimeMillis"]/1000,
            "feed_url":feed_url, "audio_url":enc.get("url"), "match_method":method,
            "guid":item.findtext("guid")}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("url")
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    report = resolve(args.url)
    args.output.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k:report[k] for k in ("show_id","episode_id","show_title","title","published","duration_seconds","match_method")}, ensure_ascii=False))

if __name__ == "__main__":
    main()

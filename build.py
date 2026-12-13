"""Fetch golf headlines and write _site/index.html. Uses only the standard library."""
import html, json, re, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

def google(query):
    q = urllib.parse.quote_plus(query + " when:7d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-GB&gl=GB&ceid=GB:en"

# (filter name, source name, feed address). "Top" feeds come with a short extract.
FEEDS = [
    ("Top", "BBC", "https://feeds.bbci.co.uk/sport/golf/rss.xml"),
    ("Top", "The Guardian", "https://www.theguardian.com/sport/golf/rss"),
    ("Top", "Sky Sports", "https://www.skysports.com/rss/12176"),
    ("Top", "Golf Monthly", "https://www.golfmonthly.com/feeds.xml"),
    ("Top", "Golf Today", "https://golftoday.co.uk/feed/"),
    ("Amateur", None, google('"amateur golf" OR "amateur championship golf" OR "Walker Cup" OR "Curtis Cup"')),
    ("USA", None, google('golf "PGA Tour" OR "LPGA"')),
    ("UK & Ireland", None, google("golf England OR Scotland OR Wales OR Ireland")),
    ("Europe", None, google('golf "DP World Tour" OR "Ladies European Tour"')),
    ("Asia", None, google('golf Japan OR Korea OR India OR Thailand OR "Asian Tour"')),
    ("Australasia", None, google('golf Australia OR "New Zealand"')),
    ("Africa", None, google('golf "South Africa" OR "Sunshine Tour" OR Kenya')),
]
PER_FEED = 12

def clean(text):
    text = re.sub(r"<[^>]*>", " ", html.unescape(text or ""))
    return " ".join(html.unescape(text).split())

def picture(item):
    """The widest picture the feed supplies for a story, or an empty string."""
    found = []
    for node in item:
        name = node.tag.rsplit("}", 1)[-1]
        url = node.get("url", "")
        is_video = "youtube.com" in url or node.get("type", "").startswith("video")
        if name in ("thumbnail", "content", "enclosure") and url.startswith("https://") and not is_video:
            width = node.get("width", "")
            found.append((int(width) if width.isdigit() else 0, url))
    if found:
        return max(found, key=lambda f: f[0])[1]
    body = "".join(node.text or "" for node in item if node.tag.rsplit("}", 1)[-1] in ("description", "encoded"))
    match = re.search(r'<img[^>]+?\ssrc="(https://[^"]+)"', body)
    return html.unescape(match.group(1)) if match else ""

def parse(xml, region, source):
    items = []
    for item in ET.fromstring(xml).iter("item"):
        title = clean(item.findtext("title"))
        link = (item.findtext("link") or "").strip()
        outlet = source or clean(item.findtext("source"))
        if source is None and outlet:
            title = title.removesuffix(" - " + outlet)
        try:
            when = parsedate_to_datetime(item.findtext("pubDate"))
            when = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            continue
        summary = clean(item.findtext("description")) if source else ""
        if len(summary) > 180:
            summary = summary[:180].rsplit(" ", 1)[0] + "…"
        if title and link.startswith("https://"):
            items.append(dict(r=region, h=title, s=summary, o=outlet or "Source", u=link, t=when.timestamp(),
                              i=picture(item) if source else ""))
    cutoff = (datetime.now(timezone.utc) - timedelta(days=8)).timestamp()
    items = [i for i in items if i["t"] >= cutoff]
    return sorted(items, key=lambda i: i["t"], reverse=True)[:PER_FEED]

def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "golf-briefing/1.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()

def collect(get=fetch):
    stories = []
    for region, source, url in FEEDS:
        try:
            found = parse(get(url), region, source)
            print(f"{region} / {source or 'Google News'}: {len(found)}")
            stories += found
        except Exception as error:  # one broken feed must not stop the others
            print(f"FAILED {region} / {source or 'Google News'}: {error}")
    return stories

def render(stories):
    data = json.dumps(stories, ensure_ascii=False).replace("<", "\\u003c")
    template = Path(__file__).with_name("template.html").read_text(encoding="utf-8")
    stamp = str(int(datetime.now(timezone.utc).timestamp()))
    return template.replace("__UPDATED__", stamp).replace("__DATA__", data)

if __name__ == "__main__":
    stories = collect()
    if not stories:
        raise SystemExit("No stories fetched, so the current site is left as it is.")
    out = Path("_site")
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(render(stories), encoding="utf-8")

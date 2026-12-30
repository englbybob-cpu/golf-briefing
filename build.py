"""Fetch golf headlines and write _site/index.html. Uses only the standard library."""
import html, json, re, shutil, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

def google(query):
    q = urllib.parse.quote_plus(query + " when:7d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-GB&gl=GB&ceid=GB:en"

# (filter name, source name, feed address).
# Rule: each story is headline, source and link only. No extracts, pictures or rewrites (copyright).
FEEDS = [
    ("Top", "BBC", "https://feeds.bbci.co.uk/sport/golf/rss.xml"),
    ("Top", "The Guardian", "https://www.theguardian.com/sport/golf/rss"),
    ("Top", "Sky Sports", "https://www.skysports.com/rss/12176"),
    ("Top", "Golf Monthly", "https://www.golfmonthly.com/feeds.xml"),
    ("Top", "Golf Today", "https://golftoday.co.uk/feed/"),
    ("Equipment", None, google('"golf equipment" OR "golf driver" OR "golf irons" OR "golf putter" OR "golf wedges" OR "golf balls" OR TaylorMade OR Titleist OR "Callaway Golf"')),
    ("Amateur", None, google('"amateur golf" OR "amateur championship golf" OR "Walker Cup" OR "Curtis Cup"')),
    ("Senior", None, google('"PGA Tour Champions" OR "Legends Tour golf" OR "Senior Open golf" OR "senior golf championship" OR "Thai senior golf" OR "Japan senior golf"')),
    ("USA", None, google('golf "PGA Tour" OR "LPGA"')),
    ("UK & Ireland", None, google("golf England OR Scotland OR Wales OR Ireland")),
    ("Europe", None, google('golf "DP World Tour" OR "Ladies European Tour"')),
    ("Asia", None, google('golf Japan OR Korea OR India OR Thailand OR "Asian Tour"')),
    ("Thailand", None, google('golf Thailand OR Thai')),
    ("Australasia", None, google('golf Australia OR "New Zealand"')),
    ("Africa", None, google('golf "South Africa" OR "Sunshine Tour" OR Kenya')),
]
PER_FEED = 12

# Address of the Cloudflare Worker that handles alerts. While empty, the alerts menu stays hidden.
PUSH_URL = ""

# Rule: free articles only. Stories from these subscription or sign-up outlets are left out.
PAYWALLED = {name.casefold() for name in (
    "The Times", "thetimes.com", "thetimes.co.uk", "The Sunday Times", "The Telegraph", "Telegraph",
    "telegraph.co.uk", "Financial Times", "The Athletic", "The Athletic - The New York Times",
    "The New York Times", "The Wall Street Journal", "WSJ", "Bloomberg", "Bloomberg.com",
    "The Washington Post", "Los Angeles Times", "The Boston Globe", "Sports Business Journal",
    "The Irish Times", "Irish Independent", "Business Post", "The Scotsman", "The Herald",
    "The Australian", "Herald Sun", "The Courier Mail", "The Daily Telegraph", "The Advertiser",
    "Australian Financial Review", "NZ Herald", "South China Morning Post", "Nikkei Asia",
)}

# A region tab shows only headlines that name a place or tour from that region (case matters).
PLACES = {
    "USA": r"USA?\b|U\.S\.|United States|America[ns]?\b|USGA|LPGA(?! of)|PGA Tour(?! Champions| of| Americas)|Florida|California|Texas|Arizona|Georgia|Carolina|Hawaii|New York|Augusta|Pebble Beach|Sawgrass",
    "UK & Ireland": r"UK\b|Britain|British|England|English|Scotland|Scot(s|tish)?\b|Wales|Welsh|Ireland|Irish|Ulster|St Andrews|Wentworth|Belfry|Royal Portrush",
    "Europe": r"Europe(an)?\b|DP World Tour|France|French|Spain|Spanish|Italy|Italian|German|Sweden|Swed(e|ish)\b|Denmark|Dan(e|ish)\b|Norw(ay|egian)|Netherlands|Dutch|Belgi(um|an)|Austria|Swiss|Switzerland|Portug(al|uese)|Czech|Poland|Polish|Finland|Finnish",
    "Asia": r"Asian?\b|Japan(ese)?\b|Korean?\b|India[n]?\b|Thai(land)?\b|Chin(a|ese)\b|Hong Kong|Macau|Singapore|Malaysia|Indonesia|Philippines?|Filipino|Vietnam|Taiwan",
    "Thailand": r"Thai(land)?\b|Bangkok|Hua Hin|Pattaya|Phuket|Chiang Mai|Khon Kaen",
    "Australasia": r"Australia|Aussie|New Zealand|Kiwi|Queensland|Victorian?\b|New South Wales|NSW\b|Tasmania|Sydney|Melbourne|Brisbane|Perth\b|Adelaide|Auckland",
    "Africa": r"Africa|Sunshine (Ladies )?Tour|Kenya|Nigeria|Ghana|Uganda|Zimbabwe|Zambia|Botswana|Namibia|Morocc|Egypt|Mauritius|Johannesburg|Cape Town|Durban|Nedbank|Sun City",
}

def in_region(region, title):
    if region not in PLACES:
        return True
    if region == "UK & Ireland":
        title = title.replace("New South Wales", "")
    return re.search(r"\b(?:" + PLACES[region] + ")", title) is not None

def clean(text):
    text = re.sub(r"<[^>]*>", " ", html.unescape(text or ""))
    return " ".join(html.unescape(text).split())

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
        if title and link.startswith("https://") and outlet.casefold() not in PAYWALLED:
            items.append(dict(r=region, h=title, o=outlet or "Source", u=link, t=when.timestamp()))
    cutoff = (datetime.now(timezone.utc) - timedelta(days=8)).timestamp()
    items = [i for i in items if i["t"] >= cutoff]
    items.sort(key=lambda i: i["t"], reverse=True)
    own = [i for i in items if in_region(region, i["h"])][:PER_FEED]
    # The rest move to whichever region the headline does name, or to Top if it names none.
    moved = [i for i in items if not in_region(region, i["h"])][:PER_FEED]
    return own + [dict(i, r=r) for i in moved for r in [p for p in PLACES if in_region(p, i["h"])] or ["Top"]]

def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "golf-briefing/1.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()

FILLER = set("a an and as at by for from in is of on the to with after his her their".split())

# Headlines that differ in any of these are different stories.
TELLS = set("one two three four five six seven eight nine ten first second third fourth final men women ladies boys girls senior amateur".split())

def words(title):
    return {w for w in re.findall(r"\w+", title.casefold()) if w not in FILLER}

def same_story(a, b):
    x, y = words(a["h"]), words(b["h"])
    shared = len(x & y)
    tells = lambda w: {n for n in w if n.isdigit() or n in TELLS}
    # Deliberately strict: it is better to show a story twice than to hide a different one.
    return (shared >= 4 and shared / len(x | y) >= 0.7 and tells(x) == tells(y)
            and abs(a["t"] - b["t"]) <= 3 * 86400)

def merge_duplicates(stories):
    """Gives repeats the first version's headline and link. Each keeps its region tab."""
    kept, seen, out = [], set(), []
    for story in stories:
        first = next((k for k in kept if same_story(k, story)), None)
        if first is None:
            kept.append(story)
        else:
            story = dict(first, r=story["r"])
        if (story["r"], story["h"]) not in seen:
            seen.add((story["r"], story["h"]))
            out.append(story)
    return out

def collect(get=fetch):
    stories = []
    for region, source, url in FEEDS:
        try:
            found = parse(get(url), region, source)
            print(f"{region} / {source or 'Google News'}: {len(found)}")
            stories += found
        except Exception as error:  # one broken feed must not stop the others
            print(f"FAILED {region} / {source or 'Google News'}: {error}")
    return merge_duplicates(stories)

def write_app_files(out):
    """Files that let people install the page to their home screen."""
    (out / "manifest.webmanifest").write_text(json.dumps({
        "name": "Golf briefing", "short_name": "Golf Briefing", "id": "./", "start_url": "./", "scope": "./",
        "display": "standalone", "background_color": "#0d3b2a", "theme_color": "#0d3b2a",
        "icons": [
            {"src": "icon-192.png?v=7", "sizes": "192x192", "type": "image/png"},
            {"src": "icon-512.png?v=7", "sizes": "512x512", "type": "image/png"},
            {"src": "icon-512.png?v=7", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ]}), encoding="utf-8")
    for name in ("icon.svg", "icon-192.png", "icon-512.png", "apple-touch-icon.png", "privacy.html", "sw.js"):
        shutil.copy(Path(__file__).with_name("assets") / name, out / name)
    shutil.copy(Path(__file__).with_name("store") / "feature-graphic.png", out / "share.png")

SITE = "https://englbybob-cpu.github.io/golf-briefing/"

def write_sitemap(out):
    """Lists the pages for search engines."""
    today = datetime.now(timezone.utc).date().isoformat()
    urls = "".join(f"<url><loc>{SITE}{page}</loc><lastmod>{today}</lastmod></url>" for page in ("",))
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n', encoding="utf-8")

def prerender(stories, limit=60):
    """The newest headlines as plain HTML. The page script redraws the list when it runs."""
    seen, rows = set(), []
    for s in sorted(stories, key=lambda s: s["t"], reverse=True):
        if s["h"] in seen:
            continue
        seen.add(s["h"])
        when = datetime.fromtimestamp(s["t"], timezone.utc).strftime("%d %b %H:%M UTC")
        rows.append(f'<article><p class="m">{html.escape(s["o"])} · {when}</p>'
                    f'<a href="{html.escape(s["u"])}" target="_blank" rel="noopener"><h2>{html.escape(s["h"])}</h2></a></article>')
        if len(rows) == limit:
            break
    return "".join(rows)

def render(stories):
    data = json.dumps(stories, ensure_ascii=False).replace("<", "\\u003c")
    template = Path(__file__).with_name("template.html").read_text(encoding="utf-8")
    stamp = str(int(datetime.now(timezone.utc).timestamp()))
    values = {"__UPDATED__": stamp, "__DATA__": data, "__LIST__": prerender(stories),
              "__PUSH_URL__": json.dumps(PUSH_URL.rstrip("/"))}
    # One pass, so text inside a headline is never treated as a placeholder.
    return re.sub("|".join(values), lambda m: values[m.group()], template)

if __name__ == "__main__":
    stories = collect()
    if not stories:
        raise SystemExit("No stories fetched, so the current site is left as it is.")
    out = Path("_site")
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(render(stories), encoding="utf-8")
    write_app_files(out)
    write_sitemap(out)
    # Read by push/send.mjs; not published.
    Path("stories.json").write_text(json.dumps(stories), encoding="utf-8")

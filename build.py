"""Fetch golf headlines and write _site/index.html. Uses only the standard library."""
import html, json, re, urllib.parse, urllib.request, xml.etree.ElementTree as ET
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
    ("Thailand", None, google('"All Thailand Golf Tour" OR "Thailand golf" OR "Thai golfer"')),
    ("Australasia", None, google('golf Australia OR "New Zealand"')),
    ("Africa", None, google('golf "South Africa" OR "Sunshine Tour" OR Kenya')),
]
PER_FEED = 12

# Rule: the site is free and accessible to everyone, so stories from outlets that need a paid
# subscription to read are never shown. To block another outlet, add its name and/or domain here.
PAYWALLED_OUTLETS = {
    "the times", "the sunday times", "times", "sunday times", "the telegraph", "telegraph", "the daily telegraph",
    "financial times", "ft", "the wall street journal", "wall street journal", "wsj", "bloomberg",
    "the athletic", "the new york times", "new york times", "the washington post", "washington post",
    "barron's", "barrons", "the economist", "business insider", "golf digest", "golfweek",
    "the scotsman", "the herald", "the herald scotland", "the irish times", "irish independent",
    "the australian", "the sydney morning herald", "the age", "australian financial review",
    "the courier-mail", "herald sun", "the daily telegraph australia", "nz herald", "the new zealand herald",
    "south china morning post", "scmp", "the straits times", "nikkei asia", "business day", "mail & guardian",
    "the sunday times golf", "golf+", "espn+",
}
PAYWALLED_DOMAINS = {
    "thetimes.co.uk", "thetimes.com", "thesundaytimes.co.uk", "telegraph.co.uk", "ft.com", "wsj.com",
    "bloomberg.com", "nytimes.com", "theathletic.com", "washingtonpost.com", "barrons.com", "economist.com",
    "businessinsider.com", "golfdigest.com", "golfweek.usatoday.com", "scotsman.com", "heraldscotland.com",
    "irishtimes.com", "independent.ie", "theaustralian.com.au", "smh.com.au", "theage.com.au", "afr.com",
    "couriermail.com.au", "heraldsun.com.au", "dailytelegraph.com.au", "nzherald.co.nz", "scmp.com",
    "straitstimes.com", "asia.nikkei.com", "businessday.co.za", "mg.co.za",
}

def is_paywalled(outlet, link, outlet_url=""):
    if (outlet or "").strip().lower() in PAYWALLED_OUTLETS:
        return True
    for address in (link, outlet_url):
        host = (urllib.parse.urlparse(address or "").hostname or "").lower()
        if any(host == d or host.endswith("." + d) for d in PAYWALLED_DOMAINS):
            return True
    return False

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
        outlet_url = (item.find("source").get("url", "") if item.find("source") is not None else "")
        if is_paywalled(outlet, link, outlet_url):
            continue
        if title and link.startswith("https://"):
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

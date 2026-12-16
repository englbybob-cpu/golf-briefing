"""Build _site/betting.html: tournaments by area, plus odds for the majors. Standard library only."""
import csv, html, json, os, urllib.request
from datetime import date, datetime, timezone
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).parent
AREAS = ["USA", "UK & Ireland", "Europe", "Middle East", "Asia", "Africa", "Americas"]
ODDS_LINKS = {
    "PGA Tour": "https://www.oddschecker.com/golf/pga-tour",
    "PGA Tour / DP World Tour": "https://www.oddschecker.com/golf",
    "DP World Tour": "https://www.oddschecker.com/golf/european-tour",
    "LPGA": "https://www.oddschecker.com/golf",
}
MAJORS = {  # The Odds API covers only these four golf events
    "golf_masters_tournament_winner": "The Masters",
    "golf_pga_championship_winner": "PGA Championship",
    "golf_us_open_winner": "US Open",
    "golf_the_open_championship_winner": "The Open",
}
API = "https://api.the-odds-api.com/v4/sports"
CACHE = Path("odds-cache/odds.json")  # kept for a day by the workflow, to save API credits

def fetch_json(url):
    with urllib.request.urlopen(url, timeout=20) as response:
        return json.load(response)

def fraction(price):
    """Decimal odds (9.0) as UK fractional odds (8/1)."""
    f = Fraction(price - 1).limit_denominator(20)
    return f"{f.numerator}/{f.denominator}"

def best_prices(events):
    """Longest price on each player across the bookmakers returned."""
    best = {}
    for event in events:
        for book in event.get("bookmakers", []):
            for market in book.get("markets", []):
                if market.get("key") != "outrights":
                    continue
                for o in market.get("outcomes", []):
                    if o["price"] > best.get(o["name"], (0, ""))[0]:
                        best[o["name"]] = (o["price"], book["title"])
    return sorted(((name, p, b) for name, (p, b) in best.items()), key=lambda r: (r[1], r[0]))

def get_odds(key, get=fetch_json, cache=CACHE):
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    if not key:
        return None
    try:
        active = {s["key"] for s in get(f"{API}/?apiKey={key}") if s.get("active")}
    except Exception as error:  # odds must never stop the site building
        print(f"FAILED odds list: {type(error).__name__}")
        return None
    markets = []
    for sport, name in MAJORS.items():
        if sport not in active:
            continue
        try:
            events = get(f"{API}/{sport}/odds/?apiKey={key}&regions=uk&markets=outrights&oddsFormat=decimal")
            prices = best_prices(events)
            print(f"Odds {name}: {len(prices)} players")
            if prices:
                markets.append([name, prices])
        except Exception as error:
            print(f"FAILED odds {name}: {type(error).__name__}")
    if not markets:
        return None
    data = {"at": datetime.now(timezone.utc).timestamp(), "markets": markets}
    cache.parent.mkdir(exist_ok=True)
    cache.write_text(json.dumps(data), encoding="utf-8")
    return data

def day(text):
    d = date.fromisoformat(text)
    return f"{d.day} {d:%b %Y}"

def fixtures(today, path=HERE / "fixtures.csv"):
    with open(path, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if date.fromisoformat(r["end"]) >= today]

def render(rows, odds):
    e = html.escape
    out = []
    if odds:
        when = datetime.fromtimestamp(odds["at"], timezone.utc).strftime("%d %b %H:%M UTC")
        out.append(f'<section><h2>Odds for the majors</h2><p class="m">Best price from UK bookmakers, taken {when}. '
                   'Prices change, so check before betting.</p>')
        for name, prices in odds["markets"]:
            body = "".join(f"<tr><td>{e(p)}</td><td>{fraction(price)}</td><td>{e(book)}</td></tr>"
                           for p, price, book in prices)
            out.append(f"<details><summary>{e(name)}</summary><table><tr><th>Player</th><th>Odds</th>"
                       f"<th>Bookmaker</th></tr>{body}</table></details>")
        out.append("</section>")
    for area in AREAS:
        found = [r for r in rows if r["area"] == area]
        if not found:
            continue
        out.append(f'<section data-area="{e(area)}"><h2>{e(area)}</h2>')
        for r in found:
            dates = f'{day(r["start"])} to {day(r["end"])}' if r["start"] else f'Week ending {day(r["end"])}'
            out.append(f'<article><p class="m">{e(r["tour"])} · {dates}</p><h3>{e(r["name"])}</h3>'
                       f'<a href="{ODDS_LINKS[r["tour"]]}" target="_blank" rel="noopener">See odds on Oddschecker</a></article>')
        out.append("</section>")
    template = (HERE / "betting_template.html").read_text(encoding="utf-8")
    return template.replace("__BODY__", "\n".join(out))

def build(out):
    odds = get_odds(os.environ.get("ODDS_API_KEY", "").strip())
    page = render(fixtures(datetime.now(timezone.utc).date()), odds)
    (out / "betting.html").write_text(page, encoding="utf-8")

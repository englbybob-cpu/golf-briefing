# golf-briefing

Golf headlines, refreshed every 3 hours: https://englbybob-cpu.github.io/golf-briefing/

Sources are listed in `build.py`. One-time setup: Settings > Pages > Source: GitHub Actions.

## Content rule

Show each story as headline, source and link only. Do not add article extracts, pictures or rewrites, to avoid copyright problems.

## Betting page

`betting.py` builds `betting.html`. Tournaments come from `fixtures.csv` (2027 PGA, DP World and LPGA tours, entered by hand, so update it when schedules change). Finished events drop off.

Odds for the four majors need a key from https://the-odds-api.com, saved under Settings > Secrets and variables > Actions as `ODDS_API_KEY`. They are fetched once a day.

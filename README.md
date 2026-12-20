# golf-briefing

Golf headlines, refreshed every 3 hours: https://englbybob-cpu.github.io/golf-briefing/

Sources are listed in `build.py`. One-time setup: Settings > Pages > Source: GitHub Actions.

## Content rule

Show each story as headline, source and link only. Do not add article extracts, pictures or rewrites, to avoid copyright problems.

The news must be free and accessible to everyone. Never show stories from outlets that need a paid subscription to read. Paywalled outlets are blocked in `PAYWALLED_OUTLETS` and `PAYWALLED_DOMAINS` in `build.py`; add any new one there, and do not add paywalled feeds to `FEEDS`.

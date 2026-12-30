# golf-briefing

Golf headlines, refreshed every 3 hours: https://englbybob-cpu.github.io/golf-briefing/

Sources are listed in `build.py`. One-time setup: Settings > Pages > Source: GitHub Actions.

## Content rule

Show each story as headline, source and link only. Do not add article extracts, pictures or rewrites, to avoid copyright problems.

## Notifications

`notify/worker.js` runs on Cloudflare as `golf-notify` (database `golf-notify`, tables in `notify/schema.sql`, runs every 15 minutes). It reads the headlines from the live page and sends web push alerts. Changing this file does not redeploy the Worker.

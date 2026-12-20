# Getting Golf briefing onto Google Play

Prepared 20 Dec 2026. The web app is already installable (manifest, icons 192/512 incl. maskable, privacy page).

## Before you start
- Google Play developer account (one-off fee, around $25): https://play.google.com/console
- Privacy policy URL (ready): https://englbybob-cpu.github.io/golf-briefing/privacy.html
- Note: new personal accounts may need a closed test with a number of testers for a set period before going public. Check the Play Console for the current rule.

## IMPORTANT: full-screen app needs a domain root
An Android app made from a website (Trusted Web Activity) only hides the browser address bar if Google can verify you own the site, using a file at `/.well-known/assetlinks.json` at the ROOT of the domain.
`englbybob-cpu.github.io/golf-briefing/` is a sub-folder, so the file can't be placed at the right spot. Pick one:
1. Easiest: create a second public repo named exactly `englbybob-cpu.github.io` containing `.well-known/assetlinks.json` (and enable Pages). This serves the file at the domain root.
2. Best long term: buy a custom domain (about 10 pounds a year) and point GitHub Pages at it. Then change the manifest to the new domain.
Without either, the app still works but shows a browser address bar at the top.

## Steps
1. Go to https://www.pwabuilder.com and enter the site address.
2. Choose Android, then Google Play. Use package ID like `io.github.englbybob.golfbriefing` (cannot change later), app name "Golf briefing", short name "Golf Briefing".
3. Let it generate the signing key. KEEP the key file and passwords somewhere safe; losing them means you cannot update the app.
4. Download the package. It includes an `assetlinks.json` snippet with your key fingerprint: put that in the root file from the section above.
5. In Play Console, create the app, upload the `.aab` file, then fill in the listing below.

## Listing text
**App name:** Golf Briefing
**Short description (80 chars max):** Free golf headlines from around the world, updated every 3 hours.
**Full description:**
Golf briefing is a free, simple way to keep up with golf. Headlines from around the world are refreshed every 3 hours, with live tour scores in a scrolling strip at the top.

- Headlines from many sources in one place, with the source named on every story
- Filter by region, source and time
- Search for a player or event
- Follow your favourite players and see only their stories
- Live scores and quick links to leaderboards
- No account, no adverts

Each story shows the headline, the source and a link. Tap to read it on the publisher's own website.

**Category:** News & Magazines (or Sports)
**Contact:** use your email address in the Play Console form
**Privacy policy:** https://englbybob-cpu.github.io/golf-briefing/privacy.html

## Graphics
- App icon 512x512: `assets/icon-512.png`
- Feature graphic 1024x500: `store/feature-graphic.png`
- Phone screenshots (at least 2): take them yourself on your phone from the live page (headlines list, filters, scores strip).

## Play Console forms
- Data safety: no personal data collected or shared by the app. Anonymous visit statistics via GoatCounter (no cookies, no IP stored). Check the form wording against your answers at the time.
- Content rating: answer the questionnaire (news, no user content): expect "Everyone".
- Ads: none.

## Apple App Store (later, optional)
Apple developer account is about $99 a year, needs a Mac with Xcode, and Apple often rejects apps that are just a website. It would need a native feature (for example notifications) to be accepted. Not recommended until the Android version shows demand.

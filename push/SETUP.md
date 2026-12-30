# Turning on alerts

Make up a long password first (30 or more letters and numbers). You use it twice.

## Cloudflare (dash.cloudflare.com, free account)

1. Storage & Databases > KV > Create a namespace called `golf-alerts`.
2. Workers & Pages > Create > Worker (Hello World). Name it `golf-alerts` and deploy.
3. Edit code: delete everything, paste in `push/worker.js`, deploy.
4. Worker > Bindings > Add > KV namespace. Variable name `ALERTS`, namespace `golf-alerts`.
5. Worker > Settings > Variables and Secrets > Add. Type Secret, name `ADMIN_TOKEN`, value: your password.
6. Copy the Worker address (ends in `.workers.dev`).

## GitHub (this repo > Settings > Secrets and variables > Actions)

1. Variables tab: new variable `PUSH_URL`, value: the Worker address.
2. Secrets tab: new secret `PUSH_ADMIN_TOKEN`, value: the same password.

## Last step

Put the Worker address in `PUSH_URL` near the top of `build.py`. The alerts menu appears once that is live.

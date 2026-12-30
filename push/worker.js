// Cloudflare Worker for Golf briefing alerts. Paste this whole file into the Worker editor.
// Needs: a KV namespace bound as ALERTS, and a secret called ADMIN_TOKEN.
const SITE = "https://englbybob-cpu.github.io";
const PUSH_HOSTS = [/^fcm\.googleapis\.com$/, /\.push\.apple\.com$/, /^updates\.push\.services\.mozilla\.com$/, /\.notify\.windows\.com$/];

const b64 = bytes => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

// The signing keys are made on first use, so nobody has to create or copy them.
async function vapid(env) {
  const saved = await env.ALERTS.get("vapid", "json");
  if (saved) return saved;
  const pair = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"]);
  const keys = {
    publicKey: b64(await crypto.subtle.exportKey("raw", pair.publicKey)),
    privateJwk: await crypto.subtle.exportKey("jwk", pair.privateKey),
  };
  await env.ALERTS.put("vapid", JSON.stringify(keys));
  return keys;
}

function validEndpoint(value) {
  try {
    const url = new URL(value);
    return value.length < 1000 && url.protocol === "https:" && PUSH_HOSTS.some(h => h.test(url.hostname));
  } catch { return false; }
}

const names = list => (Array.isArray(list) ? list : [])
  .filter(x => typeof x === "string").map(x => x.trim().slice(0, 40)).filter(x => x.length > 1).slice(0, 15);

const idFor = async endpoint => "sub:" + b64(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(endpoint)));

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const cors = { "access-control-allow-origin": SITE, "access-control-allow-methods": "GET, POST", "access-control-allow-headers": "content-type" };
    const reply = (body, status = 200) => Response.json(body, { status, headers: cors });
    if (request.method === "OPTIONS") return new Response(null, { headers: cors });

    if (request.method === "GET" && url.pathname === "/key") return reply({ publicKey: (await vapid(env)).publicKey });

    if (request.method === "POST" && (url.pathname === "/subscribe" || url.pathname === "/unsubscribe")) {
      const text = await request.text();
      let body;
      try { body = JSON.parse(text.slice(0, 5000)); } catch { return reply({ error: "bad request" }, 400); }
      const sub = body?.subscription;
      if (!sub || !validEndpoint(sub.endpoint)) return reply({ error: "bad subscription" }, 400);
      const id = await idFor(sub.endpoint);
      if (url.pathname === "/unsubscribe") { await env.ALERTS.delete(id); return reply({ ok: true }); }
      const { p256dh, auth } = sub.keys || {};
      if (typeof p256dh !== "string" || typeof auth !== "string" || p256dh.length > 200 || auth.length > 100) return reply({ error: "bad keys" }, 400);
      const regions = names(body.regions), players = names(body.players);
      if (!regions.length && !players.length) return reply({ error: "choose something" }, 400);
      await env.ALERTS.put(id, JSON.stringify({ subscription: { endpoint: sub.endpoint, keys: { p256dh, auth } }, regions, players }));
      return reply({ ok: true });
    }

    // Everything below is only for the news update job.
    if (!env.ADMIN_TOKEN || request.headers.get("authorization") !== "Bearer " + env.ADMIN_TOKEN) return reply({ error: "not allowed" }, 401);

    if (request.method === "GET" && url.pathname === "/state") {
      return reply({ vapid: await vapid(env), seen: await env.ALERTS.get("seen", "json") });
    }
    if (request.method === "GET" && url.pathname === "/subs") {
      const page = await env.ALERTS.list({ prefix: "sub:", limit: 200, cursor: url.searchParams.get("cursor") || undefined });
      const subs = await Promise.all(page.keys.map(k => env.ALERTS.get(k.name, "json")));
      return reply({ subs: subs.filter(Boolean), cursor: page.list_complete ? null : page.cursor });
    }
    if (request.method === "POST" && url.pathname === "/done") {
      const { seen, gone } = await request.json();
      await env.ALERTS.put("seen", JSON.stringify(seen));
      for (const endpoint of (gone || []).slice(0, 500)) await env.ALERTS.delete(await idFor(endpoint));
      return reply({ ok: true });
    }
    return reply({ error: "not found" }, 404);
  },
};

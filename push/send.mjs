// Sends alerts for new headlines. Run by the news update job; uses only what Node includes.
import crypto from "node:crypto";
import { readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";

const SITE = "https://englbybob-cpu.github.io/golf-briefing/";
const b64 = buf => Buffer.from(buf).toString("base64url");
const unb64 = text => Buffer.from(text, "base64url");
const hkdf = (salt, ikm, info, length) => Buffer.from(crypto.hkdfSync("sha256", ikm, salt, info, length));

// Web Push message encryption (RFC 8291, aes128gcm).
export function encrypt(keys, text) {
  const theirs = unb64(keys.p256dh);
  const ecdh = crypto.createECDH("prime256v1");
  const ours = ecdh.generateKeys();
  const ikm = hkdf(unb64(keys.auth), ecdh.computeSecret(theirs), Buffer.concat([Buffer.from("WebPush: info\0"), theirs, ours]), 32);
  const salt = crypto.randomBytes(16);
  const cipher = crypto.createCipheriv("aes-128-gcm", hkdf(salt, ikm, "Content-Encoding: aes128gcm\0", 16), hkdf(salt, ikm, "Content-Encoding: nonce\0", 12));
  const body = Buffer.concat([cipher.update(Buffer.concat([Buffer.from(text), Buffer.from([2])])), cipher.final(), cipher.getAuthTag()]);
  const size = Buffer.alloc(4);
  size.writeUInt32BE(4096);
  return Buffer.concat([salt, size, Buffer.from([ours.length]), ours, body]);
}

export function authorization(endpoint, vapid) {
  const part = value => b64(JSON.stringify(value));
  const unsigned = part({ typ: "JWT", alg: "ES256" }) + "." +
    part({ aud: new URL(endpoint).origin, exp: Math.floor(Date.now() / 1000) + 43200, sub: SITE });
  const key = crypto.createPrivateKey({ key: vapid.privateJwk, format: "jwk" });
  const signature = crypto.sign("sha256", Buffer.from(unsigned), { key, dsaEncoding: "ieee-p1363" });
  return `vapid t=${unsigned}.${b64(signature)}, k=${vapid.publicKey}`;
}

const plain = text => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

export function mentions(headline, name) {
  const safe = plain(name).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`(?<![\\p{L}\\p{N}])${safe}(?![\\p{L}\\p{N}])`, "u").test(plain(headline));
}

const ids = story => [story.u, plain(story.h)];

// New means not sent before and published in the last day.
export function fresh(stories, seen, now = Date.now() / 1000) {
  const old = new Set(seen);
  return stories.filter(s => now - s.t < 86400 && !ids(s).some(id => old.has(id)));
}

// One alert per person per update, however many stories match.
export function alertFor(person, stories) {
  const found = new Map(), why = new Set();
  for (const story of [...stories].sort((a, b) => b.t - a.t)) {
    const hits = [...person.players.filter(p => mentions(story.h, p)), ...person.regions.filter(r => r === story.r)];
    if (!hits.length) continue;
    hits.forEach(h => why.add(h));
    if (!found.has(story.h)) found.set(story.h, story);
  }
  const list = [...found.values()];
  if (!list.length) return null;
  const about = [...why].slice(0, 3).join(", ");
  return list.length === 1
    ? { title: `${about}: ${list[0].o}`, body: list[0].h, url: list[0].u }
    : { title: `${list.length} new stories: ${about}`, body: list[0].h, url: SITE };
}

async function main() {
  const base = (process.env.PUSH_URL || "").replace(/\/$/, ""), token = process.env.PUSH_ADMIN_TOKEN;
  if (!base || !token) return console.log("Alerts are not set up yet, so nothing was sent.");
  const api = async (path, body) => {
    const response = await fetch(base + path, {
      method: body ? "POST" : "GET",
      headers: { authorization: "Bearer " + token, "content-type": "application/json" },
      body: body && JSON.stringify(body),
    });
    if (!response.ok) throw new Error(`${path} returned ${response.status}`);
    return response.json();
  };
  const stories = JSON.parse(await readFile("stories.json", "utf8"));
  const { vapid, seen } = await api("/state");
  // The very first run only records what is already there.
  const news = seen ? fresh(stories, seen) : [];
  const gone = [];
  let sent = 0, failed = 0, cursor = "";
  do {
    const page = await api("/subs" + (cursor ? "?cursor=" + encodeURIComponent(cursor) : ""));
    for (const person of page.subs) {
      const alert = alertFor(person, news);
      if (!alert) continue;
      const { endpoint, keys } = person.subscription;
      try {
        const response = await fetch(endpoint, {
          method: "POST",
          headers: { authorization: authorization(endpoint, vapid), "content-encoding": "aes128gcm", "content-type": "application/octet-stream", ttl: "86400" },
          body: encrypt(keys, JSON.stringify(alert)),
          signal: AbortSignal.timeout(15000),
        });
        if (response.ok) sent++;
        else if (response.status === 404 || response.status === 410) gone.push(endpoint);
        else { failed++; console.log("Push service returned", response.status); }
      } catch (error) { failed++; console.log("Send failed:", error.message); }
    }
    cursor = page.cursor;
  } while (cursor);
  const keep = [...new Set([...stories.flatMap(ids), ...(seen || [])])].slice(0, 4000);
  await api("/done", { seen: keep, gone });
  console.log(`New stories: ${news.length}. Alerts sent: ${sent}, failed: ${failed}, expired: ${gone.length}.`);
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) await main();

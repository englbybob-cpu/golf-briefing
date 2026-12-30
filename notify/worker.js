// Golf Briefing notifications: stores who wants what, and every 15 minutes sends a push for new headlines.
const SITE = "https://englbybob-cpu.github.io/golf-briefing/";
const ORIGIN = "https://englbybob-cpu.github.io";
const REGIONS = ["Top","Equipment","Amateur","Senior","USA","UK & Ireland","Europe","Asia","Thailand","Australasia","Africa"];
// Only real browser push services, so the Worker cannot be made to call other addresses.
const PUSH_HOSTS = /(^|\.)(fcm\.googleapis\.com|push\.apple\.com|push\.services\.mozilla\.com|notify\.windows\.com)$/;
const MAX_SUBS = 1000, PER_RUN = 11; // free plan: 50 database queries per run, up to 4 per person

const b64 = bytes => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
const enc = obj => b64(new TextEncoder().encode(JSON.stringify(obj)));

// The signing key is made by the Worker itself on first use and never leaves its database.
async function keys(db) {
  let row = await db.prepare("SELECT v FROM config WHERE k='vapid'").first();
  if (!row) {
    const pair = await crypto.subtle.generateKey({name:"ECDSA",namedCurve:"P-256"}, true, ["sign"]);
    const value = JSON.stringify({
      jwk: await crypto.subtle.exportKey("jwk", pair.privateKey),
      pub: b64(await crypto.subtle.exportKey("raw", pair.publicKey))
    });
    await db.prepare("INSERT OR IGNORE INTO config VALUES ('vapid',?)").bind(value).run();
    row = await db.prepare("SELECT v FROM config WHERE k='vapid'").first();
  }
  return JSON.parse(row.v);
}

// A push with no content: the phone then asks /latest what to show.
async function push(db, endpoint) {
  const k = await keys(db);
  const head = enc({typ:"JWT",alg:"ES256"});
  const body = enc({aud:new URL(endpoint).origin, exp:Math.floor(Date.now()/1000)+43200, sub:SITE});
  const key = await crypto.subtle.importKey("jwk", k.jwk, {name:"ECDSA",namedCurve:"P-256"}, false, ["sign"]);
  const sig = b64(await crypto.subtle.sign({name:"ECDSA",hash:"SHA-256"}, key, new TextEncoder().encode(head+"."+body)));
  const res = await fetch(endpoint, {method:"POST", redirect:"manual",
    headers:{Authorization:"vapid t=" + head + "." + body + "." + sig + ", k=" + k.pub, TTL:"10800", Urgency:"normal", "Content-Length":"0"}});
  if (res.status === 404 || res.status === 410) await db.prepare("DELETE FROM subs WHERE endpoint=?").bind(endpoint).run();
  return res.status;
}

function goodEndpoint(value) {
  try { const u = new URL(value); return value.length < 1000 && u.protocol === "https:" && PUSH_HOSTS.test(u.hostname); }
  catch { return false; }
}

const cors = {"Access-Control-Allow-Origin":ORIGIN, "Access-Control-Allow-Methods":"GET,POST,OPTIONS", "Access-Control-Allow-Headers":"Content-Type"};
const reply = (data, status=200) => new Response(JSON.stringify(data), {status, headers:{...cors, "Content-Type":"application/json", "Cache-Control":"no-store"}});

export function matches(story, golfers, regions) {
  if (regions.includes(story.r)) return true;
  return golfers.some(name => {
    const safe = name.replace(/[.*+?^$(){}|[\]\\]/g, "\\$&");
    return new RegExp("(?<![\\p{L}\\p{N}])" + safe + "(?![\\p{L}\\p{N}])", "iu").test(story.h);
  });
}

export function message(found) {
  const titles = [...new Set(found.map(s => s.h))];
  if (titles.length === 1) return {title:"Golf Briefing", body:titles[0], url:SITE};
  return {title:titles.length + " new golf headlines", body:titles.slice(0,3).join("\n"), url:SITE};
}

async function check(env) {
  const db = env.DB, now = Date.now();
  const page = await (await fetch(SITE + "?n=" + now, {cf:{cacheTtl:0}})).text();
  const found = page.match(/^const D=(\[.*\]);$/m);
  if (!found) throw new Error("No headlines found on the site");
  await db.prepare("INSERT OR IGNORE INTO stories (h,r,seen) SELECT json_extract(value,'$.h'), json_extract(value,'$.r'), ?1 FROM json_each(?2)")
    .bind(now, found[1]).run();
  await db.prepare("DELETE FROM stories WHERE seen < ?").bind(now - 30*864e5).run();
  const newest = (await db.prepare("SELECT MAX(seen) AS m FROM stories").first()).m;
  const subs = (await db.prepare("SELECT * FROM subs WHERE checked < ? ORDER BY checked LIMIT ?").bind(newest, PER_RUN).all()).results;
  for (const sub of subs) {
    try {
      const fresh = (await db.prepare("SELECT h,r FROM stories WHERE seen > ?").bind(sub.checked).all()).results;
      const hits = fresh.filter(s => matches(s, JSON.parse(sub.golfers), JSON.parse(sub.regions)));
      if (hits.length) {
        await db.prepare("UPDATE subs SET checked=?, pending=? WHERE endpoint=?").bind(now, JSON.stringify(message(hits)), sub.endpoint).run();
        await push(db, sub.endpoint);
      } else {
        await db.prepare("UPDATE subs SET checked=? WHERE endpoint=?").bind(now, sub.endpoint).run();
      }
    } catch (error) { console.log("subscriber failed", error.message); }
  }
}

async function handle(request, env) {
  const path = new URL(request.url).pathname, db = env.DB;
  if (request.method === "OPTIONS") return new Response(null, {headers:cors});
  if (request.method === "GET" && path === "/key") return reply({key:(await keys(db)).pub});
  if (request.method !== "POST") return reply({error:"Not found"}, 404);
  const text = await request.text();
  if (text.length > 4000) return reply({error:"Too large"}, 413);
  let data; try { data = JSON.parse(text); } catch { return reply({error:"Bad request"}, 400); }
  const endpoint = data?.endpoint;
  if (typeof endpoint !== "string" || !goodEndpoint(endpoint)) return reply({error:"Bad request"}, 400);
  if (path === "/latest") {
    const row = await db.prepare("SELECT pending FROM subs WHERE endpoint=?").bind(endpoint).first();
    return reply(row?.pending ? JSON.parse(row.pending) : {title:"Golf Briefing", body:"New golf headlines", url:SITE});
  }
  // The site is the only page allowed to change sign-ups.
  if (request.headers.get("Origin") !== ORIGIN) return reply({error:"Not allowed"}, 403);
  if (path === "/unsubscribe") {
    await db.prepare("DELETE FROM subs WHERE endpoint=?").bind(endpoint).run();
    return reply({ok:true});
  }
  if (path === "/subscribe") {
    const golfers = (Array.isArray(data.golfers) ? data.golfers : []).filter(x => typeof x === "string").map(x => x.trim().slice(0,40)).filter(x => x.length > 1).slice(0,20);
    const regions = (Array.isArray(data.regions) ? data.regions : []).filter(x => REGIONS.includes(x));
    if (!golfers.length && !regions.length) return reply({error:"Choose a golfer or region"}, 400);
    const old = await db.prepare("SELECT 1 FROM subs WHERE endpoint=?").bind(endpoint).first();
    if (!old && (await db.prepare("SELECT COUNT(*) AS n FROM subs").first()).n >= MAX_SUBS) return reply({error:"Sign-ups are full"}, 503);
    const welcome = JSON.stringify({title:"Golf Briefing", body:"Notifications are on.", url:SITE});
    await db.prepare("INSERT INTO subs (endpoint,golfers,regions,checked,pending) VALUES (?1,?2,?3,?4,?5) ON CONFLICT(endpoint) DO UPDATE SET golfers=?2, regions=?3, pending=?5")
      .bind(endpoint, JSON.stringify(golfers), JSON.stringify(regions), Date.now(), welcome).run();
    if (!old) await push(db, endpoint);
    return reply({ok:true});
  }
  return reply({error:"Not found"}, 404);
}

export default {
  fetch: handle,
  async scheduled(event, env, ctx) { ctx.waitUntil(check(env)); }
};

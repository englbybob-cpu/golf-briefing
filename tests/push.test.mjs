import test from "node:test";
import assert from "node:assert/strict";
import crypto from "node:crypto";
import worker from "../push/worker.js";
import { encrypt, authorization, mentions, fresh, alertFor } from "../push/send.mjs";

const store = new Map();
const env = { ADMIN_TOKEN: "secret", ALERTS: {
  get: async (k, t) => store.has(k) ? (t === "json" ? JSON.parse(store.get(k)) : store.get(k)) : null,
  put: async (k, v) => store.set(k, v),
  delete: async k => store.delete(k),
  list: async ({ prefix }) => ({ keys: [...store.keys()].filter(k => k.startsWith(prefix)).map(name => ({ name })), list_complete: true }),
} };
const call = (path, body, token) => worker.fetch(new Request("https://w.test" + path, {
  method: body ? "POST" : "GET", body: body && JSON.stringify(body), headers: token ? { authorization: "Bearer " + token } : {} }), env);
const sub = { endpoint: "https://fcm.googleapis.com/fcm/send/abc", keys: { p256dh: "a", auth: "b" } };

test("worker saves, lists, protects and removes", async () => {
  assert.equal((await call("/subscribe", { subscription: sub, players: ["McIlroy"] })).status, 200);
  assert.equal((await call("/subscribe", { subscription: { ...sub, endpoint: "https://evil.example/x" }, players: ["X y"] })).status, 400);
  assert.equal((await call("/subs")).status, 401);
  assert.equal((await (await call("/subs", null, "secret")).json()).subs.length, 1);
  await call("/unsubscribe", { subscription: sub });
  assert.equal((await (await call("/subs", null, "secret")).json()).subs.length, 0);
});

test("message can be decrypted and is signed with the worker's key", async () => {
  const me = crypto.createECDH("prime256v1"), pub = me.generateKeys(), auth = crypto.randomBytes(16);
  const out = encrypt({ p256dh: pub.toString("base64url"), auth: auth.toString("base64url") }, "hello");
  const salt = out.subarray(0, 16), theirs = out.subarray(21, 86), body = out.subarray(86);
  const h = (s, i, info, n) => Buffer.from(crypto.hkdfSync("sha256", i, s, info, n));
  const ikm = h(auth, me.computeSecret(theirs), Buffer.concat([Buffer.from("WebPush: info\0"), pub, theirs]), 32);
  const d = crypto.createDecipheriv("aes-128-gcm", h(salt, ikm, "Content-Encoding: aes128gcm\0", 16), h(salt, ikm, "Content-Encoding: nonce\0", 12));
  d.setAuthTag(body.subarray(-16));
  assert.equal(Buffer.concat([d.update(body.subarray(0, -16)), d.final()]).toString(), "hello\x02");

  const { vapid } = await (await call("/state", null, "secret")).json();
  const [, jwt] = authorization(sub.endpoint, vapid).match(/t=([^,]+),/);
  const [a, b, sig] = jwt.split(".");
  const key = await crypto.webcrypto.subtle.importKey("raw", Buffer.from(vapid.publicKey, "base64url"), { name: "ECDSA", namedCurve: "P-256" }, false, ["verify"]);
  assert.ok(await crypto.webcrypto.subtle.verify({ name: "ECDSA", hash: "SHA-256" }, key, Buffer.from(sig, "base64url"), Buffer.from(a + "." + b)));
});

test("matching and new-story rules", () => {
  assert.ok(mentions("Åberg leads", "aberg"));
  assert.ok(!mentions("Kimball wins", "Kim"));
  const s = { u: "https://x/1", h: "McIlroy wins", o: "BBC", r: "Europe", t: 1000 };
  assert.equal(fresh([s], [], 1100).length, 1);
  assert.equal(fresh([s], [s.u], 1100).length, 0);
  assert.equal(alertFor({ players: ["McIlroy"], regions: [] }, [s]).url, s.u);
  assert.equal(alertFor({ players: [], regions: ["Asia"] }, [s]), null);
});

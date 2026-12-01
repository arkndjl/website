// Site worker: static assets (public/) plus /api/plays, the ST. CLAIRE song play counter, /api/posts (article views and
// favorites, PostStats below), /api/views (page and item views, same class), /api/fits (outfit ratings, same class) and /api/photo (On3 recruit photos).
// Only /api/* runs this code (run_worker_first in wrangler.toml); every other path is served straight from assets.
//   GET  /api/plays          -> {"ambro_sia": 12, "PHOENiX": 9}
//   POST /api/plays/<slug>   -> {"slug": "...", "plays": 13, "counted": true}
// <slug> is a track's mp3 name in /audio/ (ambro_sia for /audio/ambro_sia.mp3); unknown slugs are refused.
// Counts live in one SQLite Durable Object (no KV namespace or secret to set up). Dedupe: one count per
// visitor (hashed IP + user agent, salted per day, never stored raw) per song per 10 minutes, and at most
// 30 counts per visitor per hour across all songs.

import { DurableObject } from "cloudflare:workers";

const SLUG = /^[A-Za-z0-9_.-]{1,64}$/;
const SAME_SONG_MS = 10 * 60 * 1000;
const HOURLY_CAP = 30;

function json(body, status = 200, extra = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...extra },
  });
}

async function visitorKey(request) {
  const ip = request.headers.get("cf-connecting-ip") || "0";
  const ua = request.headers.get("user-agent") || "";
  const day = new Date().toISOString().slice(0, 10);
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`${day}|${ip}|${ua}`));
  return [...new Uint8Array(buf).slice(0, 12)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function looksLikeBot(ua) {
  return !ua || /bot|crawl|spider|slurp|headless|curl|wget|python|httpclient|preview/i.test(ua);
}

// Cloudflare's own clock (wrangler.toml [triggers]) starts the feed workflows that GitHub's cron skips. Each one is
// a workflow_dispatch of an existing workflow, so its concurrency group still queues or merges overlapping runs.
// Needs a GitHub token as a secret on this Worker (Workers & Pages > website > Settings > Variables and Secrets, not the
// build variables and not a repo Actions secret): a fine-grained token on arkndjl/website with Actions: read and write.
// Any of these names works. /api/feeds says which name it found (never the value) and how the last dispatch went.
const DISPATCH = ["odds-snap.yml", "esea.yml", "picks-refresh.yml"];
const TOKEN_NAMES = ["GITHUB_TOKEN", "GH_TOKEN", "GITHUB_PAT", "GH_PAT", "GITHUB_API_TOKEN", "GITHUB_ACCESS_TOKEN", "GH_DISPATCH_TOKEN"];

function ghToken(env) {
  for (const k of TOKEN_NAMES) if (typeof env[k] === "string" && env[k].trim()) return [k, env[k].trim()];
  // a name typed with other case, spaces or wording (github token, GitHubToken, GH-PAT)
  for (const k of Object.keys(env)) {
    const n = k.toUpperCase().replace(/[^A-Z]/g, "");
    if (typeof env[k] === "string" && env[k].trim() && /(GITHUB|^GH)/.test(n) && /(TOKEN|PAT|KEY)/.test(n)) return [k, env[k].trim()];
  }
  return [null, null];
}

// names (never values) of the text bindings this Worker sees, so a secret saved somewhere else shows by its absence
function textBindings(env) {
  return Object.keys(env).filter((k) => typeof env[k] === "string").sort();
}

function feedLog(env) {
  return env.SUPPORTERS.get(env.SUPPORTERS.idFromName("feed-dispatch"));
}

async function dispatchFeeds(env) {
  const [name, token] = ghToken(env);
  const last = { at: new Date().toISOString(), token: name, runs: {} };
  if (!token) {
    console.log("feed dispatch: no GitHub token secret on this Worker");
  } else {
    for (const wf of DISPATCH) {
      const r = await fetch(`https://api.github.com/repos/arkndjl/website/actions/workflows/${wf}/dispatches`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "application/vnd.github+json",
          "User-Agent": "arkndjl-site-cron",
          "X-GitHub-Api-Version": "2022-11-28",
        },
        body: JSON.stringify({ ref: "main" }),
      });
      last.runs[wf] = r.status;
      console.log(`feed dispatch ${wf}: ${r.status}`);
    }
  }
  try { await feedLog(env).note(last); } catch (e) { console.log("feed dispatch: could not keep the last result", e); }
}

async function feeds(env) {
  let last = null;
  try { last = (await feedLog(env).note()) || null; } catch { last = null; }
  return json({ token: ghToken(env)[0], names: TOKEN_NAMES, bindings: textBindings(env), last }, 200, { "cache-control": "no-store" });
}

// /api/photo/<path>: an On3 recruit photo (on3static.com/<path>) served from this site, so the GFX cards can draw it on a
// canvas and still save it (On3's CDN sends CORS headers only on some cached copies). Only On3's resized upload paths.
const ON3_PHOTO = /^cdn-cgi\/image\/[a-z0-9=,.]{1,120}\/uploads\/assets\/\d{1,6}\/\d{1,6}\/\d{1,9}\.(png|jpe?g|webp)$/i;

async function photo(url, request) {
  const path = url.pathname.slice("/api/photo/".length);
  if (request.method !== "GET" || !ON3_PHOTO.test(path)) return new Response("not found", { status: 404 });
  const r = await fetch(`https://on3static.com/${path}`, {
    headers: { Accept: request.headers.get("accept") || "image/*" },
    cf: { cacheEverything: true, cacheTtl: 7 * 86400 },
  });
  const type = r.headers.get("content-type") || "";
  if (!r.ok || !type.startsWith("image/")) return new Response("not found", { status: 404 });
  return new Response(r.body, {
    headers: { "content-type": type, "cache-control": "public, max-age=604800", "access-control-allow-origin": "*", vary: "Accept" },
  });
}

// Private tab fragments (privtab.html; Noah, Nov 30: 1NT road to pro): /priv/* only with Noah's key in ?k=, checked against the
// rating key's SHA-256 (FIT_KEY_SHA); anyone else gets the 404 page. Never cached by a shared cache.
async function priv(url, request, env) {
  const k = url.searchParams.get("k") || "";
  let ok = false;
  if (k) {
    const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(k));
    ok = [...new Uint8Array(buf)].map((x) => x.toString(16).padStart(2, "0")).join("") === FIT_KEY_SHA;
  }
  if (!ok || request.method !== "GET") {
    const nf = await env.ASSETS.fetch(new Request(new URL("/404.html", url.origin)));
    return new Response(nf.body, { status: 404, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" } });
  }
  const r = await env.ASSETS.fetch(new Request(new URL(url.pathname, url.origin)));
  const out = new Response(r.body, r);
  out.headers.set("Cache-Control", "private, no-store");
  out.headers.set("X-Robots-Tag", "noindex");
  return out;
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(dispatchFeeds(env));
  },
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname.startsWith("/priv/")) return priv(url, request, env);
    if (url.pathname.replace(/\/+$/, "") === "/api/kofi") return kofi(request, env);
    if (url.pathname.replace(/\/+$/, "") === "/api/supporters") {
      return json(await supporters(request, env), 200, { "cache-control": "public, max-age=60" });
    }
    if (url.pathname.startsWith("/api/photo/")) return photo(url, request);
    if (url.pathname.replace(/\/+$/, "") === "/api/feeds" && request.method === "GET") return feeds(env);
    if (url.pathname.replace(/\/+$/, "") === "/api/posts" || url.pathname.startsWith("/api/posts/")) return posts(url, request, env);
    if (url.pathname.replace(/\/+$/, "") === "/api/fits") return fits(url, request, env);
    if (url.pathname.replace(/\/+$/, "") === "/api/views" || url.pathname.startsWith("/api/views/")) return views(url, request, env);
    if (!url.pathname.startsWith("/api/plays")) return env.ASSETS.fetch(request);
    const stub = env.PLAYS.get(env.PLAYS.idFromName("stclaire"));
    const rest = url.pathname.slice("/api/plays".length).replace(/^\/+|\/+$/g, "");

    if (request.method === "GET" && !rest) {
      const counts = await stub.all();
      return json(counts, 200, { "cache-control": "public, max-age=15" });
    }
    if (request.method !== "POST") return json({ error: "method" }, 405, { allow: "GET, POST" });
    if (!SLUG.test(rest)) return json({ error: "slug" }, 400);

    // same-site only: the browser sends Origin on POST
    const origin = request.headers.get("origin");
    // "Origin: null" (sandboxed frames, some privacy modes) is not a URL: refuse it, do not throw a 500
    let originHost = "";
    try { originHost = origin ? new URL(origin).host : ""; } catch { originHost = ""; }
    if (origin && originHost !== url.host) return json({ error: "origin" }, 403);

    // the song must be a real file on the site
    const asset = await env.ASSETS.fetch(new Request(new URL(`/audio/${rest}.mp3`, url), { method: "HEAD" }));
    if (!asset.ok) return json({ error: "unknown song" }, 404);

    if (looksLikeBot(request.headers.get("user-agent"))) {
      return json({ slug: rest, plays: await stub.get(rest), counted: false });
    }
    const out = await stub.hit(rest, await visitorKey(request), Date.now());
    return json({ slug: rest, ...out });
  },
};

// /api/posts: article views and favorites (layouts/partials/poststats.html, assets/js/poststats.js).
//   GET  /api/posts                    -> {"introducing-xpm": {"v": 412, "f": 9}, ...}
//   POST /api/posts/<slug>/view        -> {"v", "f", "counted"}: one view per visitor (hashed IP + user agent, salted per
//                                         day) per article per day, at most 60 a visitor a day, bots and other origins skipped
//   POST /api/posts/<slug>/fav {id, on} -> {"v", "f", "on"}: id is the browser's own random id (local storage), so one
//                                         favorite per browser and taking it back works on any later day; per IP a day at
//                                         most 5 favorites of one article and 40 favorite clicks in all
// <slug> must be a page at /posts/<slug>/. scripts/post_stats.py reads the GET into data/post_stats.json for milestones.
const POST_ID = /^[a-f0-9]{16,32}$/;

async function ipDay(request) {
  const ip = request.headers.get("cf-connecting-ip") || "0";
  const day = new Date().toISOString().slice(0, 10);
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`fav|${day}|${ip}`));
  return [...new Uint8Array(buf).slice(0, 12)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function posts(url, request, env) {
  const stub = env.POSTS.get(env.POSTS.idFromName("posts"));
  const parts = url.pathname.slice("/api/posts".length).replace(/^\/+|\/+$/g, "").split("/");
  if (request.method === "GET" && !parts[0]) return json(await stub.all(), 200, { "cache-control": "public, max-age=30" });
  if (request.method !== "POST") return json({ error: "method" }, 405, { allow: "GET, POST" });
  const [slug, act] = parts;
  if (parts.length !== 2 || !SLUG.test(slug) || (act !== "view" && act !== "fav")) return json({ error: "path" }, 400);
  const origin = request.headers.get("origin");
  let originHost = "";
  try { originHost = origin ? new URL(origin).host : ""; } catch { originHost = ""; }
  if (!origin || originHost !== url.host) return json({ error: "origin" }, 403);
  const page = await env.ASSETS.fetch(new Request(new URL(`/posts/${slug}/`, url), { method: "HEAD" }));
  if (!page.ok) return json({ error: "unknown post" }, 404);
  const bot = looksLikeBot(request.headers.get("user-agent"));
  const now = Date.now();
  if (act === "view") {
    if (bot) return json({ ...(await stub.one(slug)), counted: false });
    return json(await stub.view(slug, await visitorKey(request), now));
  }
  let body = {};
  try { body = await request.json(); } catch { body = {}; }
  const id = String(body.id || "");
  if (!POST_ID.test(id) || bot) return json({ error: "id" }, 400);
  return json(await stub.fav(slug, id, body.on !== false, await ipDay(request), now));
}

// /api/fits: ratings of CATALOGUE outfits (layouts/shortcodes/arkndjlfits.html), the labels scripts/outfits_fit.py refits the
// colour weights on. Anyone can rate; Noah's votes carry the rating key (checked against its SHA-256 here, and by the page before it opens the private RATINGS view; the key itself is never
// in the repo, Noah opens /stclaire/catalogue/?rate=<key> once and the page keeps it) and are kept apart as who = "noah". A
// visitor is the browser's own random id (local storage): one vote an outfit, rating it again replaces it, and per IP a day at
// most 300 votes.
//   GET  /api/fits                         -> {"rows": [{"k", "v", "p", "s", "t", "n"}]}: k = the outfit's ids, v = 1 check / 0 X,
//                                             p = its seven rule scores, s = its score when rated, t = ms, n = 1 for Noah's
//   POST /api/fits {key | id, k, v, p, s}  -> {"n"}; v null takes a vote back
// Stars (Noah, Nov 29): the outfits he saves for *OUTFITS. Only his key can star; a star is also his check on that outfit
// (it replaces an X). GET adds "stars": [{"k", "t"}]; POST {key, k, star: true | false, p, s} stars or unstars.
const FIT_KEY_SHA = "cae24fd5e1fb1d9d23be3e0fee7f400a75bbbfb7f0e4029f4b922a84d58e3795";
const FIT_K = /^[A-Za-z0-9_-]{1,24}(,[A-Za-z0-9_-]{1,24}){2,9}$/;

async function fits(url, request, env) {
  const stub = env.POSTS.get(env.POSTS.idFromName("fits"));
  if (request.method === "GET") return json({ rows: await stub.fitRows(), stars: await stub.fitStars() }, 200, { "cache-control": "public, max-age=30", "access-control-allow-origin": "*" });
  if (request.method !== "POST") return json({ error: "method" }, 405, { allow: "GET, POST" });
  const origin = request.headers.get("origin");
  let originHost = "";
  try { originHost = origin ? new URL(origin).host : ""; } catch { originHost = ""; }
  if (!origin || originHost !== url.host) return json({ error: "origin" }, 403);
  let b = {};
  try { b = await request.json(); } catch { b = {}; }
  let who = "";
  if (b.key) {
    const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(String(b.key)));
    if ([...new Uint8Array(buf)].map((x) => x.toString(16).padStart(2, "0")).join("") !== FIT_KEY_SHA) return json({ error: "key" }, 403);
    who = "noah";
  } else {
    const id = String(b.id || "");
    if (!POST_ID.test(id) || looksLikeBot(request.headers.get("user-agent"))) return json({ error: "id" }, 400);
    who = id;
  }
  const k = String(b.k || "");
  if (!FIT_K.test(k)) return json({ error: "k" }, 400);
  if (b.star !== undefined) {
    if (who !== "noah") return json({ error: "key" }, 403);
    const p0 = Array.isArray(b.p) ? b.p.slice(0, 12).map((x) => Math.round(Math.max(0, Math.min(1, +x || 0)) * 1000) / 1000) : [];
    return json(await stub.fitStar(k, !!b.star, JSON.stringify(p0), Math.round(Math.max(0, Math.min(100, +b.s || 0)) * 10) / 10, Date.now()));
  }
  const v = b.v === null ? null : b.v ? 1 : 0;
  const p = Array.isArray(b.p) ? b.p.slice(0, 12).map((x) => Math.round(Math.max(0, Math.min(1, +x || 0)) * 1000) / 1000) : [];
  const sc = Math.round(Math.max(0, Math.min(100, +b.s || 0)) * 10) / 10;
  return json(await stub.fitVote(who, who === "noah" ? "" : await ipDay(request), k, v, JSON.stringify(p), sc, Date.now()));
}

// /api/views: page and item views outside the articles, kept in their own PostStats instance (idFromName "views") with the
// same rule as article views: one a visitor (hashed IP + user agent, salted per day) per key per day, at most 60 keys a visitor
// a day, bots and other origins skipped.
//   GET  /api/views               -> {"catalogue": {"v": 120}, "catalogue:W1-06": {"v": 9}, ...}
//   POST /api/views/<key>/view    -> {"v", "counted"}
// Keys: VIEW_KEYS names each page (the CATALOGUE page itself is "catalogue"); "<page>:<item>" counts one item on that page
// (a CATALOGUE piece opened to its store, by its id; "video:<YouTube id>" a play started in a site video player, assets/js/ytpix.js,
// which has no page of its own and so needs an item). A new page = a new entry in VIEW_KEYS.
const VIEW_KEYS = { catalogue: "/stclaire/catalogue/", video: "" };
const VIEW_ITEM = /^[A-Za-z0-9_-]{1,24}$/;

async function views(url, request, env) {
  const stub = env.POSTS.get(env.POSTS.idFromName("views"));
  const parts = url.pathname.slice("/api/views".length).replace(/^\/+|\/+$/g, "").split("/");
  if (request.method === "GET" && !parts[0]) {
    const out = {};
    for (const [k, c] of Object.entries(await stub.all())) out[k] = { v: c.v };
    return json(out, 200, { "cache-control": "public, max-age=30" });
  }
  if (request.method !== "POST") return json({ error: "method" }, 405, { allow: "GET, POST" });
  const [key, act] = parts;
  const [page, item, extra] = String(key || "").split(":");
  if (parts.length !== 2 || act !== "view" || extra !== undefined || !Object.hasOwn(VIEW_KEYS, page) || (!VIEW_KEYS[page] && item === undefined) || (item !== undefined && !VIEW_ITEM.test(item))) {
    return json({ error: "path" }, 400);
  }
  const origin = request.headers.get("origin");
  let originHost = "";
  try { originHost = origin ? new URL(origin).host : ""; } catch { originHost = ""; }
  if (!origin || originHost !== url.host) return json({ error: "origin" }, 403);
  if (looksLikeBot(request.headers.get("user-agent"))) return json({ v: (await stub.one(key)).v, counted: false });
  const r = await stub.view(key, await visitorKey(request), Date.now());
  return json({ v: r.v, counted: r.counted });
}

export class PostStats extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.sql.exec(`CREATE TABLE IF NOT EXISTS views (slug TEXT PRIMARY KEY, n INTEGER NOT NULL DEFAULT 0)`);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS seen (who TEXT NOT NULL, slug TEXT NOT NULL, t INTEGER NOT NULL, PRIMARY KEY (who, slug))`);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS favs (id TEXT NOT NULL, slug TEXT NOT NULL, t INTEGER NOT NULL, PRIMARY KEY (id, slug))`);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS clicks (ip TEXT NOT NULL, slug TEXT NOT NULL, add_ INTEGER NOT NULL, t INTEGER NOT NULL)`);
    this.sql.exec(`CREATE INDEX IF NOT EXISTS clicks_ip ON clicks (ip)`);
    this.sql.exec(`CREATE INDEX IF NOT EXISTS favs_slug ON favs (slug)`);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS fits (who TEXT NOT NULL, k TEXT NOT NULL, v INTEGER NOT NULL, p TEXT NOT NULL, s REAL NOT NULL, t INTEGER NOT NULL, PRIMARY KEY (who, k))`);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS fitclicks (ip TEXT NOT NULL, t INTEGER NOT NULL)`);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS fitstars (k TEXT PRIMARY KEY, t INTEGER NOT NULL)`);
  }

  // outfit ratings (/api/fits), kept in their own instance (idFromName "fits"); visitor ids are never sent back out
  fitRows() {
    return this.sql.exec(`SELECT who, k, v, p, s, t FROM fits ORDER BY t`).toArray()
      .map((r) => ({ k: r.k, v: r.v, p: JSON.parse(r.p), s: r.s, t: r.t, n: r.who === "noah" ? 1 : 0 }));
  }

  fitVote(who, ip, k, v, p, s, now) {
    if (ip) {
      this.sql.exec(`DELETE FROM fitclicks WHERE t < ?`, now - 26 * 3600 * 1000);
      if (this.sql.exec(`SELECT COUNT(*) AS c FROM fitclicks WHERE ip = ?`, ip).toArray()[0].c >= 300) return { n: this.fitCount(), limited: true };
      this.sql.exec(`INSERT INTO fitclicks (ip, t) VALUES (?, ?)`, ip, now);
    }
    if (v === null) this.sql.exec(`DELETE FROM fits WHERE who = ? AND k = ?`, who, k);
    else this.sql.exec(`INSERT INTO fits (who, k, v, p, s, t) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(who, k) DO UPDATE SET v = excluded.v, p = excluded.p, s = excluded.s, t = excluded.t`, who, k, v, p, s, now);
    return { n: this.fitCount() };
  }

  fitStars() { return this.sql.exec(`SELECT k, t FROM fitstars ORDER BY t DESC`).toArray().map((r) => ({ k: r.k, t: r.t })); }

  fitStar(k, on, p, s, now) {
    if (!on) { this.sql.exec(`DELETE FROM fitstars WHERE k = ?`, k); return { star: false }; }
    this.sql.exec(`INSERT INTO fitstars (k, t) VALUES (?, ?) ON CONFLICT(k) DO NOTHING`, k, now);
    this.sql.exec(`INSERT INTO fits (who, k, v, p, s, t) VALUES ('noah', ?, 1, ?, ?, ?) ON CONFLICT(who, k) DO UPDATE SET v = 1, p = excluded.p, s = excluded.s, t = excluded.t`, k, p, s, now);
    return { star: true };
  }

  fitCount() { return this.sql.exec(`SELECT COUNT(*) AS c FROM fits`).toArray()[0].c; }

  all() {
    const out = {};
    for (const r of this.sql.exec(`SELECT slug, n FROM views`)) out[r.slug] = { v: r.n, f: 0 };
    for (const r of this.sql.exec(`SELECT slug, COUNT(*) AS c FROM favs GROUP BY slug`)) (out[r.slug] ||= { v: 0, f: 0 }).f = r.c;
    return out;
  }

  one(slug) {
    const v = this.sql.exec(`SELECT n FROM views WHERE slug = ?`, slug).toArray()[0];
    const f = this.sql.exec(`SELECT COUNT(*) AS c FROM favs WHERE slug = ?`, slug).toArray()[0];
    return { v: v ? v.n : 0, f: f ? f.c : 0 };
  }

  view(slug, who, now) {
    // the visitor key changes at midnight UTC, so a day's rows are all that is kept
    this.sql.exec(`DELETE FROM seen WHERE t < ?`, now - 26 * 3600 * 1000);
    const mine = this.sql.exec(`SELECT slug FROM seen WHERE who = ?`, who).toArray();
    if (mine.some((r) => r.slug === slug) || mine.length >= 60) return { ...this.one(slug), counted: false };
    this.sql.exec(`INSERT INTO seen (who, slug, t) VALUES (?, ?, ?)`, who, slug, now);
    this.sql.exec(`INSERT INTO views (slug, n) VALUES (?, 1) ON CONFLICT(slug) DO UPDATE SET n = n + 1`, slug);
    return { ...this.one(slug), counted: true };
  }

  fav(slug, id, on, ip, now) {
    this.sql.exec(`DELETE FROM clicks WHERE t < ?`, now - 26 * 3600 * 1000);
    const has = this.sql.exec(`SELECT 1 FROM favs WHERE id = ? AND slug = ?`, id, slug).toArray().length > 0;
    if (has === on) return { ...this.one(slug), on };
    const c = this.sql.exec(`SELECT slug, add_ FROM clicks WHERE ip = ?`, ip).toArray();
    if (on && (c.length >= 40 || c.filter((r) => r.slug === slug && r.add_).length >= 5)) return { ...this.one(slug), on: false, limited: true };
    if (!on && c.length >= 40) return { ...this.one(slug), on: true, limited: true };
    this.sql.exec(`INSERT INTO clicks (ip, slug, add_, t) VALUES (?, ?, ?, ?)`, ip, slug, on ? 1 : 0, now);
    if (on) this.sql.exec(`INSERT INTO favs (id, slug, t) VALUES (?, ?, ?)`, id, slug, now);
    else this.sql.exec(`DELETE FROM favs WHERE id = ? AND slug = ?`, id, slug);
    return { ...this.one(slug), on };
  }
}

// Ko-fi webhook (Ko-fi Settings > API > Webhook URL = https://arkndjl.net/api/kofi). Ko-fi posts form data
// with one field, data = JSON {verification_token, message_id, kofi_transaction_id, from_name, amount, currency,
// is_public, type, timestamp}. Checked against the KOFI_TOKEN worker secret. Every payment is stored.
// /api/supporters = {donors, gifts}: donations and memberships only (no shop orders or commissions), top 10 donors by
// total and top 10 single donations. A payment marked private (is_public false) is listed with no name (n = "").
// Ko-fi's "Send Single Donation Test" posts from "Jo Example"; it is stored but never listed.
// Past payments from Ko-fi's CSV export: static/data/kofi-past.json (scripts/kofi_past.py), merged by transaction id.
const KOFI_SKIP = new Set(["shop order", "commission"]);

async function supporters(request, env) {
  let rows = await env.SUPPORTERS.get(env.SUPPORTERS.idFromName("kofi")).rows();
  try {
    const r = await env.ASSETS.fetch(new Request(new URL("/data/kofi-past.json", request.url)));
    if (r.ok) {
      const seen = new Set(rows.map((x) => x.id));
      rows = rows.concat(((await r.json()).rows || []).filter((x) => x && !seen.has(String(x.id))));
    }
  } catch {}
  rows = rows.filter((x) => Number(x.amount) > 0 && !KOFI_SKIP.has(String(x.type || "").toLowerCase())
    && String(x.name || "").trim().toLowerCase() !== "jo example");
  const nm = (x) => (x.pub ? String(x.name || "").trim() : "");
  const by = new Map();
  for (const x of rows) {
    const n = nm(x), cur = x.currency || "USD";
    // private donors are not merged with each other: each name stays its own row, shown with no name
    const k = (n ? "p:" + n.toLowerCase() : "x:" + String(x.name || x.id).toLowerCase()) + "|" + cur;
    const o = by.get(k) || { n, a: 0, c: cur, k: 0, t: 0 };
    o.a += Number(x.amount); o.k += 1; o.t = Math.max(o.t, x.t || 0);
    by.set(k, o);
  }
  const r2 = (v) => Math.round(v * 100) / 100;
  const donors = [...by.values()].sort((a, b) => b.a - a.a || a.t - b.t).slice(0, 10).map((o) => ({ ...o, a: r2(o.a) }));
  const gifts = rows.slice().sort((a, b) => b.amount - a.amount || a.t - b.t).slice(0, 10)
    .map((x) => ({ n: nm(x), a: r2(Number(x.amount)), c: x.currency || "USD", t: x.t || 0 }));
  return { donors, gifts };
}

async function kofi(request, env) {
  if (request.method !== "POST") return json({ error: "method" }, 405, { allow: "POST" });
  if (!env.KOFI_TOKEN) return json({ error: "not set up" }, 503);
  let d;
  try { d = JSON.parse((await request.formData()).get("data") || ""); } catch { return json({ error: "bad data" }, 400); }
  if (!d || d.verification_token !== env.KOFI_TOKEN) return json({ error: "token" }, 403);
  const amount = Number(d.amount);
  if (!d.message_id || !Number.isFinite(amount)) return json({ error: "bad data" }, 400);
  await env.SUPPORTERS.get(env.SUPPORTERS.idFromName("kofi")).add({
    id: String(d.kofi_transaction_id || d.message_id).slice(0, 80),
    name: String(d.from_name || "").trim().slice(0, 40),
    amount, currency: String(d.currency || "USD").slice(0, 8),
    pub: d.is_public === true || d.is_public === "true" ? 1 : 0,
    t: Date.parse(d.timestamp) || Date.now(),
    type: String(d.type || "").slice(0, 20),
  });
  return json({ ok: true });
}

export class Supporters extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.sql.exec(`CREATE TABLE IF NOT EXISTS tips (id TEXT PRIMARY KEY, name TEXT, amount REAL, currency TEXT, pub INTEGER, t INTEGER)`);
    const cols = this.sql.exec(`PRAGMA table_info(tips)`).toArray().map((c) => c.name);
    if (!cols.includes("type")) this.sql.exec(`ALTER TABLE tips ADD COLUMN type TEXT`);
  }
  add(r) {
    this.sql.exec(`INSERT OR IGNORE INTO tips (id, name, amount, currency, pub, t, type) VALUES (?, ?, ?, ?, ?, ?, ?)`, r.id, r.name, r.amount, r.currency, r.pub, r.t, r.type);
  }
  // the feed cron's last dispatch (its own instance, "feed-dispatch"; no tips there)
  async note(v) {
    if (v !== undefined) await this.ctx.storage.put("last", v);
    return await this.ctx.storage.get("last");
  }
  rows() {
    return this.sql.exec(`SELECT id, name, amount, currency, pub, t, type FROM tips`).toArray();
  }
}

export class PlayCounter extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.sql.exec(`CREATE TABLE IF NOT EXISTS plays (slug TEXT PRIMARY KEY, n INTEGER NOT NULL DEFAULT 0)`);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS hits (who TEXT NOT NULL, slug TEXT NOT NULL, t INTEGER NOT NULL)`);
    this.sql.exec(`CREATE INDEX IF NOT EXISTS hits_who_t ON hits (who, t)`);
  }

  all() {
    const out = {};
    for (const r of this.sql.exec(`SELECT slug, n FROM plays ORDER BY slug`)) out[r.slug] = r.n;
    return out;
  }

  get(slug) {
    const r = this.sql.exec(`SELECT n FROM plays WHERE slug = ?`, slug).toArray()[0];
    return r ? r.n : 0;
  }

  hit(slug, who, now) {
    this.sql.exec(`DELETE FROM hits WHERE t < ?`, now - 60 * 60 * 1000);
    const recent = this.sql.exec(`SELECT slug, t FROM hits WHERE who = ?`, who).toArray();
    const dup = recent.some((r) => r.slug === slug && r.t > now - SAME_SONG_MS);
    if (dup || recent.length >= HOURLY_CAP) return { plays: this.get(slug), counted: false };
    this.sql.exec(`INSERT INTO hits (who, slug, t) VALUES (?, ?, ?)`, who, slug, now);
    this.sql.exec(`INSERT INTO plays (slug, n) VALUES (?, 1) ON CONFLICT(slug) DO UPDATE SET n = n + 1`, slug);
    return { plays: this.get(slug), counted: true };
  }
}

// The hosted version of the routes that fde.py serves locally. The Worker in
// worker.mjs calls handle(), and tests/cloudflare.test.mjs tests it with an
// in-memory database.
//
// Your progress lives in a D1 database, in one table that holds the same four
// files fde.py keeps in progress/: state.json, plan.json, progress.json, and
// journal.md. The dashboard reads and writes them at the same URLs it uses
// locally, so it works the same way on both.

export const FILES = {
  "state.json": "application/json",
  "plan.json": "application/json",
  "progress.json": "application/json",
  "journal.md": "text/markdown; charset=utf-8",
};
// D1 stores at most 2 MB in one row, so the limit is lower than fde.py's 5 MB.
export const STATE_MAX_BYTES = 1900000;
export const PROGRESS_MAX_BYTES = 1900000;
export const JOURNAL_MAX_CHARS = 2000;
const LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]"];

// ---------------------------------------------------------------- responses

export function json(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
  });
}
export function error(status, message) {
  return new Response(message + "\n", {
    status,
    headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
  });
}
function noContent() {
  return new Response(null, { status: 204, headers: { "Cache-Control": "no-store" } });
}

// ---------------------------------------------------------------- storage

const ready = new WeakSet();
// Creates the table on first use, so a new database needs no setup step.
async function db(env) {
  if (!env.DB) throw new Error("No D1 database is bound as DB.");
  if (!ready.has(env.DB)) {
    await env.DB.prepare(
      "CREATE TABLE IF NOT EXISTS files (name TEXT PRIMARY KEY, body TEXT NOT NULL, updated REAL NOT NULL DEFAULT 0)"
    ).run();
    ready.add(env.DB);
  }
  return env.DB;
}
async function readFile(env, name) {
  return (await db(env)).prepare("SELECT body, updated FROM files WHERE name = ?").bind(name).first();
}
async function writeFile(env, name, body, updated = 0) {
  await (await db(env)).prepare(
    "INSERT INTO files (name, body, updated) VALUES (?, ?, ?) " +
      "ON CONFLICT(name) DO UPDATE SET body = excluded.body, updated = excluded.updated"
  ).bind(name, body, updated).run();
}

// ---------------------------------------------------------------- sign-in

function b64url(s) {
  const bin = atob(s.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((s.length + 3) % 4));
  return Uint8Array.from(bin, (c) => c.charCodeAt(0));
}
function teamUrl(env) {
  const t = String(env.ACCESS_TEAM_DOMAIN || "").trim().replace(/\/+$/, "");
  return t && !/^https?:\/\//.test(t) ? "https://" + t : t;
}
let certCache = { url: null, keys: null, at: 0 };
async function accessKeys(env, fetcher) {
  const url = teamUrl(env) + "/cdn-cgi/access/certs";
  if (certCache.url === url && Date.now() - certCache.at < 3600000) return certCache.keys;
  const r = await fetcher(url);
  if (!r.ok) throw new Error("certs " + r.status);
  const keys = (await r.json()).keys || [];
  certCache = { url, keys, at: Date.now() };
  return keys;
}
export function clearCertCache() {
  certCache = { url: null, keys: null, at: 0 };
}

// Checks the token Cloudflare Access adds to every request it lets through.
// Access already blocks anyone who isn't signed in, but checking the token here
// also covers addresses Access doesn't cover, such as a workers.dev address
// you forgot to protect, or a preview URL.
export async function verifyAccess(request, env, fetcher = fetch) {
  const token = request.headers.get("Cf-Access-Jwt-Assertion");
  if (!token) return false;
  try {
    const [h, p, s] = token.split(".");
    const header = JSON.parse(new TextDecoder().decode(b64url(h)));
    const claims = JSON.parse(new TextDecoder().decode(b64url(p)));
    if (header.alg !== "RS256") return false;
    const jwk = (await accessKeys(env, fetcher)).find((k) => k.kid === header.kid);
    if (!jwk) return false;
    const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
    const valid = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, b64url(s), new TextEncoder().encode(h + "." + p));
    const aud = [].concat(claims.aud || []);
    const now = Date.now() / 1000;
    return valid && aud.includes(env.ACCESS_AUD) && claims.iss === teamUrl(env) &&
      typeof claims.exp === "number" && claims.exp > now && !(claims.nbf > now + 60);
  } catch (e) {
    return false;
  }
}

// Runs before every route. It refuses anyone Access didn't sign in, and any
// write that another site's page could have sent.
export async function guard(request, env, fetcher = fetch) {
  const url = new URL(request.url);
  const local = LOCAL_HOSTS.includes(url.hostname);
  // wrangler dev runs without Access. ALLOW_LOCAL_DEV only works on a
  // local address, so setting it by mistake in production opens nothing.
  if (!(local && env.ALLOW_LOCAL_DEV === "1")) {
    if (!env.ACCESS_TEAM_DOMAIN || !env.ACCESS_AUD) {
      return error(503, "Set ACCESS_TEAM_DOMAIN and ACCESS_AUD for this Worker. See docs/HOSTING.md.");
    }
    if (!(await verifyAccess(request, env, fetcher))) return error(403, "Sign in through Cloudflare Access");
  }
  if (request.method === "POST") {
    const origin = request.headers.get("Origin");
    if (origin !== null && origin !== url.origin) return error(403, "Writes are accepted only from the dashboard");
    const type = (request.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase();
    if (type !== "application/json") return error(415, "Send JSON");
  }
  return null;
}

// Reads a JSON body of at most max bytes, or returns an error response.
async function readJson(request, max) {
  const length = Number(request.headers.get("Content-Length") || 0);
  if (length > max) return { response: error(413, "Too large") };
  const text = await request.text();
  if (text.length > max) return { response: error(413, "Too large") };
  try {
    return { body: JSON.parse(text) };
  } catch (e) {
    return { body: undefined };
  }
}
function isObject(x) {
  return x !== null && typeof x === "object" && !Array.isArray(x);
}

// ---------------------------------------------------------------- routes

// GET /progress/<name>: one of the four files, or 404 when it doesn't exist yet.
export async function getFile(env, name) {
  if (!Object.prototype.hasOwnProperty.call(FILES, name)) return error(404, "Not found");
  const row = await readFile(env, name);
  if (!row) return error(404, "Not found");
  return new Response(row.body, { headers: { "Content-Type": FILES[name], "Cache-Control": "no-store" } });
}

// POST /api/state: your browser progress. A copy older than the saved one is
// refused with 409, so a stale window can't overwrite newer work. The check
// and the write are one statement, so two windows can't both win.
export async function saveState(request, env) {
  const { body, response } = await readJson(request, STATE_MAX_BYTES);
  if (response) return response;
  if (!isObject(body)) return error(400, "Invalid state");
  const incoming = Number(body.updated) || 0;
  const result = await (await db(env)).prepare(
    "INSERT INTO files (name, body, updated) VALUES ('state.json', ?, ?) " +
      "ON CONFLICT(name) DO UPDATE SET body = excluded.body, updated = excluded.updated " +
      "WHERE excluded.updated >= files.updated"
  ).bind(JSON.stringify(body), incoming).run();
  if (!result.meta || !result.meta.changes) return error(409, "A newer copy is already saved");
  return noContent();
}

function isoDate(s) {
  if (typeof s !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(s)) throw new Error("date");
  const d = new Date(s + "T00:00:00Z");
  if (isNaN(d) || d.toISOString().slice(0, 10) !== s) throw new Error("date");
  return s;
}

// POST /api/plan: your study plan, checked the same way fde.py checks it.
export async function savePlan(request, env) {
  const { body, response } = await readJson(request, 10000);
  if (response) return response;
  let plan;
  try {
    if (!isObject(body)) throw new Error("plan");
    const hours = Number(body.hours);
    const weeks = Math.trunc(Number(body.weeks === undefined ? 3 : body.weeks));
    if (!Array.isArray(body.study_days) || !isFinite(hours) || !isFinite(weeks)) throw new Error("plan");
    plan = {
      name: String(body.name === undefined ? "" : body.name).slice(0, 80),
      start: isoDate(body.start),
      deadline: isoDate(body.deadline),
      study_days: body.study_days.slice(0, 7).map(Boolean),
      hours: Math.max(0.5, Math.min(16, hours)),
      weeks,
      time: String(body.time === undefined ? "" : body.time).slice(0, 20),
    };
    if (plan.study_days.length !== 7 || !plan.study_days.some(Boolean)) throw new Error("study_days");
    if (!plan.name.trim()) throw new Error("name");
  } catch (e) {
    return error(400, "Invalid plan");
  }
  await writeFile(env, "plan.json", JSON.stringify(plan, null, 2));
  // fde.py also records the start date with your test results.
  const row = await readFile(env, "progress.json");
  const progress = row ? JSON.parse(row.body) : { start_date: null, labs: {}, history: [] };
  progress.start_date = plan.start;
  await writeFile(env, "progress.json", JSON.stringify(progress, null, 2));
  return noContent();
}

// POST /api/progress: your lab test results, sent by python3 fde.py sync. The
// start date stays the one from your plan, if you've saved one.
export async function saveProgress(request, env) {
  const { body, response } = await readJson(request, PROGRESS_MAX_BYTES);
  if (response) return response;
  if (!isObject(body) || !isObject(body.labs || {})) return error(400, "Invalid progress");
  const planRow = await readFile(env, "plan.json");
  if (planRow) body.start_date = JSON.parse(planRow.body).start;
  body.history = Array.isArray(body.history) ? body.history.slice(-1000) : [];
  await writeFile(env, "progress.json", JSON.stringify(body, null, 2));
  return noContent();
}

// The journal format fde.py writes: a "# Learning journal" title, a heading per
// date, and one "- HH:MM text" line per entry.
export function journalText(text) {
  return String(text).split(/\s+/).filter(Boolean).join(" ").slice(0, JOURNAL_MAX_CHARS);
}
export function appendJournal(existing, text, date, time, day) {
  const headings = existing.split("\n").filter((l) => l.startsWith("## "));
  let out = existing ? "" : "# Learning journal\n\n";
  if (!(headings.length && headings[headings.length - 1].startsWith("## " + date))) {
    out += "## " + date + (day ? " (program day " + day + ")" : "") + "\n\n";
    if (existing) out = "\n" + out;
  }
  out += "- " + time + " " + text + "\n";
  if (existing && !existing.endsWith("\n")) out = "\n" + out;
  return existing + out;
}

// POST /api/journal: adds an entry. The server runs on UTC, so the dashboard
// sends your local date, time, and program day with the entry.
export async function addJournal(request, env) {
  const { body, response } = await readJson(request, 4 * JOURNAL_MAX_CHARS + 200);
  if (response) return response;
  const text = isObject(body) && typeof body.text === "string" ? journalText(body.text) : "";
  if (!text) return error(400, "Write something first");
  const now = new Date().toISOString();
  let date = now.slice(0, 10), time = now.slice(11, 16), day = null;
  try { date = isoDate(body.date); } catch (e) { /* Keeps the UTC date. */ }
  if (typeof body.time === "string" && /^([01]\d|2[0-3]):[0-5]\d$/.test(body.time)) time = body.time;
  if (Number.isInteger(body.day) && body.day > 0 && body.day < 1000) day = body.day;
  // Writes only if nobody else added an entry since this read, and tries again
  // if someone did, so two entries sent together both land.
  const d = await db(env);
  for (let attempt = 0; attempt < 5; attempt++) {
    const row = await readFile(env, "journal.md");
    const version = row ? row.updated : 0;
    const next = appendJournal(row ? row.body : "", text, date, time, day);
    const result = row
      ? await d.prepare("UPDATE files SET body = ?, updated = ? WHERE name = 'journal.md' AND updated = ?")
          .bind(next, version + 1, version).run()
      : await d.prepare("INSERT INTO files (name, body, updated) VALUES ('journal.md', ?, 1) ON CONFLICT(name) DO NOTHING")
          .bind(next).run();
    if (result.meta && result.meta.changes) return noContent();
  }
  return error(503, "The journal is busy. Try again.");
}

// GET /api/status: the deployed version, so an open dashboard notices a new
// deployment. Cloudflare gives each deployment an id through the version
// metadata binding in wrangler.jsonc.
export function status(env) {
  const meta = env.CF_VERSION_METADATA;
  return json({ watching: false, hosted: true, version: (meta && meta.id) || null });
}

// Routes every request the Worker receives. Cloudflare serves the dashboard
// and curriculum files itself; the Worker sees only /api/*, /progress/*, and
// paths with no file, such as /.
export async function handle(request, env, fetcher = fetch) {
  const url = new URL(request.url);
  if (url.pathname === "/") return Response.redirect(url.origin + "/dashboard/", 302);
  const isApi = url.pathname.startsWith("/api/"), isFile = url.pathname.startsWith("/progress/");
  if (!isApi && !isFile) return error(404, "Not found");
  const refused = await guard(request, env, fetcher);
  if (refused) return refused;
  try {
    if (isFile) {
      if (request.method !== "GET" && request.method !== "HEAD") return error(405, "Method not allowed");
      return await getFile(env, decodeURIComponent(url.pathname.slice("/progress/".length)));
    }
    const route = request.method + " " + url.pathname;
    switch (route) {
      case "GET /api/status": return status(env);
      case "POST /api/state": return await saveState(request, env);
      case "POST /api/plan": return await savePlan(request, env);
      case "POST /api/journal": return await addJournal(request, env);
      case "POST /api/progress": return await saveProgress(request, env);
    }
    return error(404, "Not found");
  } catch (e) {
    console.error(e);
    return error(500, "Something went wrong. Try again.");
  }
}

// Tests the hosted Worker in cloudflare/api.mjs. An in-memory SQLite database
// stands in for D1, and a local key pair stands in for Cloudflare Access.
//
// Usage: node --test tests/cloudflare.test.mjs
import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { handle, appendJournal, clearCertCache, STATE_MAX_BYTES } from "../cloudflare/api.mjs";

const SITE = "https://fde.example.workers.dev";
const TEAM = "https://team.cloudflareaccess.com";
const AUD = "test-aud";

// The parts of the D1 API the Worker uses.
function fakeD1() {
  const sqlite = new DatabaseSync(":memory:");
  return {
    sqlite,
    prepare(sql) {
      let args = [];
      const stmt = {
        bind(...a) { args = a; return stmt; },
        async first() { return sqlite.prepare(sql).get(...args) || null; },
        async run() { const r = sqlite.prepare(sql).run(...args); return { meta: { changes: r.changes } }; },
      };
      return stmt;
    },
  };
}

const keys = await crypto.subtle.generateKey(
  { name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" },
  true, ["sign", "verify"]);
const publicJwk = { ...(await crypto.subtle.exportKey("jwk", keys.publicKey)), kid: "k1" };
const certs = async (url) => {
  assert.equal(url, TEAM + "/cdn-cgi/access/certs");
  return new Response(JSON.stringify({ keys: [publicJwk] }));
};
const enc = (o) => Buffer.from(JSON.stringify(o)).toString("base64url");
async function token(claims = {}, key = keys.privateKey) {
  const body = enc({ alg: "RS256", kid: "k1" }) + "." +
    enc({ aud: [AUD], iss: TEAM, exp: Date.now() / 1000 + 600, email: "me@example.com", ...claims });
  const sig = await crypto.subtle.sign("RSASSA-PKCS1-v1_5", key, new TextEncoder().encode(body));
  return body + "." + Buffer.from(sig).toString("base64url");
}

let env;
beforeEach(() => {
  clearCertCache();
  env = { DB: fakeD1(), ACCESS_TEAM_DOMAIN: "team.cloudflareaccess.com", ACCESS_AUD: AUD, CF_VERSION_METADATA: { id: "v-123" } };
});

async function call(path, { method = "GET", body, headers = {}, auth = true, site = SITE, as = {} } = {}) {
  const h = { ...headers };
  if (auth) h["Cf-Access-Jwt-Assertion"] = await token(as);
  if (body !== undefined) {
    h["Content-Type"] = h["Content-Type"] || "application/json";
    h.Origin = h.Origin || site;
  }
  const init = { method, headers: h };
  if (body !== undefined) init.body = typeof body === "string" ? body : JSON.stringify(body);
  return handle(new Request(site + path, init), env, certs);
}
const PLAN = { name: "Ada", start: "2026-12-14", deadline: "2027-01-08", study_days: [0, 1, 1, 1, 1, 1, 0], hours: 6, weeks: 4, time: "morning" };

test("refuses requests without a valid Access token", async () => {
  assert.equal((await call("/api/status", { auth: false })).status, 403);
  const forged = await crypto.subtle.generateKey(
    { name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign"]);
  for (const t of [await token({}, forged.privateKey), await token({ aud: ["other"] }), await token({ exp: Date.now() / 1000 - 5 }),
                   await token({ iss: "https://evil.cloudflareaccess.com" }), "not.a.token"]) {
    const r = await handle(new Request(SITE + "/progress/state.json", { headers: { "Cf-Access-Jwt-Assertion": t } }), env, certs);
    assert.equal(r.status, 403);
  }
});

test("refuses everything until Access is configured", async () => {
  env.ACCESS_AUD = "";
  assert.equal((await call("/api/status")).status, 503);
});

test("skips Access only for local development on a local address", async () => {
  env.ALLOW_LOCAL_DEV = "1";
  const r = await call("/api/status", { auth: false, site: "http://localhost:8787" });
  assert.equal((await r.json()).user, "dev@localhost");
  assert.equal((await call("/api/status", { auth: false })).status, 403);
});

test("reports the deployed version", async () => {
  const r = await call("/api/status");
  assert.deepEqual(await r.json(), { watching: false, hosted: true, user: "me@example.com", version: "v-123" });
});

test("redirects the site root to the dashboard", async () => {
  const r = await call("/", { auth: false });
  assert.equal(r.status, 302);
  assert.equal(r.headers.get("Location"), SITE + "/dashboard/");
});

test("refuses writes from other sites and writes that aren't JSON", async () => {
  assert.equal((await call("/api/state", { method: "POST", body: { updated: 1 }, headers: { Origin: "https://evil.example" } })).status, 403);
  assert.equal((await call("/api/state", { method: "POST", body: "updated=1", headers: { "Content-Type": "application/x-www-form-urlencoded" } })).status, 415);
});

test("keeps the newer copy of browser progress", async () => {
  assert.equal((await call("/progress/state.json")).status, 404);
  assert.equal((await call("/api/state", { method: "POST", body: { updated: 200, steps: { a: true } } })).status, 204);
  assert.equal((await call("/api/state", { method: "POST", body: { updated: 100 } })).status, 409);
  assert.equal((await call("/api/state", { method: "POST", body: { updated: 300, steps: {} } })).status, 204);
  const saved = await (await call("/progress/state.json")).json();
  assert.equal(saved.updated, 300);
});

test("refuses state that isn't an object or is too large", async () => {
  assert.equal((await call("/api/state", { method: "POST", body: [1, 2] })).status, 400);
  assert.equal((await call("/api/state", { method: "POST", body: "{bad" })).status, 400);
  const big = { updated: 1, notes: { x: "a".repeat(STATE_MAX_BYTES) } };
  assert.equal((await call("/api/state", { method: "POST", body: big })).status, 413);
});

test("saves a valid plan and records its start date with the test results", async () => {
  assert.equal((await call("/api/plan", { method: "POST", body: { ...PLAN, hours: 40 } })).status, 204);
  const plan = await (await call("/progress/plan.json")).json();
  assert.equal(plan.hours, 16);
  assert.deepEqual(plan.study_days, [false, true, true, true, true, true, false]);
  assert.equal((await (await call("/progress/progress.json")).json()).start_date, "2026-12-14");
});

test("rejects an invalid plan", async () => {
  for (const change of [{ start: "2026-02-30" }, { study_days: [0, 0, 0, 0, 0, 0, 0] }, { study_days: [1, 1] }, { name: "  " }, { hours: "lots" }]) {
    assert.equal((await call("/api/plan", { method: "POST", body: { ...PLAN, ...change } })).status, 400, JSON.stringify(change));
  }
});

test("stores lab results from fde.py sync, keeping the plan's start date", async () => {
  await call("/api/plan", { method: "POST", body: PLAN });
  const results = { start_date: "2020-01-01", labs: { w1d1: { passed: 8, total: 8 } }, history: [{ ts: "2026-12-14T09:00:00" }] };
  assert.equal((await call("/api/progress", { method: "POST", body: results })).status, 204);
  const saved = await (await call("/progress/progress.json")).json();
  assert.equal(saved.start_date, "2026-12-14");
  assert.equal(saved.labs.w1d1.passed, 8);
  assert.equal((await call("/api/progress", { method: "POST", body: { labs: [] } })).status, 400);
});

test("adds journal entries with the browser's date, time, and day", async () => {
  assert.equal((await call("/api/journal", { method: "POST", body: { text: "  " } })).status, 400);
  await call("/api/journal", { method: "POST", body: { text: "First\nnote", date: "2026-12-14", time: "09:05", day: 1 } });
  await call("/api/journal", { method: "POST", body: { text: "Second", date: "2026-12-14", time: "10:00", day: 1 } });
  await call("/api/journal", { method: "POST", body: { text: "Third", date: "2026-12-15", time: "08:00" } });
  const r = await call("/progress/journal.md");
  assert.match(r.headers.get("Content-Type"), /text\/markdown/);
  assert.equal(await r.text(),
    "# Learning journal\n\n## 2026-12-14 (program day 1)\n\n- 09:05 First note\n- 10:00 Second\n\n## 2026-12-15\n\n- 08:00 Third\n");
});

test("writes the journal in the same format as fde.py", () => {
  assert.equal(appendJournal("# Learning journal\n\n## 2026-12-14\n\n- 09:00 a", "b", "2026-12-14", "10:00", null),
    "# Learning journal\n\n## 2026-12-14\n\n- 09:00 a\n- 10:00 b\n");
});

test("serves only the four progress files", async () => {
  assert.equal((await call("/progress/..%2Fwrangler.jsonc")).status, 404);
  assert.equal((await call("/progress/other.json")).status, 404);
  assert.equal((await call("/api/nothing")).status, 404);
});

const ADA = { email: "ada@example.com" }, GRACE = { email: "Grace@Example.com" };

test("gives each person their own profile", async () => {
  await call("/api/state", { method: "POST", body: { updated: 5, notes: { w1d1: "Ada's note" } }, as: ADA });
  await call("/api/plan", { method: "POST", body: PLAN, as: ADA });
  await call("/api/journal", { method: "POST", body: { text: "Ada's entry" }, as: ADA });
  for (const name of ["state.json", "plan.json", "progress.json", "journal.md"]) {
    assert.equal((await call("/progress/" + name, { as: GRACE })).status, 404, name);
    assert.equal((await call("/progress/" + name, { as: ADA })).status, 200, name);
  }
  // Grace's older copy is hers alone, so Ada's newer one doesn't block it.
  assert.equal((await call("/api/state", { method: "POST", body: { updated: 1 }, as: GRACE })).status, 204);
  assert.match(await (await call("/progress/state.json", { as: ADA })).text(), /Ada's note/);
  const status = await (await call("/api/status", { as: GRACE })).json();
  assert.equal(status.user, "grace@example.com");
});

test("matches email addresses without regard to case", async () => {
  await call("/api/journal", { method: "POST", body: { text: "hello" }, as: GRACE });
  assert.equal((await call("/progress/journal.md", { as: { email: "grace@example.COM" } })).status, 200);
});

test("links a service token to its owner's profile", async () => {
  env.SERVICE_TOKENS = JSON.stringify({ "abc.access": "Ada@example.com" });
  const cli = { email: undefined, common_name: "abc.access" };
  assert.equal((await call("/api/progress", { method: "POST", body: { labs: { w1d1: { passed: 3 } } }, as: cli })).status, 204);
  const saved = await (await call("/progress/progress.json", { as: ADA })).json();
  assert.equal(saved.labs.w1d1.passed, 3);
  // A token nobody linked to a profile gets nothing.
  assert.equal((await call("/api/status", { as: { email: undefined, common_name: "other.access" } })).status, 403);
  env.SERVICE_TOKENS = { "abc.access": "ada@example.com" };
  assert.equal((await call("/api/status", { as: cli })).status, 200);
});

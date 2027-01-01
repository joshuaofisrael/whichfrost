/**
 * Consent network/storage check for whichfrost.
 * Usage: node tests/consent-check.mjs <baseUrl> [us|eea]
 * Records third-party requests before interaction, after Reject, after withdraw,
 * after Accept, and with Sec-GPC: 1. Real geo-IP cannot be simulated.
 */
import { chromium } from "/tmp/wf-tools/node_modules/playwright/index.mjs";
import fs from "node:fs";

const base = (process.argv[2] || "http://127.0.0.1:8765").replace(/\/$/, "");
const profile = process.argv[3] === "eea" ? "eea" : "us";
const TRACK =
  /googletagmanager|google-analytics|pagead2|adsbygoogle|doubleclick|fundingchoices|googleadservices|googlesyndication|cloudflareinsights\.com\/beacon/i;

const locale = profile === "eea" ? "de-DE" : "en-US";
const tz = profile === "eea" ? "Europe/Berlin" : "America/New_York";

function collect(page) {
  const hits = [];
  const onReq = (req) => {
    const u = req.url();
    if (TRACK.test(u)) hits.push(u.split("?")[0]);
  };
  page.on("request", onReq);
  return {
    hits,
    stop: () => page.off("request", onReq),
    snapshot: async () => {
      const cookies = await page.context().cookies();
      const ls = await page.evaluate(() => {
        const out = {};
        try {
          for (let i = 0; i < localStorage.length; i++) {
            const k = localStorage.key(i);
            out[k] = localStorage.getItem(k);
          }
        } catch (e) {}
        return out;
      });
      return { cookies: cookies.map((c) => c.name + "=" + c.domain), localStorage: ls, track: [...hits] };
    },
  };
}

async function runCase(label, opts) {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({
    locale,
    timezoneId: tz,
    extraHTTPHeaders: opts.gpc ? { "Sec-GPC": "1" } : {},
  });
  if (opts.gpc) {
    await context.addInitScript(() => {
      Object.defineProperty(Navigator.prototype, "globalPrivacyControl", { get: () => true });
    });
  }
  const page = await context.newPage();
  const bag = collect(page);
  const path = opts.path || "/?utm_source=consent-test&email=demo@example.com";
  await page.goto(base + path, { waitUntil: "networkidle", timeout: 60000 });
  await page.waitForTimeout(1200);
  const before = await bag.snapshot();

  let afterReject = null;
  let afterWithdraw = null;
  let afterAccept = null;

  if (!opts.gpc) {
    bag.hits.length = 0;
    const deny = page.locator("#consent-deny");
    if (await deny.count()) {
      await deny.click();
      await page.waitForTimeout(1200);
    }
    afterReject = await bag.snapshot();

    bag.hits.length = 0;
    const settings = page.locator("#cookie-settings");
    if (await settings.count()) {
      await settings.click();
      await page.waitForTimeout(400);
      const deny2 = page.locator("#consent-deny");
      if (await deny2.count()) {
        await deny2.click();
        await page.waitForTimeout(800);
      }
    }
    afterWithdraw = await bag.snapshot();

    bag.hits.length = 0;
    if (await settings.count()) {
      await settings.click();
      await page.waitForTimeout(400);
    }
    const accept = page.locator("#consent-accept");
    if (await accept.count()) {
      await accept.click();
      await page.waitForTimeout(2000);
    }
    afterAccept = await bag.snapshot();
  }

  bag.stop();
  await browser.close();
  return { label, profile, locale, tz, gpc: !!opts.gpc, before, afterReject, afterWithdraw, afterAccept };
}

function okNoTrack(snap) {
  return !snap.track.some((u) => TRACK.test(u));
}

const results = [];
results.push(await runCase("fresh-then-reject-withdraw-accept", {}));
results.push(await runCase("gpc", { gpc: true }));

const summary = {
  base,
  profile,
  note: "Real geo-IP cannot be simulated; locale/timezone only.",
  cases: results.map((r) => ({
    label: r.label,
    before_ok: okNoTrack(r.before),
    before_track: r.before.track,
    before_ls: r.before.localStorage,
    afterReject_ok: r.afterReject ? okNoTrack(r.afterReject) : null,
    afterReject_track: r.afterReject?.track || null,
    afterWithdraw_ok: r.afterWithdraw ? okNoTrack(r.afterWithdraw) : null,
    afterAccept_has_analytics: r.afterAccept
      ? r.afterAccept.track.some((u) => /googletagmanager|google-analytics|cloudflareinsights/.test(u))
      : null,
    afterAccept_track: r.afterAccept?.track || null,
    afterAccept_ls: r.afterAccept?.localStorage || null,
    gpc_before_ok: r.gpc ? okNoTrack(r.before) : null,
    gpc_ls: r.gpc ? r.before.localStorage : null,
  })),
};

const out = "/tmp/wf-consent-" + profile + ".json";
fs.writeFileSync(out, JSON.stringify(summary, null, 2));
console.log(JSON.stringify(summary, null, 2));
const fail =
  !summary.cases[0].before_ok ||
  !summary.cases[0].afterReject_ok ||
  !summary.cases[0].afterWithdraw_ok ||
  !summary.cases[0].afterAccept_has_analytics ||
  !summary.cases[1].gpc_before_ok;
process.exit(fail ? 1 : 0);

/**
 * Legal pages presence + key wording checks for whichfrost local or live base.
 * Usage: node tests/legal-pages-check.mjs <baseUrl>
 */
import { chromium } from "/tmp/wf-tools/node_modules/playwright/index.mjs";

const base = (process.argv[2] || "http://127.0.0.1:8765").replace(/\/$/, "");
const pages = [
  "/privacy/",
  "/terms/",
  "/disclaimer/",
  "/copyright/",
  "/ad-disclosure/",
  "/methodology/",
  "/contact/",
  "/about/",
  "/image-policy/",
];

const must = {
  "/privacy/": ["Joshua Israel Ventures LLC", "Allow analytics", "Cookie settings", "LEGAL_HOLD_ADSENSE", "Global Privacy Control"],
  "/terms/": ["Joshua Israel Ventures LLC", "climate estimate", "Florida"],
  "/disclaimer/": ["probability estimates", "not a guarantee", "16 Nov 2026"],
  "/copyright/": ["U.S. government works", "USDA Plant Hardiness Zone Map", "Third-party frost-date websites"],
  "/ad-disclosure/": ["LEGAL_HOLD_ADSENSE", "do not load the Google AdSense script"],
  "/methodology/": ["Data timestamps", "Data rights", "1991 to 2020", "Retrieved 16 Nov 2026"],
  "/contact/": ["joshuaofisrael@gmail.com"],
  "/about/": ["Which Frost"],
  "/image-policy/": ["AI-generated"],
};

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage();
let bad = 0;
for (const path of pages) {
  const res = await page.goto(base + path, { waitUntil: "domcontentloaded", timeout: 60000 });
  const status = res ? res.status() : 0;
  const text = await page.locator("main").innerText();
  const missing = (must[path] || []).filter((s) => !text.includes(s));
  const LLC = text.includes("Joshua Israel Ventures LLC") || path === "/methodology/" || path === "/about/" || path === "/image-policy/" || path === "/contact/";
  console.log(JSON.stringify({ path, status, missing, ok: status === 200 && missing.length === 0 }));
  if (status !== 200 || missing.length) bad++;
  if (!LLC && ["/privacy/", "/terms/", "/disclaimer/", "/copyright/", "/ad-disclosure/"].includes(path)) {
    console.log(JSON.stringify({ path, issue: "missing LLC operator name in main" }));
    bad++;
  }
}
await browser.close();
process.exit(bad ? 1 : 0);

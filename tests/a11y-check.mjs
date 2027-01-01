/**
 * axe-core scan for home + 2 key pages.
 * Usage: node tests/a11y-check.mjs <baseUrl>
 */
import { chromium } from "/tmp/wf-tools/node_modules/playwright/index.mjs";
import fs from "node:fs";

const base = (process.argv[2] || "http://127.0.0.1:8765").replace(/\/$/, "");
const axePath = "/tmp/wf-tools/node_modules/axe-core/axe.min.js";
const axeSource = fs.readFileSync(axePath, "utf8");
const paths = ["/", "/methodology/", "/tx/austin/"];

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage();
const report = [];
let bad = 0;
for (const path of paths) {
  await page.goto(base + path, { waitUntil: "domcontentloaded", timeout: 60000 });
  // Dismiss consent so it does not obscure content for unrelated rules; still scan banner once on home.
  if (path === "/") {
    await page.addScriptTag({ content: axeSource });
    const withBanner = await page.evaluate(async () => await axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] }));
    report.push({ path: path + " (with consent banner)", violations: withBanner.violations.map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.length })) });
    bad += withBanner.violations.filter((v) => v.impact === "critical" || v.impact === "serious").length;
  }
  const deny = page.locator("#consent-deny");
  if (await deny.count()) await deny.click();
  await page.addScriptTag({ content: axeSource });
  const res = await page.evaluate(async () => await axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] }));
  const serious = res.violations.filter((v) => v.impact === "critical" || v.impact === "serious");
  report.push({ path, violations: res.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.length })), serious: serious.length });
  bad += serious.length;
}
await browser.close();
console.log(JSON.stringify({ base, report }, null, 2));
process.exit(bad ? 1 : 0);

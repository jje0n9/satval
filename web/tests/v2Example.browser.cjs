const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const { chromium } = require(process.env.SATVAL_PLAYWRIGHT_MODULE || "playwright");

const url = process.env.SATVAL_TEST_URL || "http://127.0.0.1:8765/";
const nav = (page, tab) => page.locator('nav [data-page="' + tab + '"]').click();

(async () => {
  const browser = await chromium.launch({ channel: "msedge" });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(url);
    await nav(page, "scenario");
    const original = await page.evaluate(() => localStorage.getItem("satval.v2.project"));
    await page.locator(".project-open-menu > summary").click();
    await page.locator("#example-link").click();
    await page.locator('[data-object="test_console"]').waitFor();
    assert.equal(await page.locator("#studio-count").textContent(), "4 elements · 3 flows");
    await nav(page, "scenario");
    assert.match(await page.locator(".scope-summary").innerText(), /Verification console/);
    assert.equal(await page.locator('[data-key="sc.step"]').inputValue(), "60");
    await nav(page, "actor");
    assert.equal(await page.locator('[data-key="res.service"]').inputValue(), "manifest_db");
    assert.equal(await page.locator('[data-key="res.scope"]').inputValue(), "write");
    const [file] = await Promise.all([
      page.waitForEvent("download"), page.locator('[data-do="export-project"]').click(),
    ]);
    const stored = JSON.parse(await fs.readFile(await file.path(), "utf8"));
    assert.equal(stored.model.scenario.modes.haesol_sim, "pre_launch");
    const [response] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === "/api/v2/analyze", { timeout: 135000 }),
      page.goto(new URL("?example=prelaunch-review&view=graph", url).href),
    ]);
    const report = await response.json();
    assert.equal(response.status(), 200, JSON.stringify(report.detail));
    await page.locator('[data-entry-linked="true"]').waitFor();
    await page.locator(".proof-linked-edge").first().waitFor({ state: "attached" });
    await page.locator(".project-open-menu > summary").click();
    await page.locator("#example-link").click();
    await page.locator(".scope-summary").waitFor();
    assert.equal(await page.evaluate(() => localStorage.getItem("satval.v2.project")), original);
    console.log("Example link, DFD, scenario, credential, project download, live result link and main draft isolation passed.",
      report.graph.nodes.length, "nodes,", report.graph.edges.length, "edges.");
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exitCode = 1; });

const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const fs = require("node:fs/promises");
const { chromium } = require(process.env.SATVAL_PLAYWRIGHT_MODULE || "playwright");

const url = process.env.SATVAL_TEST_URL || "http://127.0.0.1:8765/";
const action = (page, name) => page.locator('[data-do="' + name + '"]:visible').click();

async function calculate(page) {
  await page.locator('nav [data-page="result"]').click();
  const [file] = await Promise.all([page.waitForEvent("download"), action(page, "static")]);
  const input = await fs.readFile(await file.path());
  const [response] = await Promise.all([
    page.waitForResponse((r) => new URL(r.url()).pathname === "/api/v2/analyze", { timeout: 135000 }),
    action(page, "run"),
  ]);
  const result = await response.json();
  assert.equal(response.status(), 200, JSON.stringify(result.detail));
  assert.equal(result.static, input.toString("utf8"));
  assert.equal(result.sha256, createHash("sha256").update(input).digest("hex"));
  return result.graph;
}

(async () => {
  const browser = await chromium.launch({ channel: "msedge" });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
    const faults = [];
    page.on("pageerror", (e) => faults.push(e.message));
    await page.goto(url);
    await page.locator("#studio-inspector").waitFor();
    assert.equal((await calculate(page)).reachable, false);
    await page.getByText("목표 미도달", { exact: true }).waitFor();
    console.log("Default project: real MulVAL returned no proof; static.P and SHA-256 matched.");
    if (process.env.SATVAL_GRAPH_PROJECT) {
      const filename = process.env.SATVAL_GRAPH_PROJECT;
      const { model } = JSON.parse(await fs.readFile(filename, "utf8"));
      await page.locator("#project-open").setInputFiles(filename);
      await page.locator("#studio-inspector").waitFor();
      const graph = await calculate(page);
      assert.equal(graph.reachable, true);
      assert(graph.nodes.some((n) => n.entry_id === model.scenario.entry));
      await page.locator('[data-entry-linked="true"]').waitFor();
      await page.locator(".react-flow__edge.proof-linked-edge").first().waitFor({ state: "attached" });
      const entry = page.locator(".proof-linked").filter({ hasText: "선택한 시작 요소" });
      await entry.click();
      assert.match(await page.locator("[data-proof-detail]").innerText(), /settings.entry_points/);
      await page.locator(".proof-goal").waitFor();
      await page.getByRole("tab",{name:"DFD 경로"}).click();
      const map = page.getByRole("tabpanel",{name:"DFD 경로"});
      await map.locator('[data-object="' + model.scenario.entry + '"]').waitFor();
      if (model.edges.length) await map.locator("[data-flow-id]").first().waitFor();
      assert.equal(await map.locator("[data-flow-id]").count(), model.edges.length);
      await page.getByRole("tab",{name:"논리 그래프"}).click();
      console.log("Reference project: real MulVAL proof, selected entry, supporting edges and goal confirmed.",
        graph.nodes.length, "nodes,", graph.edges.length, "edges.");
      await page.locator('nav [data-page="dfd"]').click();
      await action(page, "start-scope");
      const picker = page.locator('[data-key="sc.entry"]');
      const alternate = await picker.locator("option").evaluateAll((opts, original) =>
        opts.map((o) => o.value).find((v) => v && v !== original), model.scenario.entry);
      assert(alternate);
      await picker.selectOption(alternate);
      await page.locator('nav [data-page="result"]').click();
      assert.equal(await page.locator(".proof-root").count(), 0);
      const changed = await calculate(page);
      if (changed.reachable) {
        const usesAlternate = changed.nodes.some((n) => n.entry_id === alternate);
        await page.locator('[data-entry-linked="' + usesAlternate + '"]').waitFor();
      } else {
        await page.getByText("목표 미도달", { exact: true }).waitFor();
      }
      console.log("Changed DFD entry: old graph cleared, recalculation reachable =", changed.reachable);
    }
    assert.deepEqual(faults, []);
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exitCode = 1; });

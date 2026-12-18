const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const { createHash } = require("node:crypto");
const { chromium } = require(process.env.SATVAL_PLAYWRIGHT_MODULE || "playwright");

const base = process.env.SATVAL_TEST_URL || "http://127.0.0.1:8765/";
const nav = (page, id) => page.locator('nav [data-page="' + id + '"]').click();
const button = (page, id) => page.locator('[data-do="' + id + '"]');
const field = (page, key) => page.locator('[data-key="' + key + '"]');
const uplink = page => page.locator('.flow-label[data-flow-id="u1"]');

async function resultOf(page, path, action) {
  const [response] = await Promise.all([
    page.waitForResponse(r => new URL(r.url()).pathname === path && r.request().method() === "POST", {timeout: 180000}),
    action(),
  ]);
  const data = await response.json();
  assert.equal(response.status(), 200, JSON.stringify(data.detail));
  return {payload: response.request().postDataJSON(), data};
}
async function analyze(page) {
  await nav(page, "result");
  return resultOf(page, "/api/v2/analyze", () => button(page, "run").click());
}
async function download(page, id) {
  if (id === "save-project") {
    id = "export-project";
  }
  const [file] = await Promise.all([page.waitForEvent("download"), button(page, id).click()]);
  return fs.readFile(await file.path());
}
async function selectTime(page, key, value) {
  const time = field(page, key);
  await time.fill(value);
  await time.press("Tab");
}
async function checkNoContact(page, result) {
  assert.equal(result.graph.reachable, false);
  await page.locator('[data-goal-reached="false"]').getByText("목표 미도달").waitFor();
  assert.deepEqual(result.mission_contacts.map(c => c.flow).sort(), ["proof_downlink", "u1"]);
  for (const row of result.mission_contacts) {
    assert(!row.reason && row.frame_count === 0 && row.signal_count === 0);
    assert.deepEqual(row.windows, []);
    await page.locator('[data-contact-flow="' + row.flow + '"]').getByText("접촉 샘플 없음").waitFor();
  }
  await page.locator('[data-view-flow="u1"]').click();
  await uplink(page).waitFor();
  assert.match(await uplink(page).getAttribute("class"), /selected/);
  await page.locator('[data-object="g1"]').waitFor();
  await page.locator('[data-object="c1"]').waitFor();
}

(async () => {
  const browser = await chromium.launch({channel: "msedge"});
  try {
    const page = await browser.newPage();
    const reference = await resultOf(page, "/api/v2/examples/operational-proof",
      () => page.goto(new URL("?example=operational-proof", base).href));
    await page.locator("#proof-edit-link").click();
    await uplink(page).waitFor();
    const project = await download(page, "save-project");
    const saved = JSON.parse(project);
    assert.equal(saved.format, "satval-v2");
    assert.equal(saved.model.scenario.modes.s1, "operational");
    const first = await analyze(page);
    await page.locator('[data-entry-linked="true"]').waitFor();
    assert.equal(first.data.sha256, reference.data.runs.find(r => r.case === "baseline").sha256);
    assert.deepEqual(first.data.graph, reference.data.graph);
    assert.deepEqual(first.data.mission_contacts, reference.data.contacts);
    assert.deepEqual(first.data.priority, reference.data.priority);
    assert.equal(first.data.priority.paths.length, 1);
    await page.getByRole("tab", {name:"경로 우선순위"}).click();
    const ranking = page.getByRole("tabpanel", {name:"경로 우선순위"});
    const scoreRow = ranking.getByRole("row").nth(1);
    await scoreRow.getByText("0.006708333", {exact:true}).waitFor();
    await scoreRow.getByText("목표 영향도 미확정", {exact:true}).waitFor();
    await scoreRow.locator("summary").click();
    await scoreRow.getByText(/1380초 \/ 분석 기간 43200초/).waitFor();
    await ranking.getByLabel("시스템 중요도").selectOption("high");
    await scoreRow.getByText("0.014375", {exact:true}).waitFor();
    await ranking.getByLabel("시스템 중요도").selectOption("med");
    await ranking.getByText("목표 영향도 · 근거 미입력", {exact:true}).click();
    await ranking.getByLabel("검토용 목표 영향도").selectOption("4");
    await scoreRow.getByText("목표 영향도 미확정", {exact:true}).waitFor();
    await ranking.getByLabel("영향도 근거 문서와 위치").fill("자동 검증용 가상 평가서, 표 1");
    await scoreRow.getByText("0.02683333", {exact:true}).waitFor();
    const staticFile = await download(page, "static");
    assert.equal(createHash("sha256").update(staticFile).digest("hex"), first.data.sha256);
    assert.equal(staticFile.toString("utf8"), first.data.static);

    // A new browser context has neither the example draft nor the main project's local storage.
    const restored = await browser.newPage();
    await restored.goto(base);
    await restored.locator("#studio-inspector").waitFor();
    await restored.locator("#project-open").setInputFiles({
      name: "project.satval-v2.json", mimeType: "application/json", buffer: project,
    });
    await uplink(restored).waitFor();
    const second = await analyze(restored);
    await restored.locator('[data-entry-linked="true"]').waitFor();
    assert.deepEqual(second.payload, first.payload);
    assert.deepEqual(second.data.graph, first.data.graph);
    assert.deepEqual(second.data.mission_contacts, first.data.mission_contacts);
    assert.deepEqual(second.data.priority, first.data.priority);
    assert.deepEqual(await download(restored, "static"), staticFile);
    console.log("Saved and reopened", first.data.sha256, first.data.fact_count, "facts,",
      first.data.graph.nodes.length, "nodes,", first.data.graph.edges.length, "edges.");

    await nav(restored, "scenario");
    await selectTime(restored, "sc.start", "2026-05-14T00:10");
    await selectTime(restored, "sc.end", "2026-05-14T00:20");
    const changed = await analyze(restored);
    assert.deepEqual(changed.data.priority.paths, []);
    const expected = structuredClone(second.payload);
    const times = changed.payload.orbit.time;
    assert.equal(new Date(times.start_utc).toISOString(), "2026-05-14T00:10:00.000Z");
    assert.equal(new Date(times.end_utc).toISOString(), "2026-05-14T00:20:00.000Z");
    Object.assign(expected.orbit.time, {start_utc: times.start_utc, end_utc: times.end_utc});
    assert.deepEqual(changed.payload, expected);
    const lines = text => text.split(/\r?\n/).filter(Boolean);
    const missing = lines(second.data.static).filter(f => !lines(changed.data.static).includes(f));
    assert.equal(missing.length, 4);
    assert(missing.every(f => f.startsWith("link(")));
    assert(lines(changed.data.static).every(f => lines(second.data.static).includes(f)));
    await checkNoContact(restored, changed.data);
    console.log("Only the two analysis timestamps changed.", changed.data.fact_count, "facts. Contact before/after:",
      second.data.mission_contacts.map(c => c.flow + " " + c.frame_count + "/0").join(", "));

    const preset = await resultOf(page, "/api/v2/analyze", () =>
      page.goto(new URL("?example=operational-editor&window=no-contact&view=graph", base).href));
    assert.equal(preset.data.static, changed.data.static);
    assert.deepEqual(preset.data.graph, changed.data.graph);
    await checkNoContact(page, preset.data);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });

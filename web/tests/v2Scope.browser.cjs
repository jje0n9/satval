const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const { chromium } = require(process.env.SATVAL_PLAYWRIGHT_MODULE || "playwright");

const url = process.env.SATVAL_TEST_URL || "http://127.0.0.1:8765/";
const field = (page, name) => page.locator(`[data-key="${name}"]`);
const object = (page, id) => page.locator(`[data-object="${id}"]`);
const tab = (page, name) => page.locator(`nav [data-page="${name}"]`).click();
const action = (page, name) => page.locator(`[data-do="${name}"]:visible`).click();
async function download(page, button) {
  if (button === "save-project") {
    button = "export-project";
  }
  const [file] = await Promise.all([
    page.waitForEvent("download"),
    action(page, button),
  ]);
  return file.path();
}
async function staticText(page) {
  await tab(page, "result");
  return fs.readFile(await download(page, "static"), "utf8");
}

(async () => {
  const browser = await chromium.launch({ channel: "msedge" });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(url);
    await action(page, "start-scope");
    await object(page, "b").locator(".container-header").click();
    assert.equal(await field(page, "sc.entry").inputValue(), "gs");
    await object(page, "db").locator("strong").click();
    assert.equal(await field(page, "sc.entry").inputValue(), "db");
    await object(page, "b").locator(".container-header").click();
    assert.equal(await field(page, "sc.target").inputValue(), "b");
    await object(page, "db").getByText("ENTRY").waitFor();
    await object(page, "b").getByText("TARGET").waitFor();
    const goal = field(page, "sc.goal");
    assert.equal(await goal.locator("option").count(), 8);
    assert((await goal.locator("option").allTextContents()).every((s) => /^IMP-\d{4} · [가-힣]/.test(s)));
    await goal.selectOption("IMP-0009");
    await action(page, "page-scenario");
    assert.deepEqual(await page.locator(".scope-summary dd").allTextContents(),
      ["임무 DB", "위성 B", "IMP-0009 · 설정 조작"]);
    await field(page, "sc.event").selectOption("space_weather");
    await action(page, "review-input");
    assert.match(await page.locator("#studio-feedback").innerText(), /사건.*대상/);
    await field(page, "sc.event_target").selectOption("a");
    await page.getByText("공개 출처의 자료", { exact: true }).click();
    await field(page, "sc.public_subject").selectOption("a");
    const first = await staticText(page);
    assert(first.includes("scenarioEvent(a,space_weather)."));
    assert(first.includes("entryPoint(db)."));
    assert(first.includes("attackGoal(impact(b,'IMP-0009'))."));
    assert(!first.includes("publiclyAvailable("));

    await tab(page, "scenario");
    await page.getByText("공개 출처의 자료", { exact: true }).click();
    await page.locator("summary").filter({ hasText: "공개된 자료 종류" }).click();
    await page.locator('[data-list="public"][value="design_config"]').check();
    await field(page, "sc.event").selectOption("");
    const saved = await download(page, "save-project");
    const fresh = await browser.newPage();
    await fresh.goto(url);
    await fresh.locator("#studio-inspector").waitFor();
    await fresh.locator("#project-open").setInputFiles(saved);
    await fresh.locator(".scope-summary").waitFor();
    assert.deepEqual(await fresh.locator(".scope-summary dd").allTextContents(),
      ["임무 DB", "위성 B", "IMP-0009 · 설정 조작"]);
    const second = await staticText(fresh);
    assert(second.includes("publiclyAvailable(a,design_config)."));
    assert(!second.includes("scenarioEvent("));
    await tab(fresh, "scenario");
    await action(fresh, "start-scope");
    await field(fresh, "sc.target").selectOption("com");
    await action(fresh, "page-dfd");
    await object(fresh, "com").getByText("TARGET").waitFor();
    await fresh.locator("#studio-search").waitFor();
    console.log("Passed DFD scope selection, eight goal labels, project roundtrip and optional static.P facts.");
  } finally {
    await browser.close();
  }
})().catch((error) => { console.error(error); process.exitCode = 1; });

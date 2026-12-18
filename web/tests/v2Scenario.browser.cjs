// With SatVAL running, use SATVAL_TEST_URL to select the editor and
// SATVAL_PLAYWRIGHT_MODULE if Playwright is installed outside this project.
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const { chromium } = require(process.env.SATVAL_PLAYWRIGHT_MODULE || "playwright");

const url = process.env.SATVAL_TEST_URL || "http://127.0.0.1:8765/";
const field = (page, key) => page.locator(`[data-key="${key}"]`);
const profile = (page, id) => page.locator(`details[data-profile="${id}"]`);
const tab = (page, name) => page.locator(`nav [data-page="${name}"]`).click();
const scenarioValues = {
  "sc.start": "2026-12-11T23:59:13",
  "sc.end": "2026-12-12T01:02:37",
  "sc.step": "43",
};
const orbit = {
  line1: "1 25544U 98067A   26123.50000000  .00012000  00000-0  21500-3 0  9991",
  line2: "2 25544  51.6400 145.5000 0005200  58.0000  15.0000 15.49900000453001",
};
const stationProfile = {
  lat: "-33.865", lon: "151.209", alt: "0",
  start: "2026-12-12T00:05:09", end: "2026-12-12T00:39:31",
};

async function addAsset(page, kind, name) {
  await page.locator(`[data-do="asset-${kind}"]`).click();
  await field(page, "name").fill(name);
  await field(page, "name").press("Tab");
  const frame = page.locator(".dfd-container").filter({
    has: page.getByText(name, { exact: true }),
  });
  await frame.waitFor();
  return frame.getAttribute("data-object");
}

async function openProfile(page, id) {
  const panel = profile(page, id);
  if ((await panel.getAttribute("open")) === null)
    await panel.locator(":scope > summary").click();
}

async function checkValues(page, sat, ground) {
  await openProfile(page, sat);
  await openProfile(page, ground);
  for (const [key, value] of Object.entries(scenarioValues))
    assert.equal(await field(page, key).inputValue(), value, key);
  for (const [id, values] of [[sat, orbit], [ground, stationProfile]]) {
    for (const [key, value] of Object.entries(values))
      assert.equal(await field(page, `profile.${id}.${key}`).inputValue(), value, key);
  }
  assert.equal(await field(page, `mode.${sat}`).inputValue(), "safe");
  assert.equal(await field(page, `profile.${ground}.mission`).inputValue(), sat);
  assert.equal(await field(page, "profile.a.line1").inputValue(), "");
  assert.equal(await field(page, "profile.g.lat").inputValue(), "");
}

(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  try {
    const context = await browser.newContext({ timezoneId: "Asia/Seoul" });
    const page = await context.newPage();
    await page.goto(url);
    const sat = await addAsset(page, "sat", "시험 위성");
    const ground = await addAsset(page, "ground", "시험 지상국");
    await tab(page, "scenario");
    assert.equal(await page.locator("details[data-profile]").count(), 5);
    await openProfile(page, sat);
    await openProfile(page, ground);
    await profile(page, ground).getByText("고급 설정 · 고도와 별도 운용 시간").click();
    for (const [key, value] of Object.entries(scenarioValues))
      await field(page, key).fill(value);
    await field(page, `mode.${sat}`).selectOption("safe");
    for (const [key, value] of Object.entries(stationProfile))
      await field(page, `profile.${ground}.${key}`).fill(value);
    await field(page, `profile.${ground}.mission`).selectOption(sat);
    for (const [key, value] of Object.entries(orbit))
      await field(page, `profile.${sat}.${key}`).fill(value);
    // Reload with the last TLE field still focused.
    await page.reload();
    await checkValues(page, sat, ground);

    await tab(page, "dfd");
    await page.locator(`[data-object="${ground}"] .container-header`).click();
    await field(page, "name").fill("변경한 지상국");
    await tab(page, "scenario");
    assert.equal(await profile(page, ground).locator("summary").first().innerText(), "변경한 지상국");
    await checkValues(page, sat, ground);

    const [download] = await Promise.all([
      page.waitForEvent("download"),
      page.locator('[data-do="export-project"]').click(),
    ]);
    assert.equal(download.suggestedFilename(), "project.satval-v2.json");
    const file = await download.path();
    const { model } = JSON.parse(await fs.readFile(file, "utf8"));
    assert.equal(model.scenario.profiles[sat].line1, orbit.line1);
    assert.equal(model.groups.find((g) => g.id === ground).name, "변경한 지상국");

    const fresh = await browser.newContext({ timezoneId: "America/Los_Angeles" });
    const reopened = await fresh.newPage();
    await reopened.goto(url);
    await reopened.locator("#studio-inspector").waitFor();
    await reopened.locator("#project-open").setInputFiles(file);
    await checkValues(reopened, sat, ground);
    assert.equal(await profile(reopened, ground).locator("summary").first().innerText(), "변경한 지상국");
    await reopened.setViewportSize({ width: 390, height: 844 });
    assert(await reopened.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await tab(reopened, "dfd");
    await reopened.locator(`[data-object="${sat}"]`).getByText("시험 위성", { exact: true }).waitFor();
    await reopened.locator(`[data-object="${ground}"]`).getByText("변경한 지상국", { exact: true }).waitFor();
    console.log("Passed DFD addition, rename, focused-field reload, download and reopen in a fresh timezone.");
  } finally {
    await browser.close();
  }
})().catch((error) => { console.error(error); process.exitCode = 1; });

const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const { chromium } = require(process.env.SATVAL_PLAYWRIGHT_MODULE || "playwright");

const url = process.env.SATVAL_TEST_URL || "http://127.0.0.1:8765/";
const field = (page, name) => page.locator('[data-key="res.' + name + '"]');
const action = (page, name) => page.locator('[data-do="' + name + '"]:visible').click();
const tab = (page, name) => page.locator('nav [data-page="' + name + '"]').click();
const row = (page, id) => page.locator('[data-rid="' + id + '"]');

async function add(page, type, name) {
  await page.locator("#new-resource-type").selectOption(type);
  await action(page, "res-add");
  await field(page, "name").fill(name);
  await field(page, "name").press("Tab");
  return page.locator("[data-rid].picked").getAttribute("data-rid");
}
async function download(page, button) {
  if (button === "save-project") {
    button = "export-project";
  }
  const [file] = await Promise.all([page.waitForEvent("download"), action(page, button)]);
  return file.path();
}
async function readStatic(page) {
  await tab(page, "result");
  return fs.readFile(await download(page, "static"), "utf8");
}

(async () => {
  const browser = await chromium.launch({ channel: "msedge" });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(url);
    await tab(page, "actor");
    const schema = await (await page.request.get(new URL("/api/v2/schema", url).href)).json();
    const types = await page.locator("#new-resource-type optgroup option").evaluateAll((options) => options.map((o) => o.value));
    assert.deepEqual(types.sort(), [...schema.choice_catalog.attacker_resource_types].sort());
    assert(!(await readStatic(page)).includes("initialControl("));
    await tab(page, "actor");
    const rx = await add(page, "rf_receiver", "검토 수신기");
    await field(page, "band").selectOption("s");
    const sat = await add(page, "satellite", "검토 위성");
    await page.getByText("탑재 장비 · 0", { exact: true }).click();
    const mounted = (p) => p.locator('[data-list="mount"][value="' + rx + '"]');
    await mounted(page).check();
    assert((await readStatic(page)).includes("initialControl(" + sat + ",satellite)."));
    await tab(page, "actor");
    await field(page, "assetRef").selectOption("b");
    const cred = await add(page, "credential", "임무 DB 열람");
    await tab(page, "result");
    await action(page, "static");
    assert.match(await page.getByRole("alert").innerText(), /DFD 서비스와 권한 범위/);
    await tab(page, "actor");
    await field(page, "service").selectOption("db");
    await field(page, "scope").selectOption("read");
    const right = await add(page, "service_right", "지상국 예약권");
    await field(page, "provider").selectOption("g");
    await field(page, "scope").selectOption("schedule");
    await action(page, "resmode-possible");
    const pending = await add(page, "rf_receiver", "조달 예정 수신기");
    await field(page, "provider").selectOption("g");

    const before = await readStatic(page);
    for (const fact of [
      "initialControl(" + rx + ",rf_receiver).",
      "initialControl(b,satellite).",
      "componentOf(" + rx + ",b).",
      "initialControl(" + cred + ",credential).",
      "credentialScope(" + cred + ",db,read).",
      "initialControl(" + right + ",service_right).",
      "serviceRightScope(" + right + ",g,schedule).",
      "procurementOption(" + pending + ",g,rf_receiver).",
    ]) assert(before.split("\n").includes(fact), fact);
    assert(!before.includes("initialControl(" + pending + ","));
    assert(!before.includes("initialControl(" + sat + ","));
    assert(!before.includes("credentialScope(" + cred + ",db,write)"));

    await tab(page, "actor");
    const project = await download(page, "save-project");
    const saved = JSON.parse(await fs.readFile(project, "utf8"));
    const fresh = await browser.newPage();
    await fresh.goto(url);
    await fresh.locator("#studio-inspector").waitFor();
    await fresh.locator("#project-open").setInputFiles(project);
    await row(fresh, pending).waitFor();
    assert.equal(await field(fresh, "provider").inputValue(), "g");
    await action(fresh, "resmode-held");
    await row(fresh, right).click();
    assert.equal(await field(fresh, "provider").inputValue(), "g");
    assert.equal(await field(fresh, "scope").inputValue(), "schedule");
    await row(fresh, cred).click();
    assert.equal(await field(fresh, "service").inputValue(), "db");
    assert.equal(await field(fresh, "scope").inputValue(), "read");
    await row(fresh, sat).click();
    assert.equal(await field(fresh, "assetRef").inputValue(), "b");
    await fresh.getByText("탑재 장비 · 1", { exact: true }).click();
    assert(await mounted(fresh).isChecked());
    await row(fresh, rx).click();
    assert.equal(await field(fresh, "name").inputValue(), "검토 수신기");
    assert.equal(await field(fresh, "band").inputValue(), "s");
    assert.equal(await readStatic(fresh), before);

    await tab(fresh, "actor");
    await add(fresh, "satellite", "중복 참조 검토");
    await field(fresh, "assetRef").selectOption("b");
    await tab(fresh, "result");
    await action(fresh, "static");
    assert.match(await fresh.getByRole("alert").innerText(), /이미 등록/);
    await tab(fresh, "actor");
    await action(fresh, "res-delete");
    await row(fresh, rx).click();
    await action(fresh, "res-delete");
    assert(!(await readStatic(fresh)).includes(rx));

    // Earlier v2 files used the same resource IDs and included a sample receiver.
    saved.model.resources = [{ id: "r1", name: "수신기 1", type: "rf_receiver", mode: "held", flow: "down" }];
    saved.model.resource = "r1";
    saved.model.resourceMode = "held";
    await fresh.locator("#project-open").setInputFiles({
      name: "existing.satval-v2.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(saved)),
    });
    await row(fresh, "r1").waitFor();
    assert.equal(await field(fresh, "flow").inputValue(), "down");
    assert((await readStatic(fresh)).includes("initialControl(r1,rf_receiver)."));
    console.log("Verified inventory choices, scoped rights, procurement, mounted equipment, file roundtrip, identical static.P, deletion and previous v2 format.");
  } finally {
    await browser.close();
  }
})().catch((error) => { console.error(error); process.exitCode = 1; });

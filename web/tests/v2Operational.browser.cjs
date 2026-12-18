const assert = require("node:assert/strict");
const { chromium } = require(process.env.SATVAL_PLAYWRIGHT_MODULE || "playwright");

const url = process.env.SATVAL_TEST_URL || "http://127.0.0.1:8765/";
const nav = (page, id) => page.locator('nav [data-page="' + id + '"]').click();
const field = (page, key) => page.locator('[data-key="' + key + '"]');
const contact = (page, id) => page.locator('[data-contact-flow="' + id + '"]');
async function evaluate(page, button, endpoint) {
  const [response] = await Promise.all([
    page.waitForResponse((r) => new URL(r.url()).pathname === "/api/v2/" + endpoint, { timeout: 135000 }),
    page.locator('[data-do="' + button + '"]').click(),
  ]);
  const data = await response.json();
  assert.equal(response.status(), 200, JSON.stringify(data.detail));
  await contact(page, "ops_downlink").waitFor();
  return data;
}

(async () => {
  const browser = await chromium.launch({ channel: "msedge" });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(url);
    await page.locator(".project-open-menu > summary").click();
    await page.locator("#operational-example-link").click();
    await page.locator('[data-object="station_radio"]').waitFor();
    await nav(page, "actor");
    assert.equal(await field(page, "res.service").inputValue(), "telemetry_db");
    assert.equal(await field(page, "res.scope").inputValue(), "read");
    await nav(page, "scenario");
    assert.equal(await field(page, "mode.haesol_ops").inputValue(), "operational");
    await page.locator('[data-do="scenario-step-review"]').click();
    const result = await evaluate(page, "mission-contacts", "static");
    assert.equal(result.mission_contacts.length, 2);
    for (const row of result.mission_contacts) {
      assert(row.frame_count > 0 && row.signal_count >= row.frame_count);
      assert(row.windows.length > 0 && !row.reason);
      assert.equal(row.frame_count, row.windows.reduce((n, [a, b]) => n + 1 + (Date.parse(b) - Date.parse(a)) / 60000, 0));
      assert(result.static.includes("," + row.flow + ",rf_frame)."));
      assert.match(await contact(page, row.flow).innerText(), /프레임 접촉 확인/);
      console.log(row.flow, "signal samples", row.signal_count, "frame samples", row.frame_count, JSON.stringify(row.windows));
    }
    const proof = await evaluate(page, "run", "analyze");
    assert.equal(proof.sha256, result.sha256);
    assert.deepEqual(proof.mission_contacts, result.mission_contacts);
    assert(proof.static.includes("credentialScope(telemetry_reader,telemetry_db,read)."));
    assert.equal(proof.graph.reachable, false);
    await page.getByText("목표 미도달", { exact: true }).waitFor();
    console.log("MulVAL result:", proof.graph.reachable, "goal", proof.goal.technique, "facts", proof.fact_count);

    // Change only the ground receiver waveform. An uplink contact cannot establish a downlink frame.
    await nav(page, "scenario");
    await page.locator('[data-do="scenario-step-radio"]').click();
    await page.locator('details[data-flow-profile="ops_downlink"] > summary').click();
    await page.getByText("변조·파형 호환성 확인").last().click();
    const waveform = field(page, "profile.sim_ground.rf.downlink_rx.waveform");
    await waveform.fill("other_demo_format");
    await waveform.press("Tab");
    await page.locator('[data-do="scenario-step-review"]').click();
    const mismatch = await evaluate(page, "mission-contacts", "static");
    const down = mismatch.mission_contacts.find((r) => r.flow === "ops_downlink");
    assert(down.signal_count > 0 && down.frame_count === 0);
    assert(!mismatch.static.includes(",ops_downlink,rf_frame)."));
    assert(mismatch.static.includes(",ops_uplink,rf_frame)."));
    assert.match(await contact(page, "ops_downlink").innerText(), /신호만 확인/);
    console.log("Changed downlink waveform: uplink frame retained, downlink signal only.");
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exitCode = 1; });

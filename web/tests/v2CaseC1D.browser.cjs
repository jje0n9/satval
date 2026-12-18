const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const { chromium } = require(process.env.SATVAL_PLAYWRIGHT_MODULE || "playwright");
const { model } = require("../../examples/projects/c1-d-acidrain-assumption.satval-v2.json");

(async () => {
  const browser = await chromium.launch({ channel: "msedge" });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    const url = process.env.SATVAL_TEST_URL || "http://127.0.0.1:8766/";
    await page.goto(url);
    await page.locator(".project-open-menu > summary").click();
    assert.equal(await page.locator('.project-open-menu a[href^="?example=c"]').count(), 6);
    await page.locator('.project-open-list a[href="?example=c1-d"]').click();
    const nav = tab => page.locator('nav [data-page="' + tab + '"]').click();
    const panel = page.locator("#studio-inspector");
    await page.locator('[data-object="turin_vpn"]').click();
    assert.equal(await panel.locator(".case-evidence").count(), 0);
    await nav("scenario");
    for (const key of ["start", "end", "step"]) {
      assert.equal(await page.locator('[data-key="sc.' + key + '"]').inputValue(), model.scenario[key]);
    }
    assert.equal(await page.locator(".case-notes").count(), 0);
    assert.match(await page.locator(".scope-summary").innerText(), /IMP-0010/);
    await page.locator('[data-do="start-scope"]').click();
    assert.equal(await page.locator('[data-key="sc.goal"]').inputValue(), model.scenario.goal);
    await nav("actor");
    assert.equal(await page.locator("[data-rid]").count(), 2);
    assert.equal(await page.locator('[data-key="res.scope"]').inputValue(), "login");
    assert.equal(await page.locator('[data-key="res.service"]').inputValue(), model.scenario.entry);
    assert.equal(await page.locator('[data-key="res.sessionTarget"]').inputValue(), "modem_management");
    assert.equal(await page.locator(".actor-layout .case-evidence").count(), 0);
    await nav("result");
    assert.equal(await page.locator("[data-goal-reached]").count(), 0);
    const [response] = await Promise.all([
      page.waitForResponse(r => new URL(r.url()).pathname === "/api/v2/analyze", { timeout: 135000 }),
      page.locator('[data-do="run"]').click(),
    ]);
    const result = await response.json();
    assert.equal(response.status(), 200, JSON.stringify(result.detail));
    const payload = response.request().postDataJSON();
    assert.equal(payload.orbit, null);
    assert.deepEqual(payload.settings.entry_points, ["turin_vpn"]);
    assert.deepEqual(result.goal, { target: "customer_modem", technique: "IMP-0010" });
    const facts = new Set(result.static.split(/\r?\n/));
    assert(facts.has("flow(management_session,turin_vpn,modem_management)."));
    assert(facts.has("groundSessionScope(vpn_login,turin_vpn,modem_management)."));
    assert(facts.has("flow(modem_command,modem_management,customer_modem)."));
    assert(facts.has("carries(modem_command,command)."));
    assert(facts.has("initialControl(acidrain_payload,wiper)."));
    assert(facts.has("func(customer_modem,management_payload_execution)."));
    assert(!facts.has("carries(management_session,command)."));
    assert(![...facts].some(f => /^stores\([^,]+,payload_science,customer_modem\)\.$/.test(f)));
    assert.equal(result.graph.reachable, true);
    assert(["LM-0007", "IA-0007", "RD-0003.01", "RD-0004.02", "EX-0010.02", "IMP-0010"].every(
      tech => result.graph.nodes.some(node => node.sparta_id === tech)
    ));
    await page.locator('[data-goal-reached="true"]').waitFor();
    await page.locator('a[href="https://sparta.aerospace.org/technique/IMP-0010"]').waitFor();
    console.log("C1-D web calculation", JSON.stringify({
      goal: result.goal, facts: result.fact_count, sha256: result.sha256, reachable: result.graph.reachable,
      nodes: result.graph.nodes.length, edges: result.graph.edges.length
    }));
    await page.locator('[data-do="save-project"]').click();
    await page.locator('#project-save-dialog button[value="save"]').click();
    assert.equal(await page.evaluate(() => JSON.parse(localStorage.getItem("satval.v2.savedProjects")).length), 1);
    const [file] = await Promise.all([
      page.waitForEvent("download"), page.locator('[data-do="export-project"]').click(),
    ]);
    const path = await file.path();
    const saved = JSON.parse(await fs.readFile(path, "utf8")).model;
    for (const key of ["caseStudy", "groups", "nodes", "edges", "resources", "scenario"]) {
      assert.deepEqual(saved[key], model[key]);
    }
    await page.goto(url);
    await page.locator("#project-open").setInputFiles(path);
    await nav("scenario");
    assert.equal(await page.locator(".case-notes").count(), 0);
    assert.equal(await page.locator('[data-key="sc.step"]').inputValue(), "");
    await nav("dfd");
    await page.locator('[data-object="turin_vpn"]').click();
    assert.equal(await panel.locator(".case-evidence").count(), 0);
    assert.deepEqual(errors, []);
    console.log("C1-D project menu, model, graph, simplified panels and save/reopen passed.");
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });

const assert = require("node:assert/strict");
const { chromium } = require(process.env.SATVAL_PLAYWRIGHT_MODULE || "playwright");
const base = process.env.SATVAL_TEST_URL || "http://127.0.0.1:8765/";

(async () => {
  const browser = await chromium.launch({ channel: "msedge" });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
    await page.goto(base);
    await page.locator('nav [data-page="scenario"]').click();
    const draft = await page.evaluate(() => localStorage.getItem("satval.v2.project"));
    const fetchResult = async (click) => {
      const [r] = await Promise.all([
        page.waitForResponse((r) => new URL(r.url()).pathname === "/api/v2/examples/operational-proof", {timeout: 350000}),
        click(),
      ]);
      const data = await r.json();
      assert.equal(r.status(), 200, data.detail);
      return data;
    };
    const data = await fetchResult(() => page.goto(new URL("?example=operational-proof", base).href));
    const checkCard = async (key, verdict) => {
      await page.locator('[data-case="' + key + '"]').getByText(verdict, {exact:true}).waitFor();
    };
    for (const run of data.runs) {
      const yes = run.case === "baseline";
      assert.equal(run.reachable, yes);
      assert.equal(run.facts, data.runs[0].facts - (yes ? 0 : 1));
      await checkCard(run.case, yes ? "목표 도달" : "목표 미도달");
    }
    assert.equal(new Set(data.runs.map(r => r.sha256)).size, 3);
    assert(data.contacts.some(c => c.flow === data.frame_flow && c.frame_count > 0));
    await page.locator('[data-entry-linked="true"]').waitFor();
    await page.locator(".proof-frame-edge").first().waitFor({state:"attached"});
    await page.locator(".proof-linked-edge").first().waitFor({state:"attached"});
    await page.locator(".proof-frame-leaf").click();
    assert.match(await page.locator("[data-proof-detail]").textContent(), /satval_contact/);
    const inspector = page.locator("[data-proof-detail]");
    const card = n => page.locator('.react-flow__node[data-id="' + n.id + '"]');
    const technique = data.graph.nodes.find(n => n.sparta_id === "IA-0007.02");
    const helper = data.graph.nodes.find(n => n.label === "Command Reaches Writable Unit");
    const carried = data.graph.nodes.find(n => n.predicate === "carries" && n.arguments[0] === "bus1");
    assert.equal(technique.technique_name, "Malicious Commanding via Valid GS");
    await Promise.all([technique, helper, carried].map(node => card(node).locator("strong").waitFor({state:"visible"})));
    assert.match(await card(technique).innerText(), /IA-0007\.02 · Malicious Commanding via Valid GS/);
    assert.match(await card(helper).innerText(), /Helper.*\n.*명령이 쓰기 기능을 가진 요소에 도달하는지 확인/s);
    assert.match(await card(carried).innerText(), /위성 통신 모듈 → 전력 제어 모듈.*데이터 · 명령/);
    await card(helper).click();
    const incoming = data.graph.edges.filter(e => e.from === helper.id);
    const required = inspector.locator("section").filter({has:page.getByRole("heading",{name:/함께 필요한 전제/})});
    assert.equal(await required.getByRole("button").count(), incoming.length);
    await required.getByRole("button").filter({hasText:"탑재 명령 버스"}).first().click();
    await inspector.getByRole("heading",{name:"이 사실을 전제로 쓰는 규칙"}).waitFor();
    assert(!data.graph.nodes.filter(n => n.kind === "AND").some(n => /^규칙 \d+$/.test(n.label)));
    const rail = page.getByRole("navigation",{name:"작업 화면"});
    const map = page.getByRole("tab",{name:"DFD 경로"});
    await rail.getByRole("button",{name:"시스템 DFD"}).click();
    await page.locator('[aria-label="예시 시스템 DFD"] [data-object="g1"]').waitFor();
    await rail.getByRole("button",{name:"시나리오"}).click();
    await page.getByText(data.time.start_utc,{exact:true}).waitFor();
    await rail.getByRole("button",{name:"공격자 가정"}).click();
    await page.getByText("시험 계정",{exact:true}).waitFor();
    await rail.getByRole("button",{name:"공격 그래프"}).click();
    await map.click();
    const mapPanel = page.getByRole("tabpanel",{name:"DFD 경로"});
    for (const id of ["r1",data.frame_flow,"bus1"])
      await mapPanel.locator('[data-flow-id="' + id + '"].path-used').waitFor();
    assert.equal(await mapPanel.locator(".path-used[data-flow-id]").count(), 3);
    await mapPanel.locator('[data-flow-id="proof_downlink"].path-muted').click();
    await mapPanel.getByText(/참조하는 근거가 이번 목표의 계산 결과에 없습니다/).waitFor();
    await mapPanel.locator('[data-flow-id="' + data.frame_flow + '"]').click();
    await mapPanel.getByRole("button",{name:/RF 프레임 연결/}).click();
    await inspector.getByRole("heading",{name:/RF 프레임 연결/}).waitFor();
    await inspector.getByRole("button",{name:"이 근거를 DFD에서 보기"}).click();
    await mapPanel.locator('[data-flow-id="' + data.frame_flow + '"].path-used').waitFor();
    assert.equal(await mapPanel.locator(".path-used[data-flow-id]").count(), 1);
    await mapPanel.getByRole("button",{name:"전체 목표 보기"}).click();
    await mapPanel.locator('[data-flow-id="bus1"].path-used').waitFor();
    const repeated = await fetchResult(() => page.locator("[data-recalculate]").click());
    assert.deepEqual(repeated.runs, data.runs);
    await page.locator(".wordmark").click();
    await page.locator(".scope-summary").waitFor();
    assert.equal(await page.evaluate(() => localStorage.getItem("satval.v2.project")), draft);
    // A two-derivation rendering fixture. The real mission's single derivation must not be presented as OR.
    const exampleWeight = (id, weight) => ({
      id, steps: [{id:"검토 항목", weights:{low:weight, med:weight, high:weight}}], coverage:null, issues:[],
    });
    const sample = {
      ...data,
      priority: {goal:"검토 목표", without_entry:0, impact:null, message:null, paths:[
        exampleWeight("review_a", .3), exampleWeight("review_b", .7), exampleWeight("review_c", .7),
        {...exampleWeight("review_d", .9), issues:["검토 자료 미입력"]},
      ]},
      graph: {reachable:true,goal_id:1,
        nodes:[
          {id:1,kind:"OR",label:"goal"}, {id:2,kind:"AND",label:"첫 번째 검사"},
          {id:3,kind:"AND",label:"두 번째 검사"}, {id:4,kind:"LEAF",label:"설계 검토 기록"},
          {id:5,kind:"LEAF",label:"별도 검토 기록"}
        ],
        edges:[{from:1,to:2},{from:1,to:3},{from:2,to:4},{from:3,to:5}]}
    };
    await page.route("**/api/v2/examples/operational-proof", r => r.fulfill({json:sample}));
    await page.goto(new URL("?example=operational-proof", base).href);
    const alternatives = inspector.locator("section").filter({has:page.getByRole("heading",{name:/대안 경로 \(OR\).*2개 중 하나/})});
    await alternatives.waitFor();
    assert.equal(await alternatives.getByRole("button").count(), 2);
    await alternatives.getByRole("button",{name:/두 번째 검사/}).click();
    assert.match(await inspector.innerText(), /별도 검토 기록/);
    assert.doesNotMatch(await inspector.innerText(), /설계 검토 기록/);
    await page.getByRole("tab",{name:"경로 우선순위"}).click();
    const rankingRows = page.getByRole("tabpanel",{name:"경로 우선순위"}).locator("tbody tr");
    await rankingRows.last().waitFor();
    assert.deepEqual(await rankingRows.locator("td:first-child").allTextContents(), ["1위","1위","3위","보류"]);
    assert.deepEqual(await rankingRows.locator("summary").allTextContents(), ["경로 2","경로 3","경로 1","경로 4"]);
    console.log("Verified ranking order, shared ranks and insufficient evidence on the rendering fixture.");
    console.log("Verified live baseline, individual entry/uplink ablations, both proof branches, repeat run and draft isolation.",
      data.graph.nodes.length, "nodes,", data.graph.edges.length, "edges");
  } finally {
    await browser.close();
  }
})().catch((error) => { console.error(error); process.exitCode = 1; });

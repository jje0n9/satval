// Opt-in: start SatVAL first. Set SATVAL_PLAYWRIGHT_MODULE if Playwright is external.
const { chromium } = require(process.env.SATVAL_PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    await page.goto('http://127.0.0.1:8765');
    await page.getByText('RF 안테나 지향: 미검사 · 기존 이득 사용', { exact: true }).waitFor();
    const selectHost = async label => {
      await page.getByRole('button', { name: label, exact: true }).click();
      await page.getByRole('button', { name: '물리 설정', exact: true }).click();
    };
    const save = async () => {
      const edited = page.waitForResponse(r => r.url().endsWith('/api/project/edit'));
      const physical = page.waitForResponse(async r => {
        if (!r.url().endsWith('/api/project/physical')) return false;
        const saved = await (await edited).json();
        return r.status() !== 200 || (await r.json()).fingerprint === saved.physical_key;
      }, { timeout: 60000 });
      await page.getByRole('button', { name: '설정 적용', exact: true }).click();
      const response = await edited;
      assert.equal(response.status(), 200);
      const calculated = await physical;
      assert.equal(calculated.status(), 200, await calculated.text());
      return { view: await response.json(), report: (await calculated.json()).rf_pointing };
    };
    await selectHost('위성 A');
    await page.getByText('RF 안테나 지향 · 선택 사항', { exact: true }).click();
    assert.equal(await page.getByLabel('안테나 방향', { exact: true }).inputValue(), 'none');
    await page.getByLabel('안테나 방향', { exact: true }).selectOption('nadir');
    assert.equal(await page.getByLabel('전체 반전력 빔 폭', { exact: true }).isVisible(), false);
    let state = await save();
    assert.equal(state.report.hosts.find(h => h.id === 'sat_main').antenna.mode, 'nadir');
    await page.getByLabel('안테나 방향', { exact: true }).selectOption('target');
    const choices = await page.getByLabel('안테나 추적 대상').locator('option').evaluateAll(els => els.map(e => e.value));
    assert(choices.includes('mission_gs') && choices.includes('red_team') && !choices.includes('sat_main'));
    await page.getByLabel('안테나 추적 대상').selectOption('mission_gs');
    await page.getByText('빔 패턴 세부 설정', { exact: true }).click();
    await page.getByLabel('전체 반전력 빔 폭', { exact: true }).fill('0');
    assert.equal(await page.getByLabel('전체 반전력 빔 폭', { exact: true }).evaluate(e => e.checkValidity()), false);
    await page.getByLabel('전체 반전력 빔 폭', { exact: true }).fill('40');
    state = await save();
    assert.equal(state.report.hosts.find(h => h.id === 'sat_main').antenna.beamwidth_deg, 40);
    await page.reload();
    await selectHost('위성 A');
    assert.equal(await page.getByLabel('안테나 방향', { exact: true }).inputValue(), 'target');
    assert.equal(await page.getByLabel('안테나 추적 대상').inputValue(), 'mission_gs');
    await selectHost('임무 지상국');
    await page.getByText('RF 안테나 지향 · 선택 사항', { exact: true }).click();
    assert.equal(await page.getByLabel('안테나 방향', { exact: true }).locator('option[value="nadir"]').count(), 0);
    await page.getByLabel('안테나 방향', { exact: true }).selectOption('target');
    await page.getByLabel('안테나 추적 대상').selectOption('sat_main');
    state = await save();
    assert.equal(state.report.hosts.filter(h => h.antenna).length, 2);
    await page.getByText('RF 안테나 지향: 2개 자산에 적용', { exact: true }).click();
    const output = path.resolve(__dirname, '../../examples/output/rf_pointing/browser');
    fs.mkdirSync(output, { recursive: true });
    await page.locator('.settings-form').evaluate(e => e.scrollIntoView({ block: 'start' }));
    await page.screenshot({ path: path.join(output, 'pointing-settings.png'), fullPage: true });
    // Reset only this isolated browser's satellite setting; other host stays set.
    await selectHost('위성 A');
    await page.getByLabel('안테나 방향', { exact: true }).selectOption('none');
    state = await save();
    assert.equal(state.report.hosts.find(h => h.id === 'sat_main').antenna, null);
    assert.equal(state.report.hosts.filter(h => h.antenna).length, 1);
    await page.getByRole('button', { name: '위협 분석', exact: true }).click();
    const started = page.waitForResponse(r => r.url().endsWith('/api/analyses') && r.request().method() === 'POST');
    await page.getByRole('button', { name: '분석 실행', exact: true }).click();
    const job = await (await started).json();
    const response = await page.waitForResponse(r => r.url().endsWith(`/api/analyses/${job.id}/result`), { timeout: 60000 });
    assert.equal(response.status(), 200);
    const result = await response.json();
    assert.equal(result.rf_pointing.hosts.filter(h => h.antenna).length, 1);
    assert(result.paths.length > 0 && result.threats.length > 0);
    await page.getByText('RF 안테나 지향: 1개 자산에 적용', { exact: true }).waitFor();
    assert.deepEqual(errors, []);
    fs.writeFileSync(path.join(output, 'verification.json'), JSON.stringify({ passed: true,
      checks: ['legacy default', 'nadir computation', 'target choices', 'advanced fields optional',
        'invalid beamwidth blocked', 'save and reload', 'no nadir for ground', 'computed report',
        'reset preserves other hosts', 'web analysis result with pointing evidence'],
      analysis: { id: job.id, threats: result.threats.length, paths: result.paths.length }, browser_errors: errors }, null, 2));
    console.log('RF pointing browser checks passed');
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });

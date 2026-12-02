/* Optional development test: Node + Playwright/Chromium, never a runtime dependency.
 * Exercises the real static UI against a controlled API fixture, not real disks/clouds.
 */
'use strict';
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs/promises');
const path = require('node:path');
const { chromium } = require(require.resolve('playwright', {
  paths: [process.env.CODEX_PRIMARY_RUNTIME_NODE_MODULES || '', process.cwd()]
}));
const root = path.resolve(__dirname, '../src/offlinewerk/static');
const token = 'fixture-local-session';
const model = {
  configured: false,
  available: false,
  source: { id: 'fixture-wiki', title: 'Wikipedia <img src=x onerror=alert(1)>', kind: 'zim', provider: 'https', enabled: false, installed: false },
  world: { provider: 'CoMaps', series: 'fixture-series', version: null, active_path: null, previous_path: null, compatible: false, compatibility_reason: 'Passende CoMaps-Installation fehlt.', file_count: 0, count: 0, missing_count: 0, total_bytes: 0, present_bytes: 0, missing_bytes: 0, downloaded_count: 0, downloaded_bytes: 0, plan: null, ready: false },
  navigationStarts: 0,
  disksOpens: 0,
  cloudConfigOpens: 0,
  profiles: [],
  job: { running: false },
  healthChecks: 0,
  received: []
};
const json = (response, status, data) => {
  response.writeHead(status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
  response.end(JSON.stringify(data));
};
const server = http.createServer(async (request, response) => {
  try {
    const url = new URL(request.url, 'http://localhost');
    if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/files/')) {
      assert.equal(request.headers['x-offlinewerk-token'], token, 'Every data request must carry the session header');
      model.received.push({ path: url.pathname, method: request.method });
      let payload = '';
      for await (const chunk of request) payload += chunk;
      const body = payload ? JSON.parse(payload) : {};
      if (url.pathname === '/api/status') return json(response, 200, {
        version: 'test-fixture', configured: model.configured,
        storage: { available: model.available, mount_path: '/media/offline-data', filesystem_uuid: 'fixture-uuid', total_bytes: 2e12, free_bytes: 1.8e12 },
        tools: [{ id: 'rclone', name: 'rclone', available: true }, { id: 'kiwix', name: 'Kiwix', available: true }],
        job: model.job, last_update: model.source.last_success
      });
      if (url.pathname === '/api/volumes') return json(response, 200, { volumes: [
        { mount_path: '/', filesystem_uuid: 'system', fstype: 'ext4', writable: true, eligible: false, label: 'Systemplatte', reason: 'Systempartition' },
        { mount_path: '/media/offline-data', filesystem_uuid: 'fixture-uuid', fstype: 'ext4', writable: true, eligible: true, label: 'Datenplatte', size_bytes: 2e12, free_bytes: 1.8e12 }
      ] });
      if (url.pathname === '/api/setup/open-disks') {
        assert.deepEqual(body, {});
        model.disksOpens += 1;
        return json(response, 202, { accepted: true });
      }
      if (url.pathname === '/api/cloud/configure') {
        assert.deepEqual(body, {});
        assert.equal(model.available, true);
        model.cloudConfigOpens += 1;
        return json(response, 202, { accepted: true });
      }
      if (url.pathname === '/api/setup') {
        assert.deepEqual(body, { mount_path: '/media/offline-data', filesystem_uuid: 'fixture-uuid' });
        model.configured = model.available = true;
        return json(response, 200, { ok: true });
      }
      if (url.pathname === '/api/catalog') return json(response, 200, { sources: [model.source] });
      if (url.pathname === '/api/inventory') return json(response, 200, { items: [model.source], total_bytes: 0 });
      if (url.pathname === '/api/world') return json(response, 200, model.world);
      if (url.pathname === '/api/world/plan') {
        assert.deepEqual(body, {});
        model.job = { running: true, kind: 'world-plan', started_at: new Date().toISOString() };
        setTimeout(() => {
          model.world.plan = { version: 'fixture-v1', series: 'fixture-series', file_count: 3, total_bytes: 3072, manifest_sha256: 'a'.repeat(64), created_at: new Date().toISOString() };
          Object.assign(model.world, { file_count: 3, missing_count: 3, total_bytes: 3072, missing_bytes: 3072 });
          model.job = { ...model.job, running: false, result: { ok: true } };
        }, 600);
        return json(response, 202, { accepted: true });
      }
      if (url.pathname === '/api/world/update') {
        assert.deepEqual(body, {});
        assert.ok(model.world.plan);
        model.job = { running: true, kind: 'world-update', started_at: new Date().toISOString() };
        setTimeout(() => {
          Object.assign(model.world, { version: 'fixture-v1', active_path: '/media/offline-data/offlinewerk/maps/world/fixture-v1', previous_path: '/media/offline-data/offlinewerk/maps/world/fixture-v0', count: 3, missing_count: 0, present_bytes: 3072, missing_bytes: 0, downloaded_count: 3, downloaded_bytes: 3072, last_success: new Date().toISOString() });
          model.job = { ...model.job, running: false, result: { ok: true } };
        }, 600);
        return json(response, 202, { accepted: true });
      }
      if (url.pathname === '/api/world/rollback') {
        assert.deepEqual(body, {});
        model.job = { running: true, kind: 'world-rollback', started_at: new Date().toISOString() };
        setTimeout(() => {
          Object.assign(model.world, { version: 'fixture-v0', active_path: '/media/offline-data/offlinewerk/maps/world/fixture-v0', previous_path: '/media/offline-data/offlinewerk/maps/world/fixture-v1' });
          model.job = { ...model.job, running: false, result: { ok: true } };
        }, 600);
        return json(response, 202, { accepted: true });
      }
      if (url.pathname === '/api/navigation/open') {
        assert.deepEqual(body, {});
        assert.equal(model.world.ready, true);
        model.navigationStarts += 1;
        return json(response, 200, { ok: true });
      }
      if (url.pathname === '/api/sources') {
        Object.assign(model.source, body);
        return json(response, 200, model.source);
      }
      if (url.pathname === '/api/update') {
        model.job = { running: true, kind: 'content', started_at: new Date().toISOString() };
        setTimeout(() => {
          Object.assign(model.source, { installed: true, active_version: '1234567890abcdef', previous_version: 'fedcba0987654321', size_bytes: 1024, last_success: new Date().toISOString() });
          model.job = { ...model.job, running: false, result: { results: [{ id: model.source.id, status: 'updated' }] } };
        }, 600);
        return json(response, 202, { accepted: true });
      }
      if (url.pathname === '/api/rollback') {
        [model.source.active_version, model.source.previous_version] = [model.source.previous_version, model.source.active_version];
        return json(response, 200, { ok: true });
      }
      if (url.pathname === '/api/cloud') {
        if (request.method === 'POST') model.profiles.push(body);
        return json(response, 200, { profiles: model.profiles, config_present: true });
      }
      if (url.pathname === '/api/files') return json(response, 200, { path: url.searchParams.get('path'), entries: [
        { name: 'lesen.txt', path: 'work/lesen.txt', is_dir: false, size_bytes: 5 },
        { name: 'gross.zim', path: 'work/gross.zim', is_dir: false, size_bytes: 1024 ** 3 }
      ] });
      if (url.pathname === '/files/work/lesen.txt') {
        response.writeHead(200, { 'Content-Type': 'application/octet-stream', 'Content-Length': 5 });
        return response.end('hallo');
      }
      if (url.pathname === '/api/health') {
        model.healthChecks += 1;
        return json(response, 200, { ready: false, summary: 'Karten fehlen noch.', checks: [{ name: 'Datenträger', ok: true, message: 'Verfügbar' }, { name: 'Karten', ok: false, message: 'Kein Kartenmaterial installiert.' }] });
      }
      return json(response, 404, { error: 'Fixture endpoint not defined.' });
    }
    let filename = url.pathname === '/' ? 'index.html' : url.pathname.replace(/^\/(?:static\/)?/, '');
    if (!['index.html', 'app.js', 'style.css'].includes(filename)) {
      response.writeHead(404);
      return response.end();
    }
    const content = await fs.readFile(path.join(root, filename));
    response.writeHead(200, { 'Content-Type': filename.endsWith('.html') ? 'text/html' : filename.endsWith('.js') ? 'text/javascript' : 'text/css' });
    response.end(content);
  } catch (error) { json(response, 500, { error: error.message }); }
});

(async () => {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = 'http://127.0.0.1:' + server.address().port;
  let executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE;
  if (!executablePath) {
    try { await fs.access('/usr/bin/chromium'); executablePath = '/usr/bin/chromium'; } catch (_) { /* Use Playwright-managed browser. */ }
  }
  const browser = await chromium.launch({ headless: true, executablePath, args: ['--no-sandbox'] });
  try {
    const context = await browser.newContext({ viewport: { width: 1366, height: 768 }, acceptDownloads: true });
    const page = await context.newPage();
    const errors = [];
    const foreign = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('request', request => { if (!request.url().startsWith(origin) && !request.url().startsWith('blob:')) foreign.push(request.url()); });
    await page.goto(origin);
    await page.locator('#auth-panel').waitFor({ state: 'visible' });
    assert.equal(model.received.length, 0, 'No data request before authentication');
    await page.goto(origin + '/#token=' + token);
    await page.locator('#view-setup').waitFor({ state: 'visible' });
    assert.equal(await page.title(), 'OfflineWerk · Lokale Zentrale');
    await page.getByText('Datenplatte', { exact: true }).last().waitFor();
    assert.equal(new URL(page.url()).hash, '', 'Bootstrap token is removed from the URL');
    assert.equal(await page.locator('input[name="volume"]').first().isDisabled(), true, 'System partition cannot be selected');
    await page.locator('#open-disks').click();
    await page.waitForFunction(() => document.getElementById('notice-message').textContent.includes('Laufwerksverwaltung'));
    assert.equal(model.disksOpens, 1, 'Disk management can be opened before a data disk is registered');
    await page.locator('input[name="volume"]').last().check();
    assert.equal(await page.locator('#setup-submit').isDisabled(), true, 'Registration requires explicit chosen disk confirmation');
    await page.locator('#setup-confirm').check();
    await page.locator('#setup-submit').click();
    await page.locator('#view-library').waitFor({ state: 'visible' });
    await page.locator('.source-card').first().waitFor();
    assert.equal(await page.locator('#open-knowledge').getAttribute('aria-disabled'), 'true', 'Knowledge reader is unavailable without an installed archive');
    assert.equal(await page.locator('.source-card img').count(), 0, 'Source labels are never interpreted as HTML');
    assert.ok(await page.locator('.source-card').first().innerText().then(value => value.includes('<img src=x onerror=alert(1)>')));
    await page.locator('.source-card input[type="checkbox"]').check();
    await page.waitForFunction(() => !document.getElementById('update-content').disabled);
    await page.locator('#update-content').click();
    await page.waitForFunction(() => document.getElementById('job-title').textContent.includes('läuft'));
    assert.equal(await page.locator('#update-content').isDisabled(), true, 'Content controls are blocked while a job runs');
    await page.waitForFunction(() => document.querySelector('.source-card').textContent.includes('Offline verfügbar'), { timeout: 10000 });
    assert.equal(await page.locator('#open-knowledge').getAttribute('aria-disabled'), 'false', 'Installed knowledge archives expose the local reader');
    page.once('dialog', dialog => dialog.accept());
    await page.getByRole('button', { name: 'Vorversion', exact: true }).click();
    await page.waitForFunction(() => document.querySelector('.source-card').textContent.includes('fedcba0987654321'));
    assert.equal(await page.locator('#world-update').isDisabled(), true, 'World download requires a checked plan');
    assert.equal(await page.locator('#world-open').isDisabled(), true, 'World navigation is not offered before readiness');
    await page.locator('#world-plan').click();
    await page.waitForFunction(() => document.getElementById('job-title').textContent.includes('Weltarchiv-Planprüfung'));
    await page.waitForFunction(() => !document.getElementById('world-update').disabled);
    assert.ok((await page.locator('#world-plan-heading').innerText()).includes('fixture-v1'));
    assert.equal(await page.locator('#world-plan-count').innerText(), '3');
    await page.locator('#world-update').click();
    await page.waitForFunction(() => document.getElementById('job-title').textContent.includes('Weltarchiv-Download'));
    assert.equal(await page.locator('#world-plan').isDisabled(), true, 'World controls are blocked while a job runs');
    await page.waitForFunction(() => document.getElementById('world-progress-label').textContent.includes('3 von 3'));
    assert.equal(await page.locator('#world-open').isDisabled(), true, 'Complete prepared files do not imply a compatible ready archive');
    assert.equal(await page.locator('#world-badge.badge-good').count(), 0, 'No ready label before backend confirmation');
    Object.assign(model.world, { ready: true, compatible: true, compatibility_reason: 'Kompatible geprüfte Laufzeit.' });
    await page.locator('#refresh-all').click();
    await page.waitForFunction(() => !document.getElementById('world-open').disabled);
    await page.locator('#world-open').click();
    await page.waitForFunction(() => document.getElementById('notice-message').textContent.includes('Startauftrag'));
    assert.equal(model.navigationStarts, 1, 'Navigation starts only through the authenticated API');
    page.once('dialog', dialog => dialog.accept());
    await page.locator('#world-rollback').click();
    await page.waitForFunction(() => document.getElementById('job-title').textContent.includes('Weltarchiv-Versionswechsel'));
    assert.equal(await page.locator('#world-open').isDisabled(), true, 'Asynchronous archive rollback blocks navigation until verified');
    await page.waitForFunction(() => document.getElementById('world-active-heading').textContent.includes('fixture-v0'));
    await page.screenshot({ path: '/tmp/offlinewerk-ui-world-desktop.png', fullPage: true });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth), false, 'World dashboard fits the desktop viewport');
    await page.setViewportSize({ width: 390, height: 844 });
    await page.screenshot({ path: '/tmp/offlinewerk-ui-world-mobile.png', fullPage: true });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth), false, 'World dashboard fits a small viewport');
    await page.setViewportSize({ width: 1366, height: 768 });
    await page.locator('[data-view="cloud"]').click();
    await page.locator('#configure-cloud').click();
    await page.waitForFunction(() => document.getElementById('notice-message').textContent.includes('Cloud-Anmeldeassistenten'));
    assert.equal(model.cloudConfigOpens, 1, 'Cloud configuration starts through the authenticated desktop endpoint');
    await page.locator('#cloud-id').fill('dokumente');
    await page.locator('#cloud-label').fill('Meine Dokumente');
    await page.locator('#cloud-remote').fill('mein-drive:Dokumente');
    await page.locator('#cloud-form button[type="submit"]').click();
    await page.locator('#cloud-profiles h3').waitFor();
    assert.equal(model.profiles[0].remote, 'mein-drive:Dokumente');
    await page.locator('[data-view="files"]').click();
    await page.getByRole('button', { name: 'Herunterladen ↓' }).waitFor();
    const downloadPromise = page.waitForEvent('download');
    await page.getByRole('button', { name: 'Herunterladen ↓' }).click();
    const download = await downloadPromise;
    assert.equal(download.suggestedFilename(), 'lesen.txt');
    await page.getByRole('button', { name: 'Lokalen Pfad zeigen' }).click();
    assert.equal(await page.locator('#file-local-path-text').innerText(), '/media/offline-data/offlinewerk/work/gross.zim');
    assert.equal(model.received.some(value => value.path === '/files/work/gross.zim'), false, 'Large files are not pulled through browser memory');
    await page.locator('[data-view="health"]').click();
    await page.getByText('Karten fehlen noch.').waitFor();
    assert.equal(await page.locator('#health-summary.good').count(), 0, 'Missing content is not called ready');
    await page.locator('[data-view="overview"]').click();
    await page.screenshot({ path: '/tmp/offlinewerk-ui-desktop.png', fullPage: true });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth), false, 'Desktop has no horizontal page overflow');
    await page.setViewportSize({ width: 390, height: 844 });
    await page.screenshot({ path: '/tmp/offlinewerk-ui-mobile.png', fullPage: true });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth), false, 'Mobile has no horizontal page overflow');
    model.available = false;
    await page.locator('#refresh-all').click();
    await page.waitForFunction(() => document.getElementById('stat-storage').textContent === 'Nicht verfügbar');
    await page.locator('[data-view="library"]').click();
    assert.equal(await page.locator('#update-content').isDisabled(), true, 'Missing HDD disables mutations');
    assert.equal(await page.locator('#open-knowledge').getAttribute('aria-disabled'), 'true', 'Missing data disk disables the knowledge link');
    assert.deepEqual(errors, [], 'No uncaught browser errors');
    assert.deepEqual(foreign, [], 'No external browser requests');
    await context.close();
    console.log(JSON.stringify({ result: 'passed', groups: ['authentication', 'storage', 'sources', 'versions', 'world-plan', 'world-readiness', 'navigation', 'world-rollback', 'cloud', 'files', 'health', 'responsive-layout', 'offline-assets'], browser: await browser.version(), screenshots: ['/tmp/offlinewerk-ui-desktop.png', '/tmp/offlinewerk-ui-mobile.png', '/tmp/offlinewerk-ui-world-desktop.png', '/tmp/offlinewerk-ui-world-mobile.png'] }, null, 2));
  } finally {
    await browser.close();
    await new Promise(resolve => server.close(resolve));
  }
})().catch(error => { console.error(error); server.close(); process.exitCode = 1; });

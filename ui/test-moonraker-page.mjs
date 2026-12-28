import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const html = await readFile(new URL('../src/flashforgecontrol/index.html', import.meta.url), 'utf8');
const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || (process.platform === 'darwin' ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' : '/usr/bin/google-chrome'), args: ['--use-mock-keychain', '--password-store=basic']});
const page = await browser.newPage();
const errors = [], external = [];
page.on('pageerror', e => errors.push(e.message));
await page.route('**/*', route => route.request().url() === 'http://example.test/' ? route.fulfill({contentType: 'text/html', body: html}) : (external.push(route.request().url()), route.abort()));
await page.addInitScript(() => {
  let receive, printer;
  const messages = [];
  window.testMessages = messages;
  window.orca = {onMessage(fn) { receive = fn; }, postMessage(m) {
    messages.push(m);
    let result;
    if (m.type === 'hello') result = {printers: [], active: ''};
    if (m.type === 'save') { printer = {id: 'moon', name: m.name, kind: m.kind, port: m.port, commands: false}; result = {printers: [printer], active: 'moon'}; }
    if (m.type === 'refresh') result = {model: '', status: 'printing', file: 'part.gcode', progress: 42, slots: [{id: 1, material: 'PLA', color: '#FFFFFF', present: true, active: false}, {id: 2, material: '', color: '', present: null, active: false}, {id: 5, material: 'PETG', color: '#FF0000', present: true, active: true}], temperatures: [{label: 'Tool 2', current: 214, target: 220, active: true}]};
    if (m.type === 'refresh') result.station_count = 8;
    if (m.type === 'project') result = {status: 'ok', slots: [{slot: 1, material: 'PETG', color: '#FF0000'}]};
    const error = m.type === 'refresh' && window.deny ? 'moonDenied' : undefined;
    setTimeout(() => receive({type: 'reply', id: m.id, result, error}), 0);
  }};
});
try {
  await page.goto('http://example.test/');
  await page.getByRole('button', {name: 'Add printer'}).click();
  await page.getByLabel('Serial number').fill('unused-serial');
  await page.getByLabel('Check code').fill('unused-code');
  await page.getByLabel('Connection type').selectOption('moonraker');
  assert.equal(await page.getByLabel('Serial number').count(), 0);
  await page.getByLabel('Name', {exact: true}).fill('Moon');
  await page.getByLabel('Private IPv4 address').fill('10.1.2.4');
  await page.getByLabel('Moonraker port').fill('7126');
  await page.getByRole('button', {name: 'Save printer'}).click();
  await page.getByText('part.gcode').waitFor();
  const messages = await page.evaluate(() => window.testMessages);
  const save = messages.find(m => m.type === 'save');
  assert.equal(save.kind, 'moonraker'); assert.equal(save.port, 7126);
  assert.ok(!('serial' in save) && !('code' in save));
  assert.equal(await page.getByText('PETG').count(), 1);
  await page.getByRole('button', {name: 'Read project filaments'}).click();
  await page.getByText('Same material and RGB · A5').waitFor();
  // Z-Mod's physical IFS positions keep their own numbers, gaps included.
  assert.deepEqual(await page.locator('.slots').first().locator('.slot-title').evaluateAll(t => t.map(e => e.textContent.replace(/\s+/g, ' ').trim())), ['Position A1', 'Position A2', 'Position A5']);
  await page.getByText('· In use', {exact: true}).waitFor();
  assert.equal(await page.getByRole('button', {name: /Load files|Pause|Resume|Stop|Camera|Snapshot|chamber light/i}).count(), 0);
  await page.getByRole('button', {name: 'Edit printer'}).click();
  assert.ok(await page.getByLabel('Connection type').isDisabled());
  assert.equal(await page.getByLabel('Moonraker port').inputValue(), '7126');
  await page.getByLabel('Moonraker port').fill('7127');
  await page.evaluate(() => { window.deny = true; });
  await page.getByRole('button', {name: 'Save printer'}).click();
  await page.getByText(/Moonraker denied access/).waitFor();
  const edit = await page.evaluate(() => window.testMessages.filter(m => m.type === 'save').at(-1));
  assert.equal(edit.printer, 'moon');
  assert.equal(edit.port, 7127);
  assert.equal(edit.host, '');
  await page.evaluate(() => { window.deny = false; });
  await page.getByRole('button', {name: 'Retry'}).click();
  await page.getByText('part.gcode').waitFor();
  assert.equal((await page.evaluate(() => window.testMessages)).some(m => ['files', 'camera', 'commands', 'prepare_command', 'confirm_command'].includes(m.type)), false);
  assert.deepEqual(errors, []); assert.deepEqual(external, []);
  console.log('Moonraker page passed');
} finally { await browser.close(); }

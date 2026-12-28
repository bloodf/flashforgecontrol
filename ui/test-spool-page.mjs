// Spooler stock beside the station slots, read only, in both languages and on a narrow window.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const html = await readFile(new URL('../src/flashforgecontrol/index.html', import.meta.url), 'utf8');
const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || (process.platform === 'darwin' ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' : '/usr/bin/google-chrome'), args: ['--use-mock-keychain', '--password-store=basic']});
const page = await browser.newPage({viewport: {width: 360, height: 780}});
const errors = [], external = [];
page.on('pageerror', e => errors.push(e.message));
await page.route('**/*', route => route.request().url() === 'http://example.test/' ? route.fulfill({contentType: 'text/html', body: html}) : (external.push(route.request().url()), route.abort()));
await page.addInitScript(() => {
  let receive;
  const messages = [];
  window.testMessages = messages;
  window.spools = {state: 'ok', plugin: 'flashforgecontrol', family: 'flashforge-lan', port: 8898, slots: [
    {slot: 2, spool: {id: 7, name: 'Generic PLA Matte Red with a long Spoolman name', remaining: 640.4}},
    {slot: 3, reason: 'colour'},
    {slot: 9, reason: 'no_slot'},
  ]};
  window.stage = {action: 0, step: 0, slot: null, label: 'idle', held: false};
  window.model = 'AD5X';
  window.orca = {onMessage(fn) { receive = fn; }, postMessage(m) {
    messages.push(m);
    let result;
    if (m.type === 'hello') result = {printers: [{id: 'one', name: 'Bench', commands: false}], active: 'one'};
    if (m.type === 'refresh') result = {model: window.model, status: 'ready', file: '', slots: [
      {id: 1, material: 'PETG', color: '#4CAAF8', present: true, active: false},
      {id: 2, material: 'PLA', color: '#F82D29', present: true, active: true},
      {id: 3, material: 'PLA', color: '#2E54DD', present: true, active: false},
      {id: 4, material: '', color: '', present: false, active: false},
    ], station: window.stage.held ? '' : window.model === 'AD5X' ? 'IFS' : 'Material station', station_stage: window.stage, temperatures: [], spools: window.spools};
    setTimeout(() => { receive({type: 'reply', id: m.id, result}); if (m.type === 'refresh') window.replies = (window.replies || 0) + 1; }, 0);
  }};
});
// Each slot card's title as a screen reader hears it, the visible label alone, and the spool line in the same card.
const cards = () => page.locator('.slots').first().locator('li').evaluateAll(items => items.map(li => {
  const title = li.querySelector('.slot-title');
  const hidden = title.querySelector('.sr-only');
  return {heard: title.textContent.replace(/\s+/g, ' ').trim(), shown: hidden ? title.innerText.replace(hidden.innerText, '').trim() : title.innerText.trim(),
    clipped: !hidden || getComputedStyle(hidden).position === 'absolute', spool: li.querySelector('.spool b')?.textContent || ''};
}));
const overflow = () => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
const refresh = async () => {
  const before = await page.evaluate(() => window.replies || 0);
  await page.getByRole('button', {name: /^(Refresh|Atualizar)$/}).click();
  await page.waitForFunction(n => (window.replies || 0) > n, before);
  await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
};
try {
  await page.goto('http://example.test/');
  const slots = page.locator('.slots').first();
  await slots.getByText('Spool #7').waitFor();
  await slots.getByText('Generic PLA Matte Red with a long Spoolman name').waitFor();
  await slots.getByText('640 g').waitFor();
  // The IFS card names its physical position A2, and the spool's own Spoolman ID stays #7 in that card only.
  assert.deepEqual(await cards(), [
    {heard: 'Position A1', shown: 'A1', clipped: true, spool: ''},
    {heard: 'Position A2', shown: 'A2', clipped: true, spool: 'Spool #7'},
    {heard: 'Position A3', shown: 'A3', clipped: true, spool: ''},
    {heard: 'Position A4', shown: 'A4', clipped: true, spool: ''},
  ]);
  assert.equal(await slots.getByText(/^\s*#[0-9]+\s*$/).count(), 0);
  await slots.getByText('Color differs from the printer').waitFor();
  await page.getByText('Position A9: The printer doesn\'t report this position').waitFor();
  await page.getByText('“Bench A1” to “Bench A16”', {exact: false}).waitFor();
  assert.equal(await page.getByText(/Station code|readings held/).count(), 0);
  assert.ok(await overflow() <= 0, 'narrow layout scrolls sideways');

  await page.evaluate(() => { window.spools = {...window.spools, slots: [{slot: 2, spool: {id: 7, name: 'Matte Red', remaining: 12}}]}; });
  await refresh();
  await slots.getByText('12 g').waitFor();
  assert.equal(await page.getByText('Position A9').count(), 0);
  await page.evaluate(() => { window.spools = {...window.spools, slots: []}; });
  await refresh();
  assert.equal(await slots.getByText('Spool #7').count(), 0);

  await page.evaluate(() => { window.spools = {...window.spools, family: 'flashforge-moonraker', slots: [{slot: 2, spool: {id: 7, name: 'Wrong', remaining: 1}}]}; });
  await refresh();
  assert.equal(await page.getByText('Wrong').count(), 0);

  for (const [state, text] of [['stale', /more than 2 minutes old/], ['name_conflict', /unique name in Spoolman/],
    ['not_spoolman', /isn't Spoolman/], ['changed', /changed during the reading/], ['absent', /isn't running in this OrcaSlicer/]]) {
    await page.evaluate(s => { window.spools = {state: s, plugin: 'flashforgecontrol', family: 'flashforge-lan', port: 8898, slots: []}; }, state);
    await refresh();
    await page.getByText(text).waitFor();
  }
  assert.equal(await page.getByText('“Bench A1”', {exact: false}).count(), 0);

  await page.evaluate(() => { window.stage = {action: 1, step: 2, slot: 3, label: 'load', held: true}; });
  await refresh();
  await page.getByText('Station readings held while the station reports an operation: Loading (stateAction=1 · stateStep=2 · load slot 3)').waitFor();
  await page.evaluate(() => { window.stage = {action: 4, step: 0, slot: null, label: '', held: false}; });
  await refresh();
  await page.getByText('Station code: No documented meaning (stateAction=4 · stateStep=0)').waitFor();
  assert.equal(await page.getByText(/calibrat/i).count(), 0);
  await page.evaluate(() => { window.stage = {action: null, step: null, slot: null, label: '', held: true}; });
  await refresh();
  await page.getByText('(stateAction=not reported · stateStep=not reported)', {exact: false}).waitFor();
  // Held readings keep the IFS letters: the slots are still the same physical positions.
  assert.deepEqual((await cards()).map(c => c.shown), ['A1', 'A2', 'A3', 'A4']);
  // A Creator 5 material station is not an IFS: its slots keep their own numbers, while the Spoolman location stays A<n>.
  await page.evaluate(() => { window.model = 'Creator 5 Pro'; window.stage = {action: 0, step: 0, slot: null, label: '', held: false};
    window.spools = {state: 'ok', plugin: 'flashforgecontrol', family: 'flashforge-lan', port: 8898, slots: [{slot: 2, spool: {id: 7, name: 'Matte Red', remaining: 12}}, {slot: 9, reason: 'no_slot'}]}; });
  await refresh();
  assert.deepEqual((await cards()).map(c => [c.heard, c.spool]), [['Position #1', ''], ['Position #2', 'Spool #7'], ['Position #3', ''], ['Position #4', '']]);
  await page.getByText('Position A9: The printer doesn\'t report this position').waitFor();
  await page.evaluate(() => { window.model = 'AD5X'; });

  await page.getByLabel('Language').selectOption('pt');
  await page.evaluate(() => { window.spools = {state: 'ok', plugin: 'flashforgecontrol', family: 'flashforge-lan', port: 8898, slots: [{slot: 2, spool: {id: 7, name: 'Vermelho', remaining: 1234}}, {slot: 3, reason: 'duplicate'}]}; window.stage = {action: 2, step: 4, slot: 1, label: 'unload', held: true}; });
  await refresh();
  await slots.getByText('1.234 g').waitFor();
  await slots.getByText('Bobina #7').waitFor();
  assert.deepEqual((await cards()).map(c => [c.heard, c.shown, c.spool]), [
    ['Posição A1', 'A1', ''], ['Posição A2', 'A2', 'Bobina #7'], ['Posição A3', 'A3', ''], ['Posição A4', 'A4', '']]);
  await slots.getByText('Mais de uma bobina tem esta localização').waitFor();
  await page.getByText('Leituras da estação retidas enquanto a estação informa uma operação: Descarregando (stateAction=2 · stateStep=4 · posição em carga 1)').waitFor();
  await page.getByText('“Bench A1” a “Bench A16”', {exact: false}).waitFor();
  assert.ok(await overflow() <= 0, 'narrow layout scrolls sideways in Portuguese');

  const sent = await page.evaluate(() => window.testMessages.map(m => m.type));
  assert.deepEqual([...new Set(sent)].sort(), ['hello', 'refresh']);
  assert.deepEqual(errors, []); assert.deepEqual(external, []);
  console.log('Spool page passed');
} finally { await browser.close(); }

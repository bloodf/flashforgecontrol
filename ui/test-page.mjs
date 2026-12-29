import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { chromium } from "playwright-core";

const html = await readFile(
  new URL("../src/flashforgecontrol/index.html", import.meta.url),
  "utf8",
);
const browser = await chromium.launch({
  executablePath:
    process.env.CHROME_PATH ||
    (process.platform === "darwin"
      ? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
      : "/usr/bin/google-chrome"),
  args: ["--use-mock-keychain", "--password-store=basic"],
});
const page = await browser.newPage({
  viewport: { width: 920, height: 760 },
  colorScheme: "dark",
});
const external = [],
  errors = [];
page.on("pageerror", (e) => errors.push(e.message));
await page.route("**/*", (route) => {
  if (route.request().url() === "http://example.test/")
    return route.fulfill({
      contentType: "text/html",
      body: html.replace('lang="en"', 'lang="pt-BR"'),
    });
  external.push(route.request().url());
  return route.abort();
});
await page.addInitScript(() => {
  const nativeInterval = window.setInterval;
  let poll, fastPoll;
  window.setInterval = (fn, delay, ...args) => {
    if (delay === 15000) poll = () => fn(...args);
    if (delay === 5000) fastPoll = () => fn(...args);
    if (delay === 15000 || delay === 5000) return 0;
    return nativeInterval(fn, delay, ...args);
  };
  let receive,
    active = "",
    enabled = false,
    denied = false,
    commands = 0, light = false, idle = false,
    dismissals = 0, cameraCount = 0, refreshCount = 0, elapsed = 180, cameraDenied = false, restartOnCamera = false;
  let clock = new Date(2026, 0, 1, 23, 59, 0).getTime();
  Date.now = () => clock;
  performance.now = () => clock;
  let run = "opaque-7", switchDuringCamera = false;
  const printers = [],
    messages = [];
  window.testBridge = {
    messages, completed: [],
    tick(ms = 1000) {
      clock += ms;
      poll();
    },
    tickFast(ms = 0) { clock += ms; fastPoll(); },
    age() { clock += 31000; fastPoll(); },
    idle() { idle = true; poll(); },
    denyCamera() { cameraDenied = true; },
    changeRunDuringCamera() { switchDuringCamera = true; },
    changeRun(value, seconds) { run = value; elapsed = seconds; },
    restartDuringCamera() { restartOnCamera = true; },
    restart() { elapsed = 1; },
    deny() {
      denied = true;
    },
    count() {
      return commands;
    },
    dismissals() {
      return dismissals;
    },
  };
  window.testBridge.host = {
    onMessage(fn) {
      receive = fn;
    },
    postMessage(m) {
      messages.push(m);
      const config = () => ({
        printers: printers.map((p) => ({ ...p, commands: enabled })),
        active, revision: "test-revision",
      });
      let result, error;
      if (m.type === "hello") {
        result = config();
        if (window.corrupt) error = "storage";
      } else assertFake(m.revision === "test-revision");
      if (m.type === "files" && window.failFiles) error = "connection";
      if (m.type === "save") {
        if (m.printer) { assertFake(m.printer === "one" && !m.host && !m.serial && !m.code); printers[0].name = m.name; }
        else printers.push({ id: "one", name: m.name });
        active = "one";
        result = config();
      }
      if (m.type === "select") {
        active = m.printer;
        result = config();
      }
      if (m.type === "remove") {
        printers.length = 0;
        active = "";
        result = config();
      }
      if (m.type === "commands") {
        if (window.conflict) error = "conflict";
        else enabled = m.enabled;
        result = config();
      }
      if (m.type === "files") result = [{name: "cube.gcode", printing_time: 120, filament_weight: 5, tool_count: 2, uses_station: true}, {name: "other.gcode", printing_time: null, filament_weight: null, tool_count: null, uses_station: null}];
      if (m.type === "project") result = {status: "ok", slots: [
        {slot: 1, material: "PETG", color: "#FF0000"},
        {slot: 2, material: " pla ", color: "#FFFFFF"},
        {slot: 3, material: "PLA", color: "#FEFFFF"},
        {slot: 4, material: "PLA", color: ""},
      ]};
      if (m.type === "camera") { cameraCount++; if (switchDuringCamera) { switchDuringCamera = false; run = "opaque-9"; elapsed++; } if (restartOnCamera) { restartOnCamera = false; elapsed = 0; } if (cameraDenied) { cameraDenied = false; error = "cameraError"; } else result = {jpeg: "ZmFrZQ=="}; }
      if (m.type === "refresh") {
        refreshCount++;
        if (denied) {
          denied = false;
          error = "permission";
        } else
          result = {
            model: "Creator 5 Pro", light, can_light: true, door_open: false, speed: 112,
            status: idle ? "idle" : "printing",
            progress: 42,
            file: idle ? "" : "part.gcode",
            layer: null,
            layers: 10,
            remaining: 120, run, elapsed, nozzle_model: "Brass", disk_remaining: 42,
            error: "0",
            station: window.unconfirmedStation ? "" : "Material station",
            slots: [
              { id: 1, material: "PLA", color: "#ffffff", active: true, present: true },
              { id: 2, material: "", color: "", active: false, present: false },
              { id: 3, material: "PLA", color: "#FFFFFF", active: false, present: true },
              { id: 4, material: "", color: "", active: false, present: true },
            ],
            temperatures: [{ label: "Bed", current: 60 + refreshCount, target: 60 }],
          };
      }
      if (m.type === "prepare_command")
        result = {
          token: "fake-ticket",
          name: "Bench",
          state: "printing",
          file: "part.gcode",
          progress: 0.42,
          duration: 120,
          action: m.action,
          light: m.action.startsWith("light_") ? light : undefined,
          expires: 1,
        };
      if (m.type === "confirm_command") {
        assertFake(m.token === "fake-ticket" && m.printer === "one");
        commands++;
        if (commands === 2) light = true; // The next change is acknowledged but never applied.
        result = { sent: true };
      }
      if (m.type === "dismiss") {
        dismissals++;
        result = {};
      }
      function assertFake(ok) {
        if (!ok) throw Error("Invalid target");
      }
      const reply = () => {
        receive({ type: "reply", id: m.id, result, error });
        window.testBridge.completed.push(m);
      };
      if (m.type === "hello" && window.holdHello) window.releaseHello = reply;
      else setTimeout(reply, 0);
    },
  };
});
// Colour swatches keep the printer's fill, size and centring, and their ring reaches WCAG 1.4.11 (3:1) on the card.
async function checkSwatches(fills) {
  const swatches = await page.locator(".slot-title i").evaluateAll((items) => items.map((i) => {
    const rgb = (c) => c.match(/[\d.]+/g).map(Number);
    let card = [0, 0, 0, 0];
    for (let el = i.parentElement; el && card[3] < 1; el = el.parentElement) {
      const [r, g, b, a = 1] = rgb(getComputedStyle(el).backgroundColor);
      card = card.map((v, k) => k < 3 ? v + (1 - card[3]) * a * [r, g, b][k] : v + (1 - card[3]) * a);
    }
    const lum = (c) => c.slice(0, 3).map((v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
      .reduce((s, v, k) => s + v * [0.2126, 0.7152, 0.0722][k], 0);
    const s = getComputedStyle(i), box = i.getBoundingClientRect(), row = i.parentElement.getBoundingClientRect();
    const [hi, lo] = [lum(rgb(s.borderTopColor)), lum(card.map((v, k) => k < 3 ? v / card[3] : 1))].sort((a, b) => b - a);
    return {fill: s.backgroundColor, ring: s.borderTopColor === getComputedStyle(i.parentElement).color, width: s.borderTopWidth,
      size: [box.width, box.height], offset: Math.abs(box.top + box.height / 2 - (row.top + row.height / 2)), left: box.left - row.left,
      contrast: (hi + 0.05) / (lo + 0.05)};
  }));
  assert.deepEqual(swatches.map((s) => s.fill), fills);
  for (const s of swatches) {
    assert.deepEqual([s.ring, s.width, s.size], [true, "1px", [13, 13]], JSON.stringify(s));
    assert.ok(s.offset <= 0.5 && s.left === 0 && s.contrast >= 3, JSON.stringify(s));
  }
}
const swatchFills = ["rgb(255, 255, 255)", "rgba(0, 0, 0, 0)", "rgb(255, 255, 255)", "rgba(0, 0, 0, 0)",
  "rgb(255, 0, 0)", "rgb(255, 255, 255)", "rgb(254, 255, 255)", "rgba(0, 0, 0, 0)"];
async function checkTypeAndLayout() {
  for (const theme of ["dark", "light"]) {
    await page.locator(".preferences select").last().selectOption(theme);
    for (const [width, zoom] of [[320, 1], [160, 1], [320, 2]]) {
      await page.setViewportSize({ width, height: 720 });
      const report = await page.evaluate(zoom => {
        document.documentElement.style.zoom = String(zoom);
        const luminance = (color) => color.match(/[\d.]+/g).slice(0, 3).map(Number)
          .map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)
          .reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
        const rows = [...document.querySelectorAll(".brand p, .hint, .eyebrow")].map(el => {
          const style = getComputedStyle(el);
          const bg = getComputedStyle(el.closest(".panel") || document.documentElement).backgroundColor;
          const [lo, hi] = [luminance(style.color), luminance(bg)].sort((a, b) => a - b);
          return { size: parseFloat(style.fontSize), contrast: (hi + .05) / (lo + .05) };
        });
        return { minSize: Math.min(...rows.map(r => r.size)), minContrast: Math.min(...rows.map(r => r.contrast)),
          overflow: [...document.querySelectorAll("main *")].filter(el => el.getBoundingClientRect().right > innerWidth + .5)
            .map(el => el.tagName + "." + el.className).slice(0, 12), scroll: document.documentElement.scrollWidth };
      }, zoom);
      console.log(theme, width, zoom, JSON.stringify(report));
      assert.ok(report.minSize >= 12 && report.minContrast >= 4.5);
      assert.deepEqual(report.overflow, []);
      assert.equal(report.scroll, width);
    }
  }
  await page.evaluate(() => document.documentElement.style.zoom = "");
  await page.setViewportSize({ width: 320, height: 720 });
}
async function verifyStoppedCamera(reason) {
  const checkbox = page.getByLabel("Atualizar imagens com o painel visível");
  const start = await page.evaluate(reason => {
    window.testBridge[reason]();
    return window.testBridge.messages.length;
  }, reason);
  await checkbox.click();
  await page.waitForFunction(start => window.testBridge.messages.slice(start).some(m => m.type === "camera"), start);
  await page.waitForFunction(({start, reason}) => {
    const { messages, completed } = window.testBridge;
    const request = messages.slice(start).find(m => m.type === "camera");
    return completed.some(m => m.id === request.id) &&
      (reason === "denyCamera" || completed.some(m => m.type === "refresh" && m.id > request.id));
  }, {start, reason});
  if (reason === "denyCamera") await page.getByText("Câmera indisponível.", {exact: false}).waitFor();
  assert.equal(await checkbox.isChecked(), false);
  assert.equal(await page.locator("img.camera").count(), 0);
  const last = await page.evaluate(() => {
    const count = window.testBridge.completed.length;
    window.testBridge.tick();
    window.testBridge.tickFast();
    return count;
  });
  await page.waitForFunction(last => window.testBridge.completed.slice(last).some(m => m.type === "refresh"), last);
  assert.equal(await page.evaluate(start => window.testBridge.messages.slice(start).filter(m => m.type === "camera").length, start), 1);
  assert.equal(await page.locator("img.camera").count(), 0);
}
try {
  await page.goto("http://example.test/");
  const retry = page.getByRole("button", { name: "Tentar novamente" });
  await page.getByText("Conexão com OrcaSlicer indisponível.", {exact: false}).waitFor();
  assert.equal(await page.locator(".empty").count(), 0);
  await page.evaluate(() => {
    window.orca = window.testBridge.host;
    window.holdHello = window.corrupt = true;
  });
  await retry.click();
  await page.getByText("Carregando impressoras…").waitFor();
  assert.equal(await page.locator(".empty").count(), 0);
  await page.evaluate(() => window.releaseHello());
  await page.getByText(/printers.json.*backup/).waitFor();
  assert.equal(await page.locator(".empty").count(), 0);
  await page.evaluate(() => { window.holdHello = window.corrupt = false; });
  await retry.click();
  await page.getByRole("button", { name: "Adicionar impressora" }).click();
  await page.getByLabel("Nome", { exact: true }).fill("Bench");
  await page.getByLabel("Endereço IPv4 privado").fill("10.1.2.3");
  await page.getByLabel("Número de série").fill("FAKE-SERIAL");
  await page.getByLabel("Código de verificação").fill("FAKE-SECRET");
  await page.getByRole("button", { name: "Salvar impressora" }).click();
  await page.getByText("part.gcode").waitFor();
  await page.getByText("Imprimindo", { exact: true }).waitFor();
  await page.getByText("Previsão de término", {exact: true}).waitFor();
  const expectedFinish = await page.evaluate(() => new Intl.DateTimeFormat('pt-BR', {hour: 'numeric', minute: '2-digit', year: 'numeric', month: 'short', day: 'numeric'}).format(new Date(Date.now() + 120000)));
  await page.getByText(expectedFinish, {exact: true}).waitFor();
  await page.evaluate(() => window.testBridge.age());
  assert.equal(await page.getByText("Previsão de término", {exact: true}).count(), 0);
  await page.getByRole("button", {name: "Atualizar", exact: true}).click();
  await page.getByText("Previsão de término", {exact: true}).waitFor();
  await page.locator(".slots").getByText("Vazio", { exact: true }).waitFor();
  await page.locator(".slots").getByText("Não informado", { exact: true }).waitFor();
  assert.equal(await page.getByText("null / 10").count(), 0);
  assert.equal(await page.getByText("Erro da impressora: 0").count(), 0);
  assert.equal(await page.getByText("FAKE-SECRET").count(), 0);
  await page.getByRole("button", { name: "Editar impressora" }).click();
  assert.equal(await page.getByLabel("Número de série").inputValue(), "");
  assert.equal(await page.getByLabel("Código de verificação").inputValue(), "");
  await page.getByLabel("Nome", { exact: true }).fill("Bench edited");
  await page.getByRole("button", { name: "Salvar impressora" }).click();
  await page.getByText("part.gcode").waitFor();
  await page.getByText("Brass").waitFor();
  await page.evaluate(() => { window.failFiles = true; });
  await page.getByRole("button", {name: "Listar arquivos"}).click();
  await page.getByText(/Não foi possível listar os arquivos/).waitFor();
  const count = await page.evaluate(() => {
    window.failFiles = false;
    const count = window.testBridge.completed.length;
    window.testBridge.tick();
    return count;
  });
  await page.waitForFunction(n => window.testBridge.completed.slice(n).some(m => m.type === "refresh"), count);
  assert.equal(await page.locator(".online").count(), 1);
  await retry.click();
  await page.getByText("cube.gcode").waitFor();
  await page.getByLabel("Filtrar por nome").fill("cube");
  assert.equal(await page.getByText("other.gcode").count(), 0);
  await page.getByText("Filamento: 5 g").waitFor();
  await page.getByRole("button", {name: "Ler filamentos do projeto"}).click();
  await page.getByText("PETG").waitFor();
  const matches = page.locator(".slots").last().locator("li .hint");
  assert.deepEqual(await matches.allTextContents(), [
    "Nenhuma correspondência exata confirmada", "Mesmo material e RGB · #1, #3",
    "Nenhuma correspondência exata confirmada", "Dados insuficientes",
  ]);
  await checkSwatches(swatchFills);
  const theme = await page.getByLabel("Tema").inputValue();
  await page.getByLabel("Tema").selectOption("light");
  await checkSwatches(swatchFills);
  await page.getByLabel("Tema").selectOption(theme);
  await page.evaluate(() => { window.unconfirmedStation = true; window.testBridge.tick(); });
  await page.getByText("Mesmo material e RGB", {exact: false}).waitFor({state: "detached"});
  assert.equal(await matches.filter({hasText: "Dados insuficientes"}).count(), 4);
  await page.evaluate(() => { window.unconfirmedStation = false; window.testBridge.tick(); });
  await page.getByText("Mesmo material e RGB · #1, #3").waitFor();
  assert.equal(await page.evaluate(() => window.testBridge.messages.filter(m => m.type === "project").length), 1);
  await page.getByRole("button", {name: "Obter imagem da câmera"}).click();
  await page.getByRole("button", {name: "Ampliar prévia da câmera"}).click();
  const preview = page.locator("dialog.camera-dialog[open]");
  await preview.getByText(/Leitura às/).waitFor();
  await page.evaluate(() => window.testBridge.tick(15000));
  await page.waitForFunction(() => ![...document.querySelectorAll("button")].find(b => b.textContent.includes("Obter imagem da câmera")).disabled);
  await page.evaluate(() => window.testBridge.tickFast(14999));
  assert.equal(await preview.count(), 1);
  await page.evaluate(() => window.testBridge.tickFast(1));
  await preview.waitFor({state: "detached"});
  assert.equal(await page.locator("img.camera").count(), 0);
  assert.equal(await page.evaluate(() => window.testBridge.messages.filter(m => m.type === "camera").length), 1);
  await page.getByLabel("Atualizar imagens com o painel visível").check();
  await page.locator("img.camera").waitFor();
  await page.getByRole("button", {name: "Ampliar prévia da câmera"}).focus();
  await page.keyboard.press("Enter");
  await page.locator("dialog.camera-dialog[open]").waitFor();
  await page.keyboard.press("Escape");
  assert.equal(await page.locator("dialog.camera-dialog[open]").count(), 0);
  await page.getByLabel("Prévia mais frequente (a cada 5 segundos)").check();
  const beforeFast = await page.evaluate(() => window.testBridge.messages.filter(m => m.type === "camera").length);
  await page.evaluate(() => window.testBridge.tickFast());
  await page.waitForFunction(n => window.testBridge.messages.filter(m => m.type === "camera").length > n, beforeFast);
  await page.locator("img.camera").waitFor();
  await page.getByLabel("Prévia mais frequente (a cada 5 segundos)").uncheck();
  for (let i = 0; i < 3; i++) {
    await page.waitForTimeout(5);
    await page.evaluate(() => window.testBridge.tick());
    await page.waitForTimeout(20);
  }
  await page.locator("svg.trend").waitFor();
  assert.ok(await page.evaluate(() => window.testBridge.messages.filter(m => m.type === "camera").length >= 2));
  await page.evaluate(() => { Object.defineProperty(document, "hidden", {configurable: true, value: true}); document.dispatchEvent(new Event("visibilitychange")); });
  assert.equal(await page.locator("img.camera").count(), 0);
  assert.equal(await page.getByLabel("Atualizar imagens com o painel visível").isChecked(), false);
  assert.equal(await page.locator(".online, .temperature, .job .state, .slots .slot-title .sr-only").count(), 0);
  await page.evaluate(() => { Object.defineProperty(document, "hidden", {configurable: true, value: false}); document.dispatchEvent(new Event("visibilitychange")); });
  await page.getByLabel("Atualizar imagens com o painel visível").check();
  await page.locator("img.camera").waitFor();
  await page.evaluate(() => { window.testBridge.restart(); window.testBridge.tick(); });
  await page.locator("img.camera").waitFor({state: "detached"});
  assert.equal(await page.getByLabel("Atualizar imagens com o painel visível").isChecked(), false);
  await page.getByLabel("Atualizar imagens com o painel visível").check();
  await page.locator("img.camera").waitFor();
  const automatic = page.getByLabel("Atualizar imagens com o painel visível");
  for (const [run, elapsed] of [["opaque-8", 2], [null, 3], [null, 4]]) {
    const before = await page.evaluate(([id, seconds]) => {
      const count = window.testBridge.messages.filter(m => m.type === "camera").length;
      window.testBridge.changeRun(id, seconds);
      window.testBridge.tick(15000);
      return count;
    }, [run, elapsed]);
    await page.locator("img.camera").waitFor({state: "detached"});
    assert.equal(await automatic.isChecked(), false);
    assert.equal(await page.evaluate(() => window.testBridge.messages.filter(m => m.type === "camera").length), before);
    await automatic.check();
    await page.locator("img.camera").waitFor();
  }
  await page.evaluate(() => { window.testBridge.changeRun("opaque-8", 5); window.testBridge.tick(); });
  await page.locator("img.camera").waitFor({state: "detached"});
  await verifyStoppedCamera("changeRunDuringCamera");
  await automatic.check();
  await page.locator("img.camera").waitFor();
  await page.getByText("Fechada", { exact: true }).waitFor();
  await page.getByText("112", { exact: true }).waitFor();
  const lightOn = page.getByRole("button", { name: "Ligar luz da câmara" });
  assert.equal(await lightOn.count(), 0);
  await page.getByLabel("Ativar comandos para esta impressora").check();
  assert.equal(await page.locator("img.camera").count(), 0);
  assert.equal(await page.getByLabel("Atualizar imagens com o painel visível").isChecked(), false);
  await page.evaluate(() => window.testBridge.age());
  await page.getByText(/Idade da leitura · 31 s/).waitFor();
  assert.equal(await page.locator(".online, .temperature, .job .state, .slots .slot-title .sr-only").count(), 0);
  assert.ok(await page.getByRole("button", { name: "Pausar", exact: true }).isDisabled());
  await page.getByRole("button", {name: "Atualizar", exact: true}).click();
  await page.locator(".online").waitFor();
  await page.getByRole("button", { name: "Pausar", exact: true }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByText("part.gcode").waitFor();
  assert.equal(await page.evaluate(() => window.testBridge.count()), 0);
  const duringDialog = await page.evaluate(() => {
    const before = window.testBridge.messages.filter(
      (m) => m.type === "refresh",
    ).length;
    window.testBridge.tick();
    return [
      before,
      window.testBridge.messages.filter((m) => m.type === "refresh").length,
    ];
  });
  assert.equal(duringDialog[0], duringDialog[1]);
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => window.testBridge.dismissals() === 1);
  await page.getByRole("button", { name: "Pausar", exact: true }).click();
  await dialog.waitFor();
  await page.getByText("A confirmação expirou.", { exact: false }).waitFor();
  assert.equal(await page.evaluate(() => window.testBridge.dismissals()), 2);
  await page.getByRole("button", { name: "Pausar", exact: true }).click();
  await dialog.getByRole("button", { name: "Enviar comando" }).click();
  await page.getByText("Comando enviado.", { exact: false }).waitFor();
  assert.equal(await page.evaluate(() => window.testBridge.count()), 1);
  await lightOn.click();
  await dialog.getByText("Desligada").waitFor();
  assert.equal(await dialog.getByText("part.gcode").count(), 0);
  await dialog.getByRole("button", { name: "Enviar comando" }).click();
  await page.getByText(/A impressora confirmou o estado/).waitFor();
  await page.getByRole("button", { name: "Desligar luz da câmara" }).click();
  await dialog.getByRole("button", { name: "Enviar comando" }).click();
  await page.getByText(/A impressora não confirmou a mudança/).waitFor();
  assert.equal(await page.evaluate(() => window.testBridge.count()), 3);
  assert.deepEqual(await page.evaluate(() => window.testBridge.messages
    .filter(m => m.type === "prepare_command").slice(-2).map(m => m.action)), ["light_on", "light_off"]);
  await page.evaluate(() => window.testBridge.deny());
  await page.getByRole("button", { name: "Atualizar", exact: true }).click();
  await page
    .getByText("O acesso à rede local foi negado.", { exact: false })
    .waitFor();
  assert.equal(await page.getByText("cube.gcode").count(), 0);
  assert.equal(await page.getByText("PETG").count(), 0);
  await page.getByRole("button", { name: "Tentar novamente" }).click();
  await page.getByText("part.gcode").waitFor();
  assert.equal(
    await page.evaluate(
      () =>
        window.testBridge.messages.filter((m) => m.type === "refresh").at(-1)
          .retry,
    ),
    true,
  );
  await verifyStoppedCamera("restartDuringCamera");
  await verifyStoppedCamera("denyCamera");
  await page.getByRole("button", {name: "Obter imagem da câmera"}).click();
  await page.locator("img.camera").waitFor();
  await page.evaluate(() => window.testBridge.idle());
  await page.locator("img.camera").waitFor({ state: "detached" });
  await page.getByRole("button", {name: "Obter imagem da câmera"}).click();
  await page.locator("img.camera").waitFor();
  await page.setViewportSize({ width: 320, height: 720 });
  await page.getByLabel("Tema").selectOption("light");
  await checkTypeAndLayout();
  await page.getByLabel("Idioma").selectOption("en");
  await checkTypeAndLayout();
  await page.getByRole("heading", { name: "Current job", exact: true }).waitFor();
  assert.equal(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
    true,
  );
  assert.equal(
    await page.evaluate(() => document.documentElement.dataset.orcaUiTheme),
    "light",
  );
  await checkSwatches(swatchFills.slice(0, 4));
  await page.evaluate(() => { window.conflict = true; });
  await page.locator(".settings input").click();
  await page.getByText(/Settings changed in another window/).waitFor();
  assert.equal(await page.locator(".online").count(), 0);
  assert.equal(await page.locator(".settings input").isChecked(), true);
  await page.evaluate(() => { window.conflict = false; });
  await page.getByRole("button", { name: "Remove printer · Bench edited" }).click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Keep printer" })
    .click();
  await page.getByRole("button", { name: "Remove printer · Bench edited" }).click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Remove printer", exact: true })
    .click();
  await page.getByText("No printers yet").waitFor();
  assert.deepEqual(external, []);
  assert.deepEqual(errors, []);
  console.log(
    "Offline Chrome passed: editing, files, project, trend, camera, pt/en, themes, 320px, retry, confirmation, expiry and removal.",
  );
} finally {
  await browser.close();
}

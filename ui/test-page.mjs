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
  let poll;
  window.setInterval = (fn, delay, ...args) => {
    if (delay === 15000) poll = () => fn(...args);
    return nativeInterval(fn, delay, ...args);
  };
  let receive,
    active = "",
    enabled = false,
    denied = false,
    commands = 0,
    dismissals = 0;
  const printers = [],
    messages = [];
  window.testBridge = {
    messages,
    tick() {
      poll();
    },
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
  window.orca = {
    onMessage(fn) {
      receive = fn;
    },
    postMessage(m) {
      messages.push(m);
      const config = () => ({
        printers: printers.map((p) => ({ ...p, commands: enabled })),
        active,
      });
      let result, error;
      if (m.type === "hello") result = config();
      if (m.type === "save") {
        printers.push({ id: "one", name: m.name });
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
        enabled = m.enabled;
        result = config();
      }
      if (m.type === "refresh") {
        if (denied) {
          denied = false;
          error = "permission";
        } else
          result = {
            model: "Creator 5 Pro",
            status: "printing",
            progress: 42,
            file: "part.gcode",
            layer: null,
            layers: 10,
            remaining: 120,
            error: "0",
            slots: [{ id: 1, material: "PLA", color: "#ffffff", active: true }],
            temperatures: [{ label: "Bed", current: 60, target: 60 }],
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
          expires: 1,
        };
      if (m.type === "confirm_command") {
        assertFake(m.token === "fake-ticket" && m.printer === "one");
        commands++;
        result = { sent: true };
      }
      if (m.type === "dismiss") {
        dismissals++;
        result = {};
      }
      function assertFake(ok) {
        if (!ok) throw Error("Invalid target");
      }
      setTimeout(() => receive({ type: "reply", id: m.id, result, error }), 0);
    },
  };
});
try {
  await page.goto("http://example.test/");
  await page.getByRole("button", { name: "Adicionar impressora" }).click();
  await page.getByLabel("Nome", { exact: true }).fill("Bench");
  await page.getByLabel("Endereço IPv4 privado").fill("10.1.2.3");
  await page.getByLabel("Número de série").fill("FAKE-SERIAL");
  await page.getByLabel("Código de verificação").fill("FAKE-SECRET");
  await page.getByRole("button", { name: "Salvar impressora" }).click();
  await page.getByText("part.gcode").waitFor();
  await page.getByText("Imprimindo", { exact: true }).waitFor();
  assert.equal(await page.getByText("null / 10").count(), 0);
  assert.equal(await page.getByText("Erro da impressora: 0").count(), 0);
  assert.equal(await page.getByText("FAKE-SECRET").count(), 0);
  await page.getByLabel("Ativar comandos para esta impressora").check();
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
  await page.evaluate(() => window.testBridge.deny());
  await page.getByRole("button", { name: "Atualizar", exact: true }).click();
  await page
    .getByText("O acesso à rede local foi negado.", { exact: false })
    .waitFor();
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
  await page.setViewportSize({ width: 360, height: 720 });
  await page.getByLabel("Tema").selectOption("light");
  await page.getByLabel("Idioma").selectOption("en");
  await page.getByText("Current job").waitFor();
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
  await page.getByRole("button", { name: "Remove printer · Bench" }).click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Keep printer" })
    .click();
  await page.getByRole("button", { name: "Remove printer · Bench" }).click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Remove printer", exact: true })
    .click();
  await page.getByText("No printers yet").waitFor();
  assert.deepEqual(external, []);
  assert.deepEqual(errors, []);
  console.log(
    "Offline Chrome passed: pt/en, dark/light, narrow layout, retry, confirmation, expiry and removal.",
  );
} finally {
  await browser.close();
}

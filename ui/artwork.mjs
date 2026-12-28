// Run on the compiled page. All printer data and the OrcaSlicer bridge are local fixtures.
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const slug = "flashforgecontrol";
const title = "Flashforge Control";
const root = new URL("../", import.meta.url);
const printer = readFileSync(new URL("assets/source/ad5x.png", root)).toString(
  "base64",
);
const model = "Flashforge AD5X";
const font = readFileSync(
  new URL(
    "node_modules/@orca-plugins/ui-foundation/src/fonts/Manrope.woff2",
    import.meta.url,
  ),
).toString("base64");
const html = readFileSync(
  new URL("src/flashforgecontrol/index.html", root),
  "utf8",
);
const svg = readFileSync(
  new URL("assets/orca-cloud/" + slug + "-tile.svg", root),
).toString("base64");
function exportPng(path, data) {
  assert(data.length < 2000000, path + " is too large for the gallery");
  const file = new URL(path, root);
  mkdirSync(new URL(".", file), { recursive: true });
  writeFileSync(file, data);
  console.log(path, data.length);
}

const browser = await chromium.launch({
  executablePath:
    process.env.CHROME_PATH ||
    (process.platform === "darwin"
      ? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
      : "/usr/bin/google-chrome"),
  args: ["--use-mock-keychain", "--password-store=basic"],
});
async function icons() {
  const page = await browser.newPage();
  await page.setContent(
    '<style>body{margin:0}img{display:block;width:100%}</style><img src="data:image/svg+xml;base64,' +
      svg +
      '">',
  );
  for (const size of [512, 40]) {
    await page.setViewportSize({ width: size, height: size });
    exportPng(
      size === 512
        ? "assets/orca-cloud/" + slug + "-tile.png"
        : "src/flashforgecontrol/icon.png",
      await page.screenshot({ omitBackground: true }),
    );
  }
  await page.close();
}

async function dashboard(colorScheme, lang, scene = "overview") {
  const page = await browser.newPage({
    colorScheme,
    viewport: { width: 880, height: 1040 },
    deviceScaleFactor: 1.5,
    locale: lang,
  });
  page.setDefaultTimeout(5000);
  const problems = [];
  page.on("pageerror", (e) => problems.push(e.message));
  await page.route("**/*", (route) => {
    if (route.request().url() === "http://example.test/")
      return route.fulfill({
        contentType: "text/html",
        body: html.replace('lang="en"', 'lang="' + lang + '"'),
      });
    problems.push(route.request().url());
    return route.abort();
  });
  await page.clock.install();
  await page.addInitScript(() => {
    let reading = 0;
    const nozzle = [208, 210, 211, 209, 208, 209, 210, 211, 210, 209, 209, 210];
    const bed = [59, 59, 60, 60, 60, 61, 61, 60, 59, 59, 60, 60];
    let receive;
    const job = "mounting-bracket.gcode";
    window.orca = {
      onMessage(fn) {
        receive = fn;
      },
      postMessage(m) {
        let result;
        const i = reading % nozzle.length;
        if (m.type === "refresh") reading++;
        if (m.type === "hello")
          result = {
            printers: [{ id: "one", name: "Flashforge AD5X", commands: true }],
            active: "one",
          };
        else if (m.type === "refresh")
          result = {
            model: "AD5X",
            firmware: "1.2.1",
            status: "printing",
            progress: 68,
            file: job,
            layer: 408,
            layers: 600,
            remaining: 2460,
            elapsed: 5230,
            nozzle_model: "0.4 mm",
            disk_remaining: 8192,
            error: "0",
            slots: ["#ec6a21", "#5ba3ad", "#e5ddcc", "#626589"].map(
              (color, i) => ({
                id: i + 1,
                material: i === 1 ? "PLA Matte" : "PLA",
                color,
                active: i === 0,
              }),
            ),
            temperatures: [
              { label: "Nozzle", current: nozzle[i], target: 210 },
              { label: "Bed", current: bed[i], target: 60 },
            ],
          };
        else if (m.type === "prepare_command")
          result = {
            token: "sample",
            name: "Flashforge AD5X",
            state: "printing",
            file: job,
            progress: 0.68,
            duration: 4900,
            action: m.action,
            expires: 30,
          };
        else throw Error("Unexpected message " + m.type);
        queueMicrotask(() => receive({ type: "reply", id: m.id, result }));
      },
    };
  });
  await page.goto("http://example.test/");
  await page.waitForFunction(
    (theme) => document.documentElement.dataset.orcaUiTheme === theme,
    colorScheme,
  );
  await page.locator(".panel.job .progress").waitFor();
  if (scene === "overview") {
    for (let i = 1; i < 12; i++) await page.clock.fastForward(15000);
    await page.locator(".trend").first().waitFor();
  }
  await page.locator(".slots").waitFor();
  await page.evaluate(() => document.fonts.ready);
  const button = (name) => page.getByRole("button", { name, exact: true });
  let target;
  if (scene === "lan") {
    await button("Add printer").click();
    target = page.locator(".form");
  } else if (scene === "controls") {
    await button("Pause").click();
    target = page.getByRole("dialog");
  } else if (scene === "status") target = page.locator(".panel.job");
  else if (scene === "slots") target = page.locator(".panel:has(.slots)");
  const options = { animations: "disabled" };
  let png;
  if (target) png = await target.screenshot(options);
  else {
    const last = await page.locator(".panel:has(.slots)").boundingBox();
    png = await page.screenshot({
      ...options,
      clip: {
        x: 0,
        y: 0,
        width: 880,
        height: Math.ceil(last.y + last.height) + 12,
      },
    });
  }
  assert.deepEqual(problems, []);
  await page.close();
  return "data:image/png;base64," + png.toString("base64");
}

const ink = "#ef6b27",
  bright = "#ff9659",
  material = "slots";
const captions = {
  en: [
    ["Layer by layer,", "on your LAN."],
    "Track progress, temperatures and filament.",
  ],
  "pt-BR": [
    ["Camada a camada,", "na rede local."],
    "Veja o progresso, a temperatura e os filamentos.",
  ],
  lan: [
    ["Connect over", "your LAN."],
    "Enter the printer’s serial number and LAN check code.",
  ],
  status: [
    ["Keep track", "of the job."],
    "Check the current layer and the time left before your print finishes.",
  ],
  slots: [
    ["See what’s", "loaded."],
    "Check the material and color in each slot. The active tool is marked when reported.",
  ],
  controls: [
    ["Check before", "you pause."],
    "Enable controls per printer. Confirm the job and the printer within 30 seconds.",
  ],
};

async function render({
  width,
  height,
  label,
  light,
  pt,
  scene,
  data,
  svg,
  font,
  title,
  ink,
  bright,
  printer,
  model,
}) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  const face = new FontFace(
    "Manrope",
    "url(data:font/woff2;base64," + font + ")",
    { weight: "200 800" },
  );
  document.fonts.add(await face.load());
  const load = async (url) => {
    const image = new Image();
    image.src = url;
    await image.decode();
    return image;
  };
  const icon = await load("data:image/svg+xml;base64," + svg);
  const photo = await load(data);
  const device = await load("data:image/png;base64," + printer);
  const text = light ? "#17181b" : "#fffdfb",
    muted = light ? "#41454d" : "#d6d6d8",
    accent = light ? ink : bright;
  const square = width === height,
    wide = width === 1280;
  ctx.scale(width / (square ? 900 : 1600), width / (square ? 900 : 1600));
  ctx.fillStyle = light ? "#faf9f6" : "#121316";
  ctx.fillRect(0, 0, 1600, 900);
  function glow(x, y, r, color) {
    let g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, color);
    g.addColorStop(1, color.slice(0, 7) + "00");
    ctx.fillStyle = g;
    ctx.fillRect(x - r, y - r, 2 * r, 2 * r);
  }
  glow(1250, 180, 1080, ink + (light ? "37" : "5c"));
  glow(340, 675, 560, ink + (light ? "3b" : "55"));
  const line = (s, x, y, size, weight, color = text) => {
    ctx.font = weight + " " + size + "px Manrope";
    ctx.letterSpacing = (size > 40 ? -size * 0.04 : 0) + "px";
    ctx.fillStyle = color;
    ctx.fillText(s, x, y);
    return ctx.measureText(s).width;
  };
  const edge = square ? 56 : 78;
  ctx.drawImage(icon, edge, 47, 71, 71);
  line(title, edge + 90, 96, 46, 800);
  const [heading, body] = label;
  const top = square ? 229 : wide ? 204 : 216;
  const headline = pt ? 69 : 75;
  const gap = headline * 1.04;
  for (const [i, s] of heading.entries()) {
    assertFits(
      line(s, edge, top + gap * i, headline, 800, i === 1 ? accent : text),
      660,
    );
  }
  function assertFits(w, bound) {
    if (w > bound) throw Error("Text exceeds layout by " + (w - bound) + " px");
  }
  let lastText = top + gap;
  if (!square) {
    ctx.font = "500 27px Manrope";
    ctx.letterSpacing = "0px";
    let row = "",
      y = top + gap + 51;
    for (const word of body.split(" ")) {
      if (ctx.measureText(row + " " + word).width > 574) {
        line(row, edge, y, 27, 500, muted);
        y += 37;
        row = "";
      }
      row += (row ? " " : "") + word;
    }
    line(row, edge, y, 27, 500, muted);
    lastText = y;
  }
  const cx = square ? 450 : 364;
  const bottom = square ? 816 : wide ? 735 : 827;
  const upper = lastText + (square ? 34 : 29);
  const scale = Math.min(
    (bottom - upper) / device.height,
    (square ? 720 : 620) / device.width,
  );
  const dw = device.width * scale,
    dh = device.height * scale;
  ctx.save();
  ctx.translate(cx, bottom - dh * 0.046);
  ctx.scale(dw * 0.61, dh * 0.095);
  const shadow = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
  shadow.addColorStop(0, light ? "#271b1196" : "#000000ef");
  shadow.addColorStop(0.55, light ? "#24181355" : "#000000a3");
  shadow.addColorStop(1, "#00000000");
  ctx.fillStyle = shadow;
  ctx.fillRect(-1, -1, 2, 2);
  ctx.restore();
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(device, cx - dw / 2, bottom - dh, dw, dh);
  if (!square) {
    const maxH = wide ? 665 : 774;
    const scale = Math.min(
      (scene === "controls" ? 700 : scene === "overview" ? 805 : 830) /
        photo.width,
      maxH / photo.height,
    );
    const w = photo.width * scale,
      h = photo.height * scale;
    const cx = 1120,
      cy = wide ? 400 : 450;
    const x = cx - w / 2,
      y = cy - h / 2;
    if (scene !== "overview") {
      ctx.save();
      ctx.globalAlpha = light ? 0.24 : 0.35;
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = accent;
      for (let i = 0; i < 26; i++) {
        ctx.beginPath();
        ctx.ellipse(
          cx,
          cy,
          260 + i * 7,
          230 + i * 2,
          i * 0.039,
          0,
          Math.PI * 2,
        );
        ctx.stroke();
      }
      ctx.restore();
    }
    ctx.beginPath();
    ctx.roundRect(x - 3, y - 3, w + 6, h + 6, scene === "overview" ? 22 : 18);
    ctx.shadowBlur = 50;
    ctx.shadowOffsetY = 23;
    ctx.shadowColor = light ? "#15162544" : "#000b";
    ctx.fillStyle = light ? "#ffffff" : "#414147";
    ctx.fill();
    ctx.shadowColor = "transparent";
    ctx.strokeStyle = light ? "#0002" : "#fff5";
    ctx.lineWidth = 1;
    ctx.stroke();
    ctx.save();
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, scene === "overview" ? 19 : 15);
    ctx.clip();
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(photo, x, y, w, h);
    ctx.restore();
  }
  const baseline = wide ? 769 : 869;
  line("bloodf   /   OrcaSlicer", edge, baseline, 21, 750, muted);
  ctx.textAlign = "right";
  line(model, square ? 844 : 650, baseline, 21, 650, muted);
  if (!square) {
    line(
      pt ? "Dados simulados" : "Simulated data",
      1522,
      baseline,
      20,
      500,
      muted,
    );
  }
  return canvas.toDataURL("image/png").split(",")[1];
}

async function artwork() {
  const page = await browser.newPage();
  const cache = new Map();
  async function create(
    path,
    {
      width = 1600,
      height = 900,
      light = false,
      pt = false,
      scene = "overview",
    } = {},
  ) {
    const lang = pt ? "pt-BR" : "en",
      theme = light ? "light" : "dark";
    const key = [scene, lang, theme].join("/");
    if (!cache.has(key)) cache.set(key, await dashboard(theme, lang, scene));
    const payload = await page.evaluate(render, {
      width,
      height,
      label: captions[scene === "overview" ? lang : scene],
      light,
      pt,
      scene,
      data: cache.get(key),
      font,
      svg,
      title,
      ink,
      bright,
      printer,
      model,
    });
    exportPng("assets/" + path + ".png", Buffer.from(payload, "base64"));
  }
  for (const light of [false, true])
    for (const pt of [false, true]) {
      await create(
        "readme/" +
          slug +
          "-hero-" +
          (light ? "light" : "dark") +
          "-" +
          (pt ? "pt-BR" : "en"),
        { light, pt },
      );
    }
  const base = "orca-cloud/" + slug;
  await create(base + "-main-en");
  await create(base + "-main-square-en", { width: 900 });
  await create("social/" + slug + "-social-preview-en", {
    width: 1280,
    height: 640,
  });
  for (const [i, scene] of ["lan", "status", "slots", "controls"].entries()) {
    await create(
      base +
        "-feature-0" +
        (i + 1) +
        "-" +
        (scene === "slots" ? material : scene) +
        "-en",
      { scene },
    );
  }
  await page.close();
}
try {
  await icons();
  await artwork();
} finally {
  await browser.close();
}

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from "vue";
import TemperatureTrend from "./TemperatureTrend.vue";
import mark from "../../assets/orca-cloud/flashforgecontrol-tile.svg?inline";
const strings = {
  en: {
    files: "Printer files",
    showFiles: "Load files",
    reloadFiles: "Reload files",
    filterFiles: "Filter by filename",
    noFiles: "No print files found on this printer.",
    noMatches: "No filenames match this filter.",
    readonly: "Read only",
    project: "Project filaments",
    compare: "Read project filaments",
    projectNote: "These are the slots configured in OrcaSlicer. Compare them with the printer slots before printing.",
    noProject: "OrcaSlicer did not report project filaments. Open a project and try again.",
    trend: "Recent readings, up to 30 min",
    autoCamera: "Refresh snapshots while visible",
    estimated: "Estimated time",
    filament: "Filament",
    unsupported: "This firmware does not support the request.",
    readAt: "Read at",
    refreshProject: "Refresh project filaments",
    tools: "Tools",
    lanMode: "Enable LAN-only mode on the printer and retry.",
    printerBusy: "The printer is busy. Check its status and try again later.",
    fileMissing: "The printer could not find this file. Reload the list.",
    edit: "Edit printer",
    keepCredentials: "Leave the connection fields blank to keep them. For a new address, enter both the serial number and check code.",
    nozzleModel: "Nozzle model",
    storageReading: "Free space (firmware units)",
    station: "Material station",
    subtitle: "LAN printer dashboard",
    printers: "Printers",
    add: "Add printer",
    name: "Name",
    address: "Private IPv4 address",
    serial: "Serial number",
    code: "Check code",
    save: "Save printer",
    cancel: "Cancel",
    remove: "Remove printer",
    removeConfirm: "Remove this printer and its saved credentials?",
    refresh: "Refresh",
    refreshing: "Connecting…",
    empty: "Add a printer to see its status.",
    status: "Status",
    progress: "Progress",
    layers: "Layers",
    remaining: "Remaining",
    materials: "Materials and tools",
    temperatures: "Temperatures",
    noData: "Not reported",
    emptySlot: "Empty",
    active: "Active",
    firmware: "Firmware",
    error: "Printer error",
    settings: "Settings",
    connection:
      "Could not reach printer or read its response. Check LAN mode and retry.",
    auth: "Printer rejected serial number or check code.",
    settingsError: "Could not save settings. Check all fields and try again.",
    unavailable: "OrcaSlicer bridge unavailable.",
    credentials:
      "Credentials are stored locally and sent over unencrypted LAN HTTP to this address only.",
    controls: "Printer controls",
    enable: "Enable commands for this printer",
    pause: "Pause",
    resume: "Resume",
    stop: "Cancel print",
    confirmation: "Confirm this action within 30 seconds",
    confirm: "Send command",
    commandError:
      "Command was not sent or its result is unknown. Refresh the printer before trying again.",
    chamber: "Chamber",
    camera: "Camera",
    cameraLoad: "Get camera frame",
    cameraLoading: "Loading camera…",
    cameraError:
      "Camera unavailable. Check whether this printer has a camera and try again.",
    elapsed: "Elapsed",
    commandsNote:
      "Commands are off by default. Each action requires confirmation of the current printer and job.",
    lang: "Language",
    theme: "Theme",
    auto: "System",
    light: "Light",
    dark: "Dark",
    minutes: "min",
    connected: "Connected",
    disconnected: "Not connected",
    retry: "Retry",
    setup: "Find the check code in the printer’s LAN-only mode settings.",
    nozzle: "Nozzle",
    leftNozzle: "Left nozzle",
    bed: "Bed",
    printing: "Printing",
    paused: "Paused",
    idle: "Idle",
    completed: "Completed",
    tool: "Tool",
    currentJob: "Current job",
    noJob: "No active job",
    permission: "Local network access was denied. Allow access and retry.",
    storage: "Saved settings are unavailable or invalid.",
    busy: "Another request is in progress. Try again.",
    removeTitle: "Remove printer?",
    cameraHint: "Load a current image from the printer camera.",
    expires: "Confirmation expired. Prepare the action again.",
    actionTitle: "Confirm printer action",
    commandSent: "Command sent. Refresh to see the printer state.",
    noPrinters: "No printers yet",
    addHint:
      "Add a Flashforge printer on your local network to see its status.",
    printerError: "Printer error",
    unknown: "An unexpected error occurred.",
    target: "Target printer",
    job: "File",
    cancelAction: "Keep printer",
    confirmRemove: "Remove printer",
    preparing: "Preparing…",
  },
  pt: {
    files: "Arquivos da impressora",
    showFiles: "Listar arquivos",
    reloadFiles: "Recarregar arquivos",
    filterFiles: "Filtrar por nome",
    noFiles: "Nenhum arquivo de impressão encontrado na impressora.",
    noMatches: "Nenhum nome corresponde ao filtro.",
    readonly: "Somente leitura",
    project: "Filamentos do projeto",
    compare: "Ler filamentos do projeto",
    projectNote: "Estes são os slots configurados no OrcaSlicer. Compare com os slots da impressora antes de imprimir.",
    noProject: "O OrcaSlicer não informou os filamentos. Abra um projeto e tente novamente.",
    trend: "Leituras recentes, até 30 min",
    autoCamera: "Atualizar imagens com o painel visível",
    estimated: "Tempo estimado",
    filament: "Filamento",
    unsupported: "O firmware não aceita esse pedido.",
    readAt: "Leitura às",
    refreshProject: "Atualizar filamentos do projeto",
    tools: "Ferramentas",
    lanMode: "Ative o modo somente LAN na impressora e tente novamente.",
    printerBusy: "A impressora está ocupada. Confira o estado e tente de novo mais tarde.",
    fileMissing: "A impressora não encontrou o arquivo. Recarregue a lista.",
    edit: "Editar impressora",
    keepCredentials: "Deixe os campos de conexão vazios para mantê-los. Ao mudar o endereço, informe o número de série e o código de verificação.",
    nozzleModel: "Modelo do bico",
    storageReading: "Espaço livre (unidade do firmware)",
    station: "Estação de filamentos",
    subtitle: "Painel da impressora na rede local",
    printers: "Impressoras",
    add: "Adicionar impressora",
    name: "Nome",
    address: "Endereço IPv4 privado",
    serial: "Número de série",
    code: "Código de verificação",
    save: "Salvar impressora",
    cancel: "Cancelar",
    remove: "Remover impressora",
    removeConfirm: "Remover esta impressora e as credenciais salvas?",
    refresh: "Atualizar",
    refreshing: "Conectando…",
    empty: "Adicione uma impressora para ver seu estado.",
    status: "Estado",
    progress: "Progresso",
    layers: "Camadas",
    remaining: "Tempo restante",
    materials: "Materiais e ferramentas",
    temperatures: "Temperaturas",
    noData: "Não informado",
    emptySlot: "Vazio",
    active: "Ativo",
    firmware: "Firmware",
    error: "Erro da impressora",
    settings: "Configurações",
    connection:
      "Não foi possível conectar ou ler a resposta. Confira o modo LAN e tente novamente.",
    auth: "A impressora recusou o número de série ou código de verificação.",
    settingsError:
      "Não foi possível salvar. Confira os campos e tente novamente.",
    unavailable: "Conexão com OrcaSlicer indisponível.",
    credentials:
      "Credenciais ficam armazenadas localmente e são enviadas por HTTP sem criptografia apenas a este endereço na rede local.",
    controls: "Controles da impressora",
    enable: "Ativar comandos para esta impressora",
    pause: "Pausar",
    resume: "Retomar",
    stop: "Cancelar impressão",
    confirmation: "Confirme esta ação em até 30 segundos",
    confirm: "Enviar comando",
    commandError:
      "O comando não foi enviado ou seu resultado é desconhecido. Atualize a impressora antes de tentar novamente.",
    chamber: "Câmara",
    camera: "Câmera",
    cameraLoad: "Obter imagem da câmera",
    cameraLoading: "Carregando câmera…",
    cameraError:
      "Câmera indisponível. Confira se esta impressora tem câmera e tente novamente.",
    elapsed: "Decorrido",
    commandsNote:
      "Comandos ficam desativados por padrão. Cada ação exige confirmação da impressora e do trabalho atuais.",
    lang: "Idioma",
    theme: "Tema",
    auto: "Sistema",
    light: "Claro",
    dark: "Escuro",
    minutes: "min",
    connected: "Conectada",
    disconnected: "Desconectada",
    retry: "Tentar novamente",
    setup:
      "Encontre o código de verificação nas configurações de modo somente LAN da impressora.",
    nozzle: "Bico",
    leftNozzle: "Bico esquerdo",
    bed: "Mesa",
    printing: "Imprimindo",
    paused: "Pausada",
    idle: "Ociosa",
    completed: "Concluída",
    tool: "Ferramenta",
    currentJob: "Trabalho atual",
    noJob: "Nenhum trabalho ativo",
    permission:
      "O acesso à rede local foi negado. Permita o acesso e tente novamente.",
    storage: "As configurações salvas estão indisponíveis ou são inválidas.",
    busy: "Outra solicitação está em andamento. Tente novamente.",
    removeTitle: "Remover impressora?",
    cameraHint: "Carregue uma imagem atual da câmera da impressora.",
    expires: "A confirmação expirou. Prepare a ação novamente.",
    actionTitle: "Confirmar ação da impressora",
    commandSent: "Comando enviado. Atualize para ver o estado da impressora.",
    noPrinters: "Nenhuma impressora",
    addHint:
      "Adicione uma impressora Flashforge na rede local para ver seu estado.",
    printerError: "Erro da impressora",
    unknown: "Ocorreu um erro inesperado.",
    target: "Impressora",
    job: "Arquivo",
    cancelAction: "Manter impressora",
    confirmRemove: "Remover impressora",
    preparing: "Preparando…",
  },
};
const language = ref(
  document.documentElement.lang.toLowerCase().startsWith("pt") ? "pt" : "en",
);
const t = computed(() => strings[language.value]);
const theme = ref("auto");
const printers = ref([]),
  active = ref(""),
  status = ref(null),
  frame = ref("");
const busy = ref(false),
  editing = ref(false),
  error = ref(""),
  notice = ref("");
const ticket = ref(null),
  confirmDialog = ref(null),
  removeDialog = ref(null);
const form = ref(emptyForm());
const editingId = ref("");
const files = ref(null), fileFilter = ref(""), projectSlots = ref(null);
const autoCamera = ref(false), readingAt = ref(0);
let cameraGeneration = 0;
const filteredFiles = computed(() => (files.value || []).filter(f => f.name.toLocaleLowerCase().includes(fileFilter.value.toLocaleLowerCase())));
function stopCamera() { cameraGeneration++; autoCamera.value = false; frame.value = ""; }
function hidden() {
  if (document.hidden) {
    stopCamera();
    readingAt.value = 0;
  }
}
function minutes(value) { return Math.round(value / 60) + " " + t.value.minutes; }
const selected = computed(() =>
  printers.value.find((p) => p.id === active.value),
);
const printerState = computed(() => status.value?.status?.toLowerCase() || "");
function stateText(state) {
  const code = state?.toLowerCase();
  if (["completed", "finished", "complete"].includes(code))
    return t.value.completed;
  return ["printing", "paused", "idle"].includes(code) ? t.value[code] : state;
}
function sensorText(label) {
  const labels = {
    Nozzle: t.value.nozzle,
    "Left nozzle": t.value.leftNozzle,
    Bed: t.value.bed,
    Chamber: t.value.chamber,
  };
  return labels[label] ?? label.replace(/^Tool /, t.value.tool + " ");
}
let seq = 0,
  poll,
  expiry,
  generation = 0,
  disposed = false,
  retryAction = null;
const pending = new Map();
function emptyForm() {
  return { name: "", host: "", serial: "", code: "" };
}
function request(type, fields = {}) {
  return new Promise((resolve, reject) => {
    if (!window.orca) return reject("unavailable");
    const id = ++seq;
    const timeout = setTimeout(() => {
      pending.delete(id);
      reject(type === "confirm_command" ? "commandError" : "connection");
    }, 15000);
    pending.set(id, { resolve, reject, timeout });
    window.orca.postMessage({ type, id, ...fields });
  });
}
function update(data) {
  printers.value = data.printers;
  active.value = data.active;
}
function clearView() {
  generation++;
  status.value = null;
  stopCamera();
  files.value = null; fileFilter.value = ""; projectSlots.value = null; readingAt.value = 0;
}
function applyTheme() {
  const dark =
    theme.value === "dark" ||
    (theme.value === "auto" &&
      matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
  document.documentElement.dataset.orcaUiTheme = dark ? "dark" : "light";
}
function setLanguage() {
  document.documentElement.lang = language.value === "pt" ? "pt-BR" : "en";
}
async function execute(work, { clearError = true } = {}) {
  if (busy.value || disposed) return false;
  busy.value = true;
  if (clearError) {
    error.value = "";
    notice.value = "";
  }
  try {
    await work();
    return true;
  } catch (e) {
    stopCamera();
    if (!disposed) error.value = typeof e === "string" ? e : "unknown";
    return false;
  } finally {
    busy.value = false;
  }
}
async function refresh(retry = false) {
  retryAction = () => refresh(true);
  if (
    !active.value ||
    editing.value ||
    ticket.value ||
    removeDialog.value?.open ||
    busy.value
  )
    return;
  const printer = active.value,
    gen = generation;
  const ok = await execute(async () => {
    try {
      const result = await request("refresh", { printer, retry });
      if (gen !== generation || active.value !== printer) return;
      const previous = status.value;
      if (previous && (
        result.file !== previous.file || result.status !== previous.status ||
        result.model !== previous.model ||
        (result.elapsed != null && previous.elapsed != null && result.elapsed < previous.elapsed) ||
        (result.progress != null && previous.progress != null && result.progress < previous.progress)
      )) stopCamera();
      status.value = result;
      if (!document.hidden) readingAt.value = Date.now();
    } catch (e) {
      if (gen === generation) clearView();
      throw e;
    }
  });
  if (ok && autoCamera.value && !document.hidden && gen === generation) await camera(false);
}
async function load() {
  const ok = await execute(async () => update(await request("hello")));
  if (ok) await refresh();
}
async function changePrinter(event) {
  const printer = event.target.value;
  clearView();
  const ok = await execute(async () =>
    update(await request("select", { printer })),
  );
  if (ok) await refresh();
  else event.target.value = active.value;
}
function edit(open, existing = false) {
  stopCamera();
  editing.value = open;
  editingId.value = open && existing ? active.value : "";
  form.value = { ...emptyForm(), name: existing ? selected.value?.name || "" : "" };
  error.value = "";
  notice.value = "";
}
async function save() {
  const values = { ...form.value, ...(editingId.value ? { printer: editingId.value } : {}) };
  const ok = await execute(async () => update(await request("save", values)));
  form.value.serial = "";
  form.value.code = "";
  if (ok) {
    edit(false);
    clearView();
    await refresh();
  }
}
async function remove() {
  removeDialog.value?.close();
  const printer = active.value;
  const ok = await execute(async () =>
    update(await request("remove", { printer })),
  );
  if (ok) {
    clearView();
    await refresh();
  }
}
async function camera(retry = true) {
  retryAction = () => camera(true);
  const printer = active.value,
    gen = generation, cameraGen = cameraGeneration;
  frame.value = "";
  await execute(async () => {
    const result = await request("camera", { printer, retry: retry === true });
    if (gen === generation && cameraGen === cameraGeneration && active.value === printer && !document.hidden && (retry === true || autoCamera.value))
      frame.value = "data:image/jpeg;base64," + result.jpeg;
  });
}
async function loadFiles() {
  const printer = active.value, gen = generation;
  retryAction = loadFiles;
  await execute(async () => {
    files.value = null;
    const result = await request("files", { printer, retry: true });
    if (gen === generation && printer === active.value) files.value = result;
  });
}
async function loadProject() {
  const printer = active.value, gen = generation;
  retryAction = loadProject;
  await execute(async () => {
    projectSlots.value = null;
    const result = await request("project", { printer, retry: true });
    if (gen === generation && printer === active.value) projectSlots.value = result;
  });
}
async function toggleCamera(event) {
  autoCamera.value = event.target.checked;
  if (autoCamera.value) await camera(true); else stopCamera();
}
async function toggleCommands(event) {
  stopCamera();
  const enabled = event.target.checked,
    printer = active.value;
  const ok = await execute(async () =>
    update(await request("commands", { printer, enabled })),
  );
  if (!ok) event.target.checked = !!selected.value?.commands;
}
async function prepare(action) {
  stopCamera();
  retryAction = () => prepare(action);
  const printer = active.value,
    gen = generation;
  await execute(async () => {
    const result = await request("prepare_command", {
      printer,
      action,
      retry: true,
    });
    if (gen !== generation || printer !== active.value) return;
    ticket.value = { ...result, printer };
    await nextTick();
    confirmDialog.value?.showModal();
    expiry = setTimeout(
      () => closeConfirm(true),
      Math.max(0, Math.min(30, Number(result.expires) || 0)) * 1000,
    );
  });
}
function closeConfirm(expired = false) {
  if (!ticket.value) return;
  clearTimeout(expiry);
  ticket.value = null;
  confirmDialog.value?.close();
  if (expired) error.value = "expires";
  void request("dismiss").catch(() => {});
}
async function sendCommand() {
  const receipt = ticket.value;
  if (!receipt || busy.value) return;
  clearTimeout(expiry);
  ticket.value = null;
  confirmDialog.value?.close();
  const ok = await execute(async () => {
    await request("confirm_command", {
      printer: receipt.printer,
      token: receipt.token,
    });
  });
  if (ok) {
    await refresh();
    notice.value = t.value.commandSent;
  }
}
function errorText(code) {
  return (
    t.value[code === "settings" ? "settingsError" : code] || t.value.unknown
  );
}
onMounted(() => {
  applyTheme();
  document.addEventListener("visibilitychange", hidden);
  if (window.orca)
    window.orca.onMessage((m) => {
      const p = pending.get(m?.id);
      if (m?.type !== "reply" || !p) return;
      clearTimeout(p.timeout);
      pending.delete(m.id);
      m.error ? p.reject(m.error) : p.resolve(m.result);
    });
  void load();
  poll = setInterval(() => {
    if (!document.hidden && !error.value) void refresh();
  }, 15000);
});
onUnmounted(() => {
  disposed = true;
  document.removeEventListener("visibilitychange", hidden);
  clearInterval(poll);
  clearTimeout(expiry);
  form.value = emptyForm();
  for (const p of pending.values()) {
    clearTimeout(p.timeout);
    p.reject("unavailable");
  }
  pending.clear();
});
</script>
<template>
  <main>
    <header class="topbar">
      <div class="brand">
        <span class="mark" aria-hidden="true"><img :src="mark" alt="" /></span>
        <div>
          <h1>Flashforge Control</h1>
          <p>{{ t.subtitle }}</p>
        </div>
      </div>
      <div class="preferences">
        <label
          >{{ t.lang
          }}<select v-model="language" @change="setLanguage">
            <option value="en">English</option>
            <option value="pt">Português (Brasil)</option>
          </select></label
        ><label
          >{{ t.theme
          }}<select v-model="theme" @change="applyTheme">
            <option value="auto">{{ t.auto }}</option>
            <option value="light">{{ t.light }}</option>
            <option value="dark">{{ t.dark }}</option>
          </select></label
        >
      </div>
    </header>
    <p v-if="error" class="notice error" role="alert">
      {{ errorText(error) }}
      <button
        v-if="
          selected &&
          !editing &&
          ['permission', 'connection', 'auth'].includes(error)
        "
        class="quiet"
        :disabled="busy"
        @click="retryAction?.()"
      >
        {{ t.retry }}
      </button>
    </p>
    <p v-if="notice" class="notice" role="status">{{ notice }}</p>
    <form v-if="editing" class="panel form" @submit.prevent="save">
      <p class="eyebrow">FLASHFORGE CONTROL</p>
      <h2>{{ editingId ? t.edit : t.add }}</h2>
      <p class="hint">{{ editingId ? t.keepCredentials : t.setup }}</p>
      <div class="form-grid">
        <label
          >{{ t.name
          }}<input
            v-model="form.name"
            required
            maxlength="80"
            autocomplete="off"
            :disabled="busy" /></label
        ><label
          >{{ t.address
          }}<input
            v-model="form.host"
            :required="!editingId"
            inputmode="decimal"
            autocomplete="off"
            :disabled="busy" /></label
        ><label
          >{{ t.serial
          }}<input
            v-model="form.serial"
            :required="!editingId"
            maxlength="128"
            autocomplete="off"
            :disabled="busy" /></label
        ><label
          >{{ t.code
          }}<input
            v-model="form.code"
            :required="!editingId"
            type="password"
            maxlength="128"
            autocomplete="new-password"
            :disabled="busy"
        /></label>
      </div>
      <p class="hint">{{ t.credentials }}</p>
      <div class="actions">
        <button
          type="button"
          class="quiet"
          :disabled="busy"
          @click="edit(false)"
        >
          {{ t.cancel }}</button><button class="primary" :disabled="busy">
          {{ t.save }}
        </button>
      </div>
    </form>
    <template v-else
      ><section v-if="!selected" class="panel empty">
        <p class="eyebrow">FLASHFORGE CONTROL</p>
        <h2>{{ t.noPrinters }}</h2>
        <p class="hint">{{ t.addHint }}</p>
        <button class="primary" :disabled="busy" @click="edit(true)">
          {{ t.add }}
        </button>
      </section>
      <template v-else
        ><section class="toolbar">
          <label class="printer-select"
            >{{ t.printers
            }}<select :value="active" :disabled="busy" @change="changePrinter">
              <option v-for="p in printers" :key="p.id" :value="p.id">
                {{ p.name }}
              </option>
            </select></label
          ><span class="connection"
            ><i :class="{ online: status }"></i
            >{{ status ? t.connected : t.disconnected }}</span
          >
          <div class="toolbar-actions">
            <button class="quiet" :disabled="busy" @click="refresh(true)">
              {{ busy ? t.refreshing : t.refresh }}</button><button
              class="quiet"
              :disabled="busy"
              @click="edit(true)"
            >
              {{ t.add }}
            </button><button class="quiet" :disabled="busy" @click="edit(true, true)">{{ t.edit }}</button>
          </div>
        </section>
        <section class="panel job">
          <div class="heading">
            <div>
              <p class="eyebrow">
                {{ selected.name }}
                <span v-if="status?.model">· {{ status.model }}</span>
              </p>
              <h2>{{ t.currentJob }}</h2>
            </div>
            <span v-if="status?.status" class="state">{{
              stateText(status.status)
            }}</span>
          </div>
          <p class="file">{{ status?.file || (status ? t.noJob : "—") }}</p>
          <div v-if="status?.progress != null" class="progress">
            <progress
              :value="status.progress"
              max="100"
              :aria-label="t.progress"
            ></progress
            ><strong>{{ status.progress }}%</strong>
          </div>
          <div class="metrics">
            <div>
              <span>{{ t.layers }}</span><strong>{{
                status?.layer != null && status?.layers != null
                  ? status.layer + " / " + status.layers
                  : "—"
              }}</strong>
            </div>
            <div>
              <span>{{ t.remaining }}</span><strong>{{
                status?.remaining != null
                  ? Math.round(status.remaining / 60) + " " + t.minutes
                  : "—"
              }}</strong>
            </div>
            <div><span>{{ t.elapsed }}</span><strong>{{ status?.elapsed != null ? minutes(status.elapsed) : "—" }}</strong></div>
            <div><span>{{ t.nozzleModel }}</span><strong>{{ status?.nozzle_model || "—" }}</strong></div>
            <div><span>{{ t.storageReading }}</span><strong>{{ status?.disk_remaining ?? "—" }}</strong></div>
            <div>
              <span>{{ t.firmware }}</span><strong>{{
                status?.firmware || "—"
              }}</strong>
            </div>
          </div>
          <p v-if="status?.error && status.error !== '0'" class="notice error">
            {{ t.printerError }}: {{ status.error }}
          </p>
          <div v-if="selected.commands" class="actions">
            <button
              class="quiet"
              :disabled="busy || printerState !== 'printing'"
              @click="prepare('pause')"
            >
              {{ t.pause }}</button><button
              class="quiet"
              :disabled="busy || printerState !== 'paused'"
              @click="prepare('continue')"
            >
              {{ t.resume }}</button
            ><button
              class="quiet destructive"
              :disabled="busy || !['printing', 'paused'].includes(printerState)"
              @click="prepare('cancel')"
            >
              {{ t.stop }}
            </button>
          </div>
        </section>
        <div class="cards">
          <section class="panel">
            <h2>{{ t.temperatures }}</h2>
            <div
              v-if="status?.temperatures?.length"
              v-for="temp in status.temperatures"
              :key="temp.label"
              class="temperature"
            >
              <span>{{ sensorText(temp.label) }}</span><TemperatureTrend :key="active + temp.label" :value="temp.current" :at="readingAt" :label="sensorText(temp.label) + ' · ' + t.trend" /><strong
                >{{ temp.current ?? "—" }} °C
                <small v-if="temp.target != null"
                  >/ {{ temp.target }} °C</small
                ></strong
              >
            </div>
            <p v-else class="hint">{{ t.noData }}</p>
          </section>
          <section class="panel">
            <h2>{{ t.camera }}</h2>
            <img v-if="frame" :src="frame" :alt="t.camera" class="camera" />
            <p v-else class="hint">{{ t.cameraHint }}</p>
            <label class="toggle"><input type="checkbox" :checked="autoCamera" :disabled="busy" @change="toggleCamera" />{{ t.autoCamera }}</label>
            <button class="quiet" :disabled="busy" @click="camera(true)">
              {{ t.cameraLoad }}
            </button>
          </section>
        </div>
        <section class="panel">
          <h2>{{ t.materials }}</h2>
          <ul v-if="status?.slots?.length" class="slots">
            <li v-for="slot in status.slots" :key="slot.id">
              <div class="slot-title">
                <i
                  :style="{ backgroundColor: slot.color || 'transparent' }"
                ></i>
                #{{ slot.id }}
              </div>
              <strong>{{ slot.present === false ? t.emptySlot : slot.material || t.noData }}</strong><small
                v-if="slot.active"
                >{{ t.active }}</small
              >
            </li>
          </ul>
          <p v-else class="hint">{{ t.noData }}</p>
        </section>
        <section class="panel">
          <h2>{{ t.project }}</h2><p class="hint">{{ t.projectNote }}</p>
          <button class="quiet" :disabled="busy" @click="loadProject">{{ projectSlots ? t.refreshProject : t.compare }}</button>
          <ul v-if="projectSlots?.status === 'ok'" class="slots"><li v-for="slot in projectSlots.slots" :key="slot.slot"><div class="slot-title"><i :style="{backgroundColor: slot.color || 'transparent'}"></i>#{{ slot.slot }}</div><strong>{{ slot.material || t.noData }}</strong><small v-if="slot.color">{{ slot.color }}</small></li></ul>
          <p v-else-if="projectSlots" class="hint">{{ t.noProject }}</p>
        </section>
        <section class="panel">
          <h2>{{ t.files }} <small>{{ t.readonly }}</small></h2>
          <button class="quiet" :disabled="busy" @click="loadFiles">{{ files ? t.reloadFiles : t.showFiles }}</button>
          <template v-if="files"><label>{{ t.filterFiles }}<input v-model="fileFilter" type="search" /></label>
            <p v-if="!filteredFiles.length" class="hint">{{ files.length ? t.noMatches : t.noFiles }}</p>
            <ul v-else class="file-list"><li v-for="file in filteredFiles" :key="file.name"><strong>{{ file.name }}</strong><span v-if="file.printing_time != null">{{ t.estimated }}: {{ minutes(file.printing_time) }}</span><span v-if="file.filament_weight != null">{{ t.filament }}: {{ file.filament_weight }} g</span><span v-if="file.tool_count != null">{{ t.tools }}: {{ file.tool_count }}</span><span v-if="file.uses_station != null">{{ t.station }}: {{ file.uses_station ? '✓' : '—' }}</span></li></ul>
          </template>
        </section>
        <section class="panel settings">
          <h2>{{ t.controls }}</h2>
          <label class="toggle"
            ><input
              type="checkbox"
              :checked="selected.commands"
              :disabled="busy"
              @change="toggleCommands"
            />{{ t.enable }}</label
          >
          <p class="hint">{{ t.commandsNote }}</p>
          <button
            class="quiet destructive"
            :disabled="busy"
            @click="removeDialog?.showModal()"
          >
            {{ t.remove }} · {{ selected.name }}
          </button>
        </section></template
      ></template
    >
    <dialog
      aria-labelledby="remove-title"
      ref="removeDialog"
      @cancel.prevent="removeDialog?.close()"
    >
      <h2 id="remove-title">{{ t.removeTitle }}</h2>
      <p>{{ t.removeConfirm }}</p>
      <p>
        <strong>{{ selected?.name }}</strong>
      </p>
      <div class="actions">
        <button class="quiet" autofocus @click="removeDialog?.close()">
          {{ t.cancelAction }}</button><button
          class="danger"
          :disabled="busy"
          @click="remove"
        >
          {{ t.confirmRemove }}
        </button>
      </div>
    </dialog>
    <dialog
      aria-labelledby="action-title"
      ref="confirmDialog"
      @cancel.prevent="closeConfirm()"
    >
      <template v-if="ticket"
        ><h2 id="action-title">{{ t.actionTitle }}</h2>
        <p class="hint">{{ t.confirmation }}</p>
        <dl class="receipt">
          <div>
            <dt>{{ t.target }}</dt>
            <dd>{{ ticket.name }}</dd>
          </div>
          <div>
            <dt>{{ t.job }}</dt>
            <dd>{{ ticket.file }}</dd>
          </div>
          <div>
            <dt>{{ t.status }}</dt>
            <dd>{{ stateText(ticket.state) }}</dd>
          </div>
          <div>
            <dt>{{ t.progress }}</dt>
            <dd>{{ Math.round(ticket.progress * 100) }}%</dd>
          </div>
          <div>
            <dt>{{ t.elapsed }}</dt>
            <dd>{{ Math.round(ticket.duration / 60) }} {{ t.minutes }}</dd>
          </div>
        </dl>
        <p>
          <strong>{{
            ticket.action === "pause"
              ? t.pause
              : ticket.action === "continue"
                ? t.resume
                : t.stop
          }}</strong>
        </p>
        <div class="actions">
          <button class="quiet" autofocus @click="closeConfirm()">
            {{ t.cancel }}</button><button
            class="primary"
            :disabled="busy"
            @click="sendCommand"
          >
            {{ t.confirm }}
          </button>
        </div></template
      >
    </dialog>
  </main>
</template>

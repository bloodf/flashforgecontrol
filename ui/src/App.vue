<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from "vue";
import TemperatureTrend from "./TemperatureTrend.vue";
import mark from "../../assets/orca-cloud/flashforgecontrol-tile.svg?inline";
const strings = {
  en: {
    connectionType: "Connection type",
    stockConnection: "Flashforge LAN (8898)",
    moonConnection: "Moonraker / Z-Mod (read only)",
    moonPort: "Moonraker port",
    moonNote: "Read-only status over local HTTP. Use a trusted network. Commands, files and camera are unavailable for this connection.",
    files: "Printer files",
    showFiles: "Load files",
    reloadFiles: "Reload files",
    filterFiles: "Filter by filename",
    noFiles: "No print files found on this printer.",
    noMatches: "No filenames match this filter.",
    readonly: "Read only",
    project: "Project filaments",
    compare: "Read project filaments",
    projectNote: "Compare material and RGB with the loaded spools. Refresh after editing the project. No slot is assigned.",
    sameFilament: "Same material and RGB",
    noFilamentMatch: "No confirmed exact match",
    missingFilamentData: "Insufficient data",
    noProject: "OrcaSlicer did not report project filaments. Open a project and try again.",
    trend: "Recent readings, up to 30 min",
    autoCamera: "Refresh snapshots while visible",
    fastCamera: "Faster preview (every 5 seconds)",
    enlargeCamera: "Enlarge camera preview",
    closeCamera: "Close preview",
    finishAt: "Estimated finish",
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
    moonDenied: "Moonraker denied access. This connection does not support API keys. Check access with your network administrator.",
    settingsError: "Could not save settings. Check all fields and try again.",
    unavailable: "OrcaSlicer bridge unavailable.",
    credentials:
      "Credentials are stored locally and sent over unencrypted LAN HTTP to this address only.",
    controls: "Printer controls",
    enable: "Enable commands for this printer",
    pause: "Pause",
    resume: "Resume",
    stop: "Cancel print",
    chamberLight: "Chamber light",
    lightOn: "On",
    lightOff: "Off",
    turnOn: "Turn on chamber light",
    turnOff: "Turn off chamber light",
    lightVerified: "The printer reported the requested light state.",
    lightUnverified: "The printer did not confirm the light change. Check the light before trying again.",
    door: "Door",
    doorOpen: "Open",
    doorClosed: "Closed",
    speed: "Speed reported by printer",
    inUse: "In use",
    confirmation: "Confirm this action within 30 seconds",
    confirm: "Send command",
    commandError:
      "Command was not sent or its result is unknown. Refresh the printer before trying again.",
    chamber: "Chamber",
    camera: "Camera",
    cameraLoad: "Get camera frame",
    cameraWaiting: "Refresh the printer to check its state. During a print, the camera needs a file name and elapsed time.",
    cameraLoading: "Loading camera…",
    cameraError:
      "Camera unavailable. Check whether this printer has a camera and try again.",
    elapsed: "Elapsed",
    commandsNote:
      "Commands are off by default and depend on firmware support. Check the physical printer and the current job or light state before sending.",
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
    loading: "Loading printers…",
    age: "Sample age",
    stale: "Out of date",
    uniqueNames: "Use a unique name for each printer across all windows and plugins.",
    filesError: "Could not load the printer’s file list.",
    conflict: "Settings changed in another window. Review the updated list and make your change again.",
    storage: "Cannot read or save settings. Check storage access. If printers.json is damaged, keep a copy, restore a valid backup and retry.",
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
    spoolHint: "Spool details come from Spooler, read only. A spool appears beside a slot when its Spoolman location is “{name} A1” to “{name} A16” and this printer name is unique in Spoolman.",
    spoolState: {
      absent: "Spooler isn't running in this OrcaSlicer. Spool details are unavailable.",
      waiting: "Waiting for Spooler to read Spoolman. Open Spooler to refresh its stock.",
      stale: "Spooler's stock is more than 2 minutes old. Open Spooler to refresh it. No spool is shown meanwhile.",
      update: "This Spooler version doesn't share its stock. Update Spooler.",
      not_spoolman: "Spooler's spool source isn't Spoolman, so no spool is shown.",
      invalid_origin: "Spooler's Spoolman address can't be verified, so no spool is shown.",
      error: "Spooler couldn't read Spoolman, so no spool is shown.",
      invalid: "Spooler's stock couldn't be read, so no spool is shown.",
      changed: "Spooler's stock changed during the reading. The next reading updates it.",
      name_conflict: "Another printer uses this name. Give each printer a unique name in Spoolman to see its spools.",
    },
    spoolReason: {
      duplicate: "More than one spool has this location",
      ambiguous: "This location is also another printer's name",
      station: "Station readings held",
      no_slot: "The printer doesn't report this position",
      empty: "Slot not reported as loaded",
      incomplete: "Spool or slot details missing",
      material: "Material differs from the printer",
      colour: "Color differs from the printer",
    },
    position: "Position",
    spoolLabel: "Spool",
    stationHeld: "Station readings held while the station reports an operation",
    stationCode: "Station code",
    stages: { idle: "Idle", load: "Loading", unload: "Unloading", cancel: "Canceling" },
    stageUnknown: "No documented meaning",
    notReported: "not reported",
    loadSlot: "load slot",
  },
  pt: {
    connectionType: "Tipo de conexão",
    stockConnection: "Flashforge LAN (8898)",
    moonConnection: "Moonraker / Z-Mod (somente leitura)",
    moonPort: "Porta do Moonraker",
    moonNote: "Estado em somente leitura por HTTP local. Use uma rede confiável. Comandos, arquivos e câmera não estão disponíveis nesta conexão.",
    files: "Arquivos da impressora",
    showFiles: "Listar arquivos",
    reloadFiles: "Recarregar arquivos",
    filterFiles: "Filtrar por nome",
    noFiles: "Nenhum arquivo de impressão encontrado na impressora.",
    noMatches: "Nenhum nome corresponde ao filtro.",
    readonly: "Somente leitura",
    project: "Filamentos do projeto",
    compare: "Ler filamentos do projeto",
    projectNote: "Compare o material e a cor RGB com as bobinas carregadas. Atualize após editar o projeto. Nenhuma posição é atribuída.",
    sameFilament: "Mesmo material e RGB",
    noFilamentMatch: "Nenhuma correspondência exata confirmada",
    missingFilamentData: "Dados insuficientes",
    noProject: "O OrcaSlicer não informou os filamentos. Abra um projeto e tente novamente.",
    trend: "Leituras recentes, até 30 min",
    autoCamera: "Atualizar imagens com o painel visível",
    fastCamera: "Prévia mais frequente (a cada 5 segundos)",
    enlargeCamera: "Ampliar prévia da câmera",
    closeCamera: "Fechar prévia",
    finishAt: "Previsão de término",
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
    moonDenied: "O Moonraker negou o acesso. Esta conexão não aceita chaves de API. Consulte o administrador da rede.",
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
    chamberLight: "Luz da câmara",
    lightOn: "Ligada",
    lightOff: "Desligada",
    turnOn: "Ligar luz da câmara",
    turnOff: "Desligar luz da câmara",
    lightVerified: "A impressora confirmou o estado solicitado da luz.",
    lightUnverified: "A impressora não confirmou a mudança. Confira a luz antes de tentar novamente.",
    door: "Porta",
    doorOpen: "Aberta",
    doorClosed: "Fechada",
    speed: "Velocidade informada pela impressora",
    inUse: "Em uso",
    confirmation: "Confirme esta ação em até 30 segundos",
    confirm: "Enviar comando",
    commandError:
      "O comando não foi enviado ou seu resultado é desconhecido. Atualize a impressora antes de tentar novamente.",
    chamber: "Câmara",
    camera: "Câmera",
    cameraLoad: "Obter imagem da câmera",
    cameraWaiting: "Atualize o estado da impressora. Durante uma impressão, a câmera precisa do nome do arquivo e do tempo decorrido.",
    cameraLoading: "Carregando câmera…",
    cameraError:
      "Câmera indisponível. Confira se esta impressora tem câmera e tente novamente.",
    elapsed: "Decorrido",
    commandsNote:
      "Os comandos começam desativados e dependem do firmware. Confira a impressora física e o trabalho atual ou o estado da luz antes de enviar.",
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
    loading: "Carregando impressoras…",
    age: "Idade da leitura",
    stale: "Leitura vencida",
    uniqueNames: "Use um nome único para cada impressora em todas as janelas e plugins.",
    filesError: "Não foi possível listar os arquivos da impressora.",
    conflict: "Outra janela alterou as configurações. Confira a lista atualizada e refaça a alteração.",
    storage: "Não foi possível ler ou salvar as configurações. Confira o acesso ao armazenamento. Se printers.json estiver danificado, preserve uma cópia, restaure um backup válido e tente novamente.",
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
    spoolHint: "Os dados das bobinas vêm do Spooler, somente leitura. Uma bobina aparece ao lado da posição quando a localização no Spoolman é “{name} A1” a “{name} A16” e o nome desta impressora é único no Spoolman.",
    spoolState: {
      absent: "O Spooler não está em execução neste OrcaSlicer. Os dados das bobinas estão indisponíveis.",
      waiting: "Aguardando o Spooler ler o Spoolman. Abra o Spooler para atualizar o estoque.",
      stale: "O estoque do Spooler tem mais de 2 minutos. Abra o Spooler para atualizá-lo. Nenhuma bobina é exibida até lá.",
      update: "Esta versão do Spooler não compartilha o estoque. Atualize o Spooler.",
      not_spoolman: "A origem das bobinas no Spooler não é o Spoolman, então nenhuma bobina é exibida.",
      invalid_origin: "Não foi possível verificar o endereço do Spoolman no Spooler, então nenhuma bobina é exibida.",
      error: "O Spooler não conseguiu ler o Spoolman, então nenhuma bobina é exibida.",
      invalid: "Não foi possível ler o estoque do Spooler, então nenhuma bobina é exibida.",
      changed: "O estoque do Spooler mudou durante a leitura. A próxima leitura o atualiza.",
      name_conflict: "Outra impressora usa este nome. Dê um nome único a cada impressora no Spoolman para ver as bobinas.",
    },
    spoolReason: {
      duplicate: "Mais de uma bobina tem esta localização",
      ambiguous: "Esta localização também é o nome de outra impressora",
      station: "Leituras da estação retidas",
      no_slot: "A impressora não informa esta posição",
      empty: "Posição não informada como carregada",
      incomplete: "Faltam dados da bobina ou da posição",
      material: "Material diferente do informado pela impressora",
      colour: "Cor diferente da informada pela impressora",
    },
    position: "Posição",
    spoolLabel: "Bobina",
    stationHeld: "Leituras da estação retidas enquanto a estação informa uma operação",
    stationCode: "Código da estação",
    stages: { idle: "Ociosa", load: "Carregando", unload: "Descarregando", cancel: "Cancelando" },
    stageUnknown: "Sem significado documentado",
    notReported: "não informado",
    loadSlot: "posição em carga",
  },
};
const language = ref(
  document.documentElement.lang.toLowerCase().startsWith("pt") ? "pt" : "en",
);
const t = computed(() => strings[language.value]);
const theme = ref("auto");
const printers = ref([]),
  active = ref(""),
  loaded = ref(false),
  sample = ref(null),
  frame = ref("");
const busy = ref(false),
  editing = ref(false),
  error = ref(""),
  auxiliary = ref(""),
  notice = ref("");
const ticket = ref(null),
  confirmDialog = ref(null),
  removeDialog = ref(null);
const form = ref(emptyForm());
const editingId = ref("");
const files = ref(null), fileFilter = ref(""), projectSlots = ref(null);
const autoCamera = ref(false), fastCamera = ref(false), readingAt = ref(0), now = ref(Date.now()), cameraDialog = ref(null);
const capturedAt = ref(0);
let cameraGeneration = 0, frameExpiry, sampleStarted;
const filteredFiles = computed(() => (files.value || []).filter(f => f.name.toLocaleLowerCase().includes(fileFilter.value.toLocaleLowerCase())));
function stopCamera() {
  cameraGeneration++;
  clearTimeout(frameExpiry);
  autoCamera.value = false;
  fastCamera.value = false;
  frame.value = "";
  capturedAt.value = 0;
  cameraDialog.value?.close();
}
function sameCameraJob(a, b) {
  const state = a?.status?.toLowerCase();
  if (!state || state !== b?.status?.toLowerCase() || a.file !== b.file || a.model !== b.model) return false;
  if (a.run === "" || a.run !== b.run) return false;
  if (["idle", "standby", "completed", "complete", "finished"].includes(state)) return true;
  const interval = (performance.now() - sampleStarted) / 1000;
  return ["printing", "paused"].includes(state) && !!a.file &&
    (a === b || a.run != null ||
      (interval >= 0 && interval + 1 < b.elapsed && b.elapsed <= a.elapsed + interval + 1)) &&
    Number.isFinite(a.elapsed) && Number.isFinite(b.elapsed) && b.elapsed >= a.elapsed &&
    (a.progress == null || (b.progress != null && b.progress >= a.progress));
}
const fresh = computed(() => !!readingAt.value && now.value >= readingAt.value && now.value - readingAt.value < 30000);
const status = computed(() => fresh.value ? sample.value : null);
const age = computed(() => Math.floor((now.value - readingAt.value) / 1000));
const cameraReady = computed(() => fresh.value && sameCameraJob(status.value, status.value));
const captureTime = computed(() => new Date(capturedAt.value).toLocaleTimeString(language.value === "pt" ? "pt-BR" : "en"));
function filamentMatch(slot) {
  const { station, station_count, slots } = status.value || {};
  const material = slot.material.trim().toUpperCase();
  if (!fresh.value || !(station || station_count) || !slots?.length ||
      !material || ["?", "-", "UNKNOWN", "N/A", "NONE"].includes(material) || !slot.color)
    return t.value.missingFilamentData;
  const matches = slots.filter(s => s.present === true && s.material.trim().toUpperCase() === material &&
    s.color.toUpperCase() === slot.color.toUpperCase());
  if (!matches.length) return t.value.noFilamentMatch;
  return t.value.sameFilament + " · " + matches.map(s => slotLabel(s.id)).join(", ");
}
// IFS positions use their Spoolman location letter (A1 to A16): AD5X station readings, and Z-Mod's physical slots.
// The Creator 5 material station and a single legacy slot keep "#n".
const ifs = computed(() => {
  const s = status.value;
  if (selected.value?.kind === "moonraker") return !!s?.station_count;
  return !!s?.station_stage && (s.model || "").trim().toLowerCase().replace(/^flashforge /, "") === "ad5x";
});
function slotLabel(id) { return (ifs.value ? "A" : "#") + id; }
const spoolPanel = computed(() => {
  const panel = status.value?.spools;
  const family = selected.value?.kind === "moonraker" ? "flashforge-moonraker" : "flashforge-lan";
  return panel?.plugin === "flashforgecontrol" && panel.family === family ? panel : null;
});
function spoolFor(id) { return spoolPanel.value?.slots.find(s => s.slot === id) || null; }
const spoolExtra = computed(() => (spoolPanel.value?.slots || []).filter(s => !status.value?.slots?.some(x => x.id === s.slot)));
const spoolNote = computed(() => {
  const state = spoolPanel.value?.state;
  return state && state !== "ok" ? t.value.spoolState[state] || t.value.unknown : "";
});
const spoolHint = computed(() => t.value.spoolHint.replaceAll("{name}", selected.value?.name || ""));
function grams(value) {
  return Math.round(value).toLocaleString(language.value === "pt" ? "pt-BR" : "en") + " g";
}
const stageText = computed(() => {
  const s = status.value?.station_stage;
  if (!s || (!s.held && !s.action && !s.step && !s.slot)) return "";
  const code = (v) => (v == null ? t.value.notReported : v);
  const raw = "stateAction=" + code(s.action) + " · stateStep=" + code(s.step) +
    (s.slot ? " · " + t.value.loadSlot + " " + s.slot : "");
  return (s.held ? t.value.stationHeld : t.value.stationCode) + ": " +
    (s.label ? t.value.stages[s.label] : t.value.stageUnknown) + " (" + raw + ")";
});
function hidden() {
  if (document.hidden) {
    generation++;
    closeConfirm();
    stopCamera();
    readingAt.value = 0;
  } else if (!error.value) void refresh();
}
function minutes(value) { return Math.round(value / 60) + " " + t.value.minutes; }
const selected = computed(() =>
  printers.value.find((p) => p.id === active.value),
);
const printerState = computed(() => status.value?.status?.toLowerCase() || "");
const finishTime = computed(() => {
  const seconds = status.value?.remaining, at = readingAt.value;
  if (printerState.value !== "printing" || !fresh.value ||
      !Number.isFinite(seconds) || seconds < 0 || seconds > 315360000) return "";
  const finish = new Date(at + seconds * 1000), today = new Date(at);
  const options = {hour: "numeric", minute: "2-digit"};
  if (finish.toDateString() !== today.toDateString()) Object.assign(options, {year: "numeric", month: "short", day: "numeric"});
  return new Intl.DateTimeFormat(language.value === "pt" ? "pt-BR" : "en", options).format(finish);
});
function stateText(state) {
  const code = state?.toLowerCase();
  if (code === "standby") return t.value.idle;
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
  fastPoll,
  expiry,
  generation = 0,
  disposed = false,
  bridge, revision, ageTimer, retryAuxiliary, retryAction;
const pending = new Map();
function emptyForm() {
  return { name: "", host: "", serial: "", code: "", kind: "flashforge", port: 7125 };
}
function request(type, fields = {}) {
  return new Promise((resolve, reject) => {
    if (!window.orca?.postMessage) return reject("unavailable");
    const id = ++seq;
    const timeout = setTimeout(() => {
      pending.delete(id);
      reject(type === "confirm_command" ? "commandError" : type === "hello" ? "unavailable" : "connection");
    }, 15000);
    pending.set(id, { resolve, reject, timeout });
    try {
      window.orca.postMessage({ type, id, revision, ...fields });
    } catch {
      clearTimeout(timeout);
      pending.delete(id);
      reject(type === "confirm_command" ? "commandError" : "unavailable");
    }
  });
}
function update(data) {
  revision = data.revision;
  printers.value = data.printers;
  active.value = data.active;
}
function clearView() {
  generation++;
  sample.value = null;
  auxiliary.value = "";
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
async function execute(work, retryOptional) {
  if (busy.value || disposed) return false;
  busy.value = true;
  error.value = "";
  notice.value = "";
  if (retryOptional) auxiliary.value = "";
  try {
    await work();
    return true;
  } catch (e) {
    stopCamera();
    if (disposed) return false;
    const code = typeof e === "string" ? e : "unknown";
    if (code === "storage" || code === "conflict") {
      closeConfirm();
      clearView();
      edit(false);
      if (code === "storage") {
        loaded.value = false;
        printers.value = [];
        active.value = "";
      }
    } else if (retryOptional && readingAt.value) {
      auxiliary.value = retryOptional === loadFiles && code === "connection" ? "filesError" : code;
      retryAuxiliary = retryOptional;
      return false;
    }
    error.value = code;
    return false;
  } finally {
    busy.value = false;
  }
}
async function refresh(retry = false) {
  if (
    !active.value ||
    editing.value ||
    ticket.value ||
    removeDialog.value?.open ||
    busy.value
  )
    return;
  retryAction = () => refresh(true);
  const printer = active.value,
    gen = generation;
  const ok = await execute(async () => {
    try {
      const requestedAt = Date.now(), started = performance.now();
      const result = await request("refresh", { printer, retry });
      if (gen !== generation || active.value !== printer) return;
      const previous = status.value;
      if (previous && !sameCameraJob(previous, result)) stopCamera();
      sampleStarted = started;
      sample.value = result;
      if (!document.hidden) { readingAt.value = requestedAt; now.value = Date.now(); }
    } catch (e) {
      if (gen === generation) clearView();
      throw e;
    }
  });
  if (ok && autoCamera.value && !document.hidden && gen === generation) await camera(false);
}
async function load() {
  const ok = await execute(async () => {
    if (!window.orca?.onMessage) throw "unavailable";
    if (bridge !== window.orca) {
      window.orca.onMessage(receive);
      bridge = window.orca;
    }
    update(await request("hello"));
    loaded.value = true;
  });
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
  form.value = { ...emptyForm(), name: existing ? selected.value?.name || "" : "", kind: existing ? selected.value?.kind || "flashforge" : "flashforge", port: existing ? selected.value?.port || 7125 : 7125 };
  error.value = "";
  notice.value = "";
}
async function save() {
  const { name, host, kind, port, serial, code } = form.value;
  const values = { name, host, kind,
    ...(kind === "moonraker" ? { port: Number(port) } : { serial, code }),
    ...(editingId.value ? { printer: editingId.value } : {}) };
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
  const printer = active.value, job = status.value,
    gen = generation, cameraGen = cameraGeneration;
  if (!cameraReady.value || document.hidden) { stopCamera(); return; }
  await execute(async () => {
    const result = await request("camera", { printer, retry: retry === true });
    if (gen !== generation || cameraGen !== cameraGeneration || active.value !== printer || document.hidden) return;
    const requestedAt = Date.now(), started = performance.now();
    let latest;
    try {
      latest = await request("refresh", { printer, retry: false });
    } catch (e) {
      if (gen !== generation || cameraGen !== cameraGeneration) return;
      clearView();
      retryAction = () => refresh(true);
      throw e;
    }
    if (gen !== generation || cameraGen !== cameraGeneration || active.value !== printer || document.hidden) return;
    const unchanged = sameCameraJob(job, latest);
    sampleStarted = started;
    sample.value = latest;
    readingAt.value = requestedAt; now.value = Date.now();
    if (!unchanged) { stopCamera(); return; }
    if ((retry === true || autoCamera.value) && cameraReady.value) {
      capturedAt.value = requestedAt;
      frame.value = "data:image/jpeg;base64," + result.jpeg;
      clearTimeout(frameExpiry);
      frameExpiry = setTimeout(stopCamera, 30000 - (now.value - requestedAt));
    }
  }, () => camera(true));
}
async function loadFiles() {
  const printer = active.value, gen = generation;
  await execute(async () => {
    files.value = null;
    const result = await request("files", { printer, retry: true });
    if (gen === generation && printer === active.value) files.value = result;
  }, loadFiles);
}
async function loadProject() {
  const printer = active.value, gen = generation;
  await execute(async () => {
    projectSlots.value = null;
    const result = await request("project", { printer, retry: true });
    if (gen === generation && printer === active.value) projectSlots.value = result;
  }, loadProject);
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
  now.value = Date.now();
  if (!fresh.value || document.hidden) return;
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
    now.value = Date.now();
    if (gen !== generation || printer !== active.value || !fresh.value || document.hidden) {
      void request("dismiss").catch(() => {});
      return;
    }
    ticket.value = { ...result, printer };
    await nextTick();
    if (document.hidden) return closeConfirm();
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
  now.value = Date.now();
  if (!fresh.value || document.hidden) return closeConfirm(true);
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
    if (receipt.printer !== active.value || error.value) return;
    if (receipt.light != null) {
      if (status.value?.light === (receipt.action === "light_on")) notice.value = t.value.lightVerified;
      else error.value = "lightUnverified";
    } else notice.value = t.value.commandSent;
  }
}
function errorText(code) {
  return (
    t.value[code === "settings" ? "settingsError" : code] || t.value.unknown
  );
}
function receive(m) {
  const p = pending.get(m?.id);
  if (m?.type !== "reply" || !p) return;
  clearTimeout(p.timeout);
  pending.delete(m.id);
  if (m.error === "conflict") update(m.result);
  m.error ? p.reject(m.error) : p.resolve(m.result);
}
onMounted(() => {
  applyTheme();
  document.addEventListener("visibilitychange", hidden);
  ageTimer = setInterval(() => {
    now.value = Date.now();
    if (!fresh.value) {
      if (ticket.value) closeConfirm(true);
      if (frame.value || autoCamera.value) stopCamera();
    }
  }, 1000);
  void load();
  poll = setInterval(() => {
    if (!document.hidden && !error.value && !fastCamera.value) void refresh();
  }, 15000);
  fastPoll = setInterval(() => {
    now.value = Date.now();
    if ((!cameraReady.value && (frame.value || autoCamera.value)) ||
        (frame.value && (now.value < capturedAt.value || now.value - capturedAt.value >= 30000))) stopCamera();
    if (!document.hidden && !error.value && autoCamera.value && fastCamera.value) void refresh();
  }, 5000);
});
onUnmounted(() => {
  disposed = true;
  document.removeEventListener("visibilitychange", hidden);
  clearInterval(ageTimer);
  clearInterval(poll);
  clearInterval(fastPoll);
  clearTimeout(frameExpiry);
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
    <p v-if="!loaded && busy" role="status">{{ t.loading }}</p>
    <p v-if="error" class="notice error" role="alert">
      {{ errorText(error) }}
      <button
        v-if="
          !loaded || (selected && !editing &&
          ['permission', 'connection', 'auth', 'moonDenied'].includes(error))
        "
        class="quiet"
        :disabled="busy"
        @click="loaded ? retryAction?.() : load()"
      >
        {{ t.retry }}
      </button>
    </p>
    <p v-if="auxiliary" class="notice error" role="alert">
      {{ errorText(auxiliary) }}
      <button class="quiet" :disabled="busy" @click="retryAuxiliary?.()">{{ t.retry }}</button>
    </p>
    <p v-if="notice" class="notice" role="status">{{ notice }}</p>
    <form v-if="editing" class="panel form" @submit.prevent="save">
      <p class="eyebrow">FLASHFORGE CONTROL</p>
      <p class="hint">{{ t.uniqueNames }}</p>
      <h2>{{ editingId ? t.edit : t.add }}</h2>
      <p class="hint">{{ form.kind === "moonraker" ? t.moonNote : editingId ? t.keepCredentials : t.setup }}</p>
      <label>{{ t.connectionType }}<select v-model="form.kind" :disabled="busy || !!editingId" @change="form.serial = form.code = ''"><option value="flashforge">{{ t.stockConnection }}</option><option value="moonraker">{{ t.moonConnection }}</option></select></label>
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
        ><label v-if="form.kind === 'moonraker'">{{ t.moonPort }}<input v-model.number="form.port" type="number" min="1" max="65535" required :disabled="busy" /></label><label v-if="form.kind === 'flashforge'"
          >{{ t.serial
          }}<input
            v-model="form.serial"
            :required="!editingId"
            maxlength="128"
            autocomplete="off"
            :disabled="busy" /></label
        ><label v-if="form.kind === 'flashforge'"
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
      <p v-if="form.kind === 'flashforge'" class="hint">{{ t.credentials }}</p>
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
    <template v-else-if="loaded"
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
          ><span v-if="selected.kind === 'moonraker'" class="connection">{{ t.moonConnection }}</span><span class="connection"
            ><i :class="{ online: status }"></i
            >{{ status ? t.connected : readingAt ? t.stale : t.disconnected }}
            <span v-if="readingAt && age >= 0">{{ t.age }} · {{ age }} s</span></span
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
        <p class="hint names">{{ t.uniqueNames }}</p>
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
            <div v-if="finishTime"><span>{{ t.finishAt }}</span><strong>{{ finishTime }}</strong></div>
            <div><span>{{ t.elapsed }}</span><strong>{{ status?.elapsed != null ? minutes(status.elapsed) : "—" }}</strong></div>
            <div v-if="status?.light != null"><span>{{ t.chamberLight }}</span><strong>{{ status.light ? t.lightOn : t.lightOff }}</strong></div>
            <div v-if="status?.door_open != null"><span>{{ t.door }}</span><strong>{{ status.door_open ? t.doorOpen : t.doorClosed }}</strong></div>
            <div v-if="status?.speed != null"><span>{{ t.speed }}</span><strong>{{ status.speed }}</strong></div>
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
            <button v-if="status?.can_light" class="quiet" :disabled="busy"
              @click="prepare(status.light ? 'light_off' : 'light_on')">
              {{ status.light ? t.turnOff : t.turnOn }}
            </button>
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
              <span>{{ sensorText(temp.label) }}<small v-if="temp.active"> · {{ t.inUse }}</small></span><TemperatureTrend :key="active + temp.label" :value="temp.current" :at="readingAt" :label="sensorText(temp.label) + ' · ' + t.trend" /><strong
                >{{ temp.current ?? "—" }} °C
                <small v-if="temp.target != null"
                  >/ {{ temp.target }} °C</small
                ></strong
              >
            </div>
            <p v-else class="hint">{{ t.noData }}</p>
          </section>
          <section v-if="selected.kind !== 'moonraker'" class="panel">
            <h2>{{ t.camera }}</h2>
            <img v-if="frame" :src="frame" :alt="t.camera" class="camera" />
            <p v-else class="hint">{{ cameraReady ? t.cameraHint : t.cameraWaiting }}</p>
            <p v-if="frame" class="hint">{{ t.readAt }} <time :datetime="new Date(capturedAt).toISOString()">{{ captureTime }}</time></p>
            <button v-if="frame" class="quiet" @click="cameraDialog?.showModal()">{{ t.enlargeCamera }}</button>
            <label class="toggle"><input type="checkbox" :checked="autoCamera" :disabled="busy || !cameraReady" @change="toggleCamera" />{{ t.autoCamera }}</label>
            <label v-if="autoCamera" class="toggle"><input type="checkbox" v-model="fastCamera" :disabled="busy" />{{ t.fastCamera }}</label>
            <button class="quiet" :disabled="busy || !cameraReady" @click="camera(true)">
              {{ t.cameraLoad }}
            </button>
          </section>
        </div>
        <section class="panel">
          <h2>{{ t.materials }}</h2>
          <p v-if="stageText" class="hint stage">{{ stageText }}</p>
          <ul v-if="status?.slots?.length" class="slots">
            <li v-for="slot in status.slots" :key="slot.id">
              <div class="slot-title">
                <i
                  :style="{ backgroundColor: slot.color || 'transparent' }"
                ></i>
                <span><span class="sr-only">{{ t.position + " " }}</span>{{ slotLabel(slot.id) }}</span>
              </div>
              <strong>{{ slot.present === false ? t.emptySlot : slot.material || t.noData }}</strong><small
                v-if="slot.active"
                >{{ t.active }}</small
              >
              <span v-if="spoolFor(slot.id)?.spool" class="spool"
                ><b>{{ t.spoolLabel }} #{{ spoolFor(slot.id).spool.id }}</b> {{ spoolFor(slot.id).spool.name }}
                <span>{{ grams(spoolFor(slot.id).spool.remaining) }}</span></span
              ><small v-else-if="spoolFor(slot.id)" class="hint">{{ t.spoolReason[spoolFor(slot.id).reason] || t.unknown }}</small>
            </li>
          </ul>
          <p v-else class="hint">{{ t.noData }}</p>
          <p v-for="extra in spoolExtra" :key="'spool-' + extra.slot" class="hint">
            {{ t.position }} A{{ extra.slot }}: {{ t.spoolReason[extra.reason] || t.unknown }}
          </p>
          <p v-if="spoolNote" class="hint" role="status">{{ spoolNote }}</p>
          <p v-if="spoolPanel && spoolPanel.state !== 'absent'" class="hint">{{ spoolHint }}</p>
        </section>
        <section class="panel">
          <h2>{{ t.project }}</h2><p class="hint">{{ t.projectNote }}</p>
          <button class="quiet" :disabled="busy" @click="loadProject">{{ projectSlots ? t.refreshProject : t.compare }}</button>
          <ul v-if="projectSlots?.status === 'ok'" class="slots">
            <li v-for="slot in projectSlots.slots" :key="slot.slot">
              <div class="slot-title"><i :style="{backgroundColor: slot.color || 'transparent'}"></i>#{{ slot.slot }}</div>
              <strong>{{ slot.material || t.noData }}</strong>
              <small v-if="slot.color">{{ slot.color }}</small>
              <small class="hint">{{ filamentMatch(slot) }}</small>
            </li>
          </ul>
          <p v-else-if="projectSlots" class="hint">{{ t.noProject }}</p>
        </section>
        <section v-if="selected.kind !== 'moonraker'" class="panel">
          <h2>{{ t.files }} · <small>{{ t.readonly }}</small></h2>
          <button class="quiet" :disabled="busy" @click="loadFiles">{{ files ? t.reloadFiles : t.showFiles }}</button>
          <template v-if="files"><label>{{ t.filterFiles }}<input v-model="fileFilter" type="search" /></label>
            <p v-if="!filteredFiles.length" class="hint">{{ files.length ? t.noMatches : t.noFiles }}</p>
            <ul v-else class="file-list"><li v-for="file in filteredFiles" :key="file.name"><strong>{{ file.name }}</strong><span v-if="file.printing_time != null">{{ t.estimated }}: {{ minutes(file.printing_time) }}</span><span v-if="file.filament_weight != null">{{ t.filament }}: {{ file.filament_weight }} g</span><span v-if="file.tool_count != null">{{ t.tools }}: {{ file.tool_count }}</span><span v-if="file.uses_station != null">{{ t.station }}: {{ file.uses_station ? '✓' : '—' }}</span></li></ul>
          </template>
        </section>
        <section class="panel settings">
          <h2>{{ t.controls }}</h2>
          <label v-if="selected.kind !== 'moonraker'" class="toggle"
            ><input
              type="checkbox"
              :checked="selected.commands"
              :disabled="busy"
              @change="toggleCommands"
            />{{ t.enable }}</label
          >
          <p class="hint">{{ selected.kind === 'moonraker' ? t.moonNote : t.commandsNote }}</p>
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
    <dialog ref="cameraDialog" class="camera-dialog" aria-labelledby="camera-title">
      <h2 id="camera-title">{{ t.camera }}</h2>
      <p v-if="frame" class="hint">{{ t.readAt }} {{ captureTime }}</p>
      <img v-if="frame" :src="frame" :alt="t.camera" class="camera-large" />
      <button class="quiet" autofocus @click="cameraDialog?.close()">{{ t.closeCamera }}</button>
    </dialog>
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
          <div v-if="ticket.light != null">
            <dt>{{ t.chamberLight }}</dt>
            <dd>{{ ticket.light ? t.lightOn : t.lightOff }}</dd>
          </div>
          <template v-else>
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
          </template>
        </dl>
        <p>
          <strong v-if="ticket.light != null">{{ ticket.light ? t.turnOff : t.turnOn }}</strong>
          <strong v-else>{{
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

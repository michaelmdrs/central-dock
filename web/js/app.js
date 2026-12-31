let dockProfile = null;
let sysState = {
  battery: { present: true, capacity: 100, status: "AC" },
  network: { type: "offline", connection: "Carregando...", wifi_list: [] },
  bluetooth: { powered: false, devices: [] },
  volume: { volume: 50, muted: false },
  notes: [],
  clipboard: []
};
let activeApplet = null;
let callCounter = 0;
const pendingCalls = {};

function callBridge(action, data = {}) {
  return new Promise((resolve) => {
    const callbackId = ++callCounter;
    pendingCalls[callbackId] = resolve;
    window.webkit.messageHandlers.bridge.postMessage(
      JSON.stringify({ action, data, callbackId })
    );
  });
}

window.resolveBridgeCall = function ({ id, result }) {
  if (pendingCalls[id]) {
    pendingCalls[id](result);
    delete pendingCalls[id];
  }
};

window.initDock = function ({ profile }) {
  dockProfile = profile;
  renderApps();
  renderApplets();
  setInterval(updateClockLabel, 1000);
};

window.updateSystemState = function (newState) {
  sysState = { ...sysState, ...newState };
  renderApplets();
  if (activeApplet) renderPopoverContent(activeApplet);
};

function renderApps() {
  const container = document.getElementById("apps-container");
  container.innerHTML = "";
  (dockProfile.apps || []).forEach((app) => {
    const btn = document.createElement("div");
    btn.className = "app-btn";
    btn.title = app.name;
    if (app.icon_path) {
      btn.innerHTML = `<img src="${app.icon_path}" alt="${app.name}" style="width: 26px; height: 26px; object-fit: contain; pointer-events: none;">`;
    } else {
      btn.textContent = app.icon || "◻";
    }
    btn.onclick = () => callBridge("launch_app", { cmd: app.cmd });
    container.appendChild(btn);
  });
}
function renderApplets() {
  if (!dockProfile) return;
  const container = document.getElementById("applets-container");
  container.innerHTML = "";

  dockProfile.applets.forEach((key) => {
    const btn = document.createElement("div");
    btn.className = "applet-btn" + (activeApplet === key ? " active" : "");
    btn.id = `applet-${key}`;
    btn.onclick = () => togglePopover(key);

    if (key === "network") {
      const icon = sysState.network.type === "wifi" ? "📶" : sysState.network.type === "ethernet" ? "🌐" : "⚠️";
      btn.innerHTML = `<span>${icon}</span><span>${sysState.network.connection}</span>`;
    } else if (key === "bluetooth") {
      const connectedCount = sysState.bluetooth.devices.filter(d => d.connected).length;
      btn.innerHTML = `<span>ᛒ</span><span>${sysState.bluetooth.powered ? (connectedCount ? connectedCount + " con." : "On") : "Off"}</span>`;
    } else if (key === "battery") {
      const icon = sysState.battery.status === "Charging" ? "⚡" : "🔋";
      btn.innerHTML = `<span>${icon}</span><span>${sysState.battery.capacity}%</span>`;
    } else if (key === "notes") {
      btn.innerHTML = `<span>📝</span><span>Notas (${sysState.notes.length})</span>`;
    } else if (key === "sound") {
      btn.innerHTML = `<span>${sysState.volume.muted ? "🔇" : "🔊"}</span><span>${sysState.volume.volume}%</span>`;
    } else if (key === "clipboard") {
      btn.innerHTML = `<span>📋</span><span>${sysState.clipboard.length}</span>`;
    } else if (key === "notifications") {
      btn.innerHTML = `<span>🔔</span>`;
    } else if (key === "clock_calendar") {
      btn.innerHTML = `<span id="clock-text"></span>`;
    }

    container.appendChild(btn);
  });
  updateClockLabel();
}

function updateClockLabel() {
  const el = document.getElementById("clock-text");
  if (!el) return;
  const now = new Date();
  const dateStr = now.toLocaleDateString("pt-BR", { day: "2-digit", month: "short" });
  const timeStr = now.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  el.textContent = `${dateStr} • ${timeStr}`;
}

function togglePopover(appletKey) {
  if (activeApplet === appletKey) {
    closePopover();
    return;
  }
  activeApplet = appletKey;
  callBridge("resize_dock", { expanded: true });
  document.getElementById("popover").classList.remove("hidden");
  document.getElementById("click-outside-layer").classList.add("active");
  renderApplets();
  renderPopoverContent(appletKey);
}

window.closePopover = function () {
  activeApplet = null;
  document.getElementById("popover").classList.add("hidden");
  document.getElementById("click-outside-layer").classList.remove("active");
  callBridge("resize_dock", { expanded: false });
  renderApplets();
};

function renderPopoverContent(key) {
  const pop = document.getElementById("popover");

  if (key === "network") {
    const items = sysState.network.wifi_list.map(w => `
      <div class="list-item" onclick="callBridge('connect_wifi', {ssid: '${w.ssid}'})">
        <span>${w.active ? "✅" : "📶"} ${w.ssid}</span>
        <span class="badge">${w.signal}%</span>
      </div>
    `).join("") || "<p style='font-size:12px;color:#94a3b8'>Nenhuma rede encontrada.</p>";

    pop.innerHTML = `
      <div class="pop-header"><span>🌐 Rede (${sysState.network.connection})</span></div>
      ${items}
    `;
  } else if (key === "bluetooth") {
    const devs = sysState.bluetooth.devices.map(d => `
      <div class="list-item" onclick="callBridge('toggle_bt_device', {mac: '${d.mac}', connect: ${!d.connected}})">
        <span>${d.name}</span>
        <span class="badge">${d.connected ? "Conectado" : "Conectar"}</span>
      </div>
    `).join("") || "<p style='font-size:12px;color:#94a3b8'>Nenhum dispositivo pareado.</p>";

    pop.innerHTML = `
      <div class="pop-header">
        <span>ᛒ Bluetooth</span>
        <button class="action-btn" onclick="callBridge('toggle_bluetooth', {state: ${!sysState.bluetooth.powered}})">
          ${sysState.bluetooth.powered ? "Desativar" : "Ativar"}
        </button>
      </div>
      ${devs}
    `;
  } else if (key === "battery") {
    pop.innerHTML = `
      <div class="pop-header"><span>🔋 Energia e Bateria</span></div>
      <div class="list-item"><span>Carga Atual</span><span class="badge">${sysState.battery.capacity}%</span></div>
      <div class="list-item"><span>Estado</span><span>${sysState.battery.status}</span></div>
    `;
  } else if (key === "notes") {
    const notesHtml = sysState.notes.map((n, idx) => `
      <div class="list-item" style="align-items:flex-start;gap:8px;">
        <span style="white-space:pre-wrap;word-break:break-word;flex:1;">${n}</span>
        <span style="color:#f87171;cursor:pointer;" onclick="deleteNote(${idx})">✕</span>
      </div>
    `).join("");

    pop.innerHTML = `
      <div class="pop-header"><span>📝 Notas Rápidas</span></div>
      <textarea id="new-note-text" class="note-input" placeholder="Escreva uma nota rápida..."></textarea>
      <button class="action-btn" style="width:100%;margin-bottom:10px;" onclick="addNote()">Salvar Nota</button>
      ${notesHtml}
    `;
  } else if (key === "clock_calendar") {
    pop.innerHTML = buildCalendarHTML();
  } else if (key === "sound") {
    pop.innerHTML = `
      <div class="pop-header"><span>🔊 Volume (${sysState.volume.volume}%)</span></div>
      <input type="range" min="0" max="120" value="${sysState.volume.volume}" style="width:100%"
        onchange="callBridge('set_volume', {volume: this.value})">
    `;
  } else if (key === "clipboard") {
    const clips = sysState.clipboard.map(c => `
      <div class="list-item" onclick="navigator.clipboard.writeText(${JSON.stringify(c)})">
        <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${c}</span>
      </div>
    `).join("") || "<p style='font-size:12px;color:#94a3b8'>Histórico vazio.</p>";
    pop.innerHTML = `<div class="pop-header"><span>📋 Portapapeles</span></div>${clips}`;
  } else if (key === "notifications") {
    pop.innerHTML = `<div class="pop-header"><span>🔔 Notificações</span></div><p style="font-size:12px;color:#94a3b8">Sem novas notificações no momento.</p>`;
  }
}

window.addNote = async function () {
  const input = document.getElementById("new-note-text");
  const text = input.value.trim();
  if (!text) return;
  sysState.notes.unshift(text);
  await callBridge("save_notes", { notes: sysState.notes });
  renderApplets();
  renderPopoverContent("notes");
};

window.deleteNote = async function (index) {
  sysState.notes.splice(index, 1);
  await callBridge("save_notes", { notes: sysState.notes });
  renderApplets();
  renderPopoverContent("notes");
};

function buildCalendarHTML() {
  const now = new Date();
  const year = now.getFullYear();
  const month = now.getMonth();
  const today = now.getDate();
  const monthName = now.toLocaleDateString("pt-BR", { month: "long", year: "numeric" });
  const firstDay = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();

  let cells = ["D", "S", "T", "Q", "Q", "S", "S"]
    .map(d => `<div class="cal-day-name">${d}</div>`).join("");

  for (let i = 0; i < firstDay; i++) cells += `<div></div>`;
  for (let d = 1; d <= daysInMonth; d++) {
    cells += `<div class="cal-cell ${d === today ? "cal-today" : ""}">${d}</div>`;
  }

  return `
    <div class="pop-header"><span style="text-transform:capitalize;">📅 ${monthName}</span></div>
    <div class="cal-grid">${cells}</div>
  `;
}

/* IGLU Modbus: one card with a menu on the left and the selected page on the right.
   Step 1: menu skeleton and the Overview page. All values come from the integration's own entities. */
const DOMAIN = 'iglu_modbus';
const BASE = `/${DOMAIN}_static`;
const THEME_KEY = 'iglu_modbus_theme';
const FAN_MAX_RPM = 900; /* fan speed that counts as 100 % for the flow animation (highest hourly average seen so far: 730 rpm) */
const COLORS = { flow: '#ef4444', ret: '#22b8e6', outdoor: '#94a3b8', power: '#f5b301', tank: '#8b5cf6', fan: '#10b981' };
/* Colour of the fan by speed: grey at 0, then blue -> green -> orange -> red. */
const fanColor = (frac) => (frac > 0 ? `hsl(${Math.round(205 - 205 * Math.min(1, frac))} 80% 52%)` : '#64748b');

/* Status values of the integration's status sensor (an enum). */
const STATUS = {
  alarm: ['alarm'], off: ['off'], defrost: ['defrost'], hotwater: ['hot_water'],
  heating: ['heating'], cooling: ['cooling'], heater: ['electric_heater'], standby: ['standby'],
};
const STATUS_ICON = { alarm: 'mdi:alert-circle', off: 'mdi:power', defrost: 'mdi:snowflake-melt', hotwater: 'mdi:water-boiler', heating: 'mdi:radiator', cooling: 'mdi:snowflake', heater: 'mdi:flash', standby: 'mdi:sleep', unknown: 'mdi:help-circle-outline' };

const NODES = [
  { id: 'overview', icon: 'mdi:home-thermometer', label: 'menu.overview', l: 0 },
  { id: 'heatpump', icon: 'mdi:heat-pump', label: 'menu.heatpump', l: 0 },
  { id: 'heating', icon: 'mdi:radiator', label: 'menu.heating', l: 1 },
  { id: 'hotwater', icon: 'mdi:water-boiler', label: 'menu.hotwater', l: 1 },
  { id: 'energy', icon: 'mdi:chart-areaspline', label: 'menu.energy', l: 0 },
  { id: 'alarms', icon: 'mdi:alert-outline', label: 'menu.alarms', l: 0 },
  { id: 'settings', icon: 'mdi:tune-variant', label: 'menu.settings', l: 0 },
];

/* What each popup shows. Entities that do not exist or are disabled are left out. */
const POPUPS = {
  outdoor: { title: 'popup.outdoor', color: COLORS.outdoor,
    rows: ['iglu_outdoor_t', 'iglu_fan_start', 'iglu_fan1_speed', 'iglu_defrost', 'iglu_compressor_on', 'iglu_compressor_sp', 'iglu_current', 'iglu_refrigenerant_evaporator_t', 'iglu_liquid_line_t', 'iglu_refrigenerant_compressor_t', 'iglu_time_compressor1'],
    chart: [{ key: 'iglu_outdoor_t', color: COLORS.outdoor }, { key: 'iglu_refrigenerant_evaporator_t', color: COLORS.ret }] },
  fan: { title: 'popup.fan', color: COLORS.fan, rows: ['iglu_fan_start', 'iglu_fan1_speed'],
    chart: [{ key: 'iglu_fan1_speed', color: COLORS.fan, grad: true, zero: true, unit: 'rpm' }] },
  tank: { title: 'popup.tank', color: COLORS.tank,
    rows: ['iglu_boiler_t', 'iglu_indoor_t', 'iglu_water_out_t', 'iglu_water_in_t', 'iglu_hot_water_valve_start', 'iglu_heater_rq', 'iglu_power_heater', 'iglu_power_electricity', 'iglu_power_heating', 'iglu_cop'],
    chart: [{ key: 'iglu_boiler_t', color: COLORS.tank }, { key: 'iglu_water_out_t', color: COLORS.flow }] },
  manifold: { title: 'popup.manifold', color: COLORS.flow,
    rows: ['iglu_water_out_t', 'iglu_water_in_t', 'iglu_indoor_t', 'iglu_in_pump_start', 'iglu_flow_switch_detected'],
    chart: [{ key: 'iglu_water_out_t', color: COLORS.flow }, { key: 'iglu_water_in_t', color: COLORS.ret }, { key: 'iglu_indoor_t', color: COLORS.power }] },
  pump: { title: 'popup.pump', color: COLORS.ret,
    rows: ['iglu_in_pump_start', 'iglu_in_pump_sp', 'iglu_flow_switch_detected', 'iglu_hot_water_valve_start', 'iglu_buffer_pump_start', 'iglu_four_way_valve_on', 'iglu_time_in_pump'],
    chart: [{ key: 'iglu_in_pump_sp', color: COLORS.ret, unit: '%' }] },
};

const CSS = `
  :host { display:block; --bg:var(--ha-card-background, var(--card-background-color, #fff)); --fg:var(--primary-text-color, #1b2433);
    --muted:var(--secondary-text-color, #667085); --line:var(--divider-color, #e4e7ec); --panel:var(--secondary-background-color, #f5f7fa); --accent:var(--primary-color, #2563eb); }
  :host { --stage:transparent; --halo:var(--bg); } :host([theme=light]) { --stage:#fff; --halo:#fff; } :host([theme=dark]) { --stage:#141b2a; --halo:#141b2a; }
  :host([theme=light]), :host([theme=dark]) { min-height:calc(100vh - var(--header-height, 56px)); }
  :host([theme=light]) { background:#fff; --bg:#fff; --fg:#1b2433; --muted:#667085; --line:#e4e7ec; --panel:#f4f6fa; --accent:#2563eb; }
  :host([theme=dark]) { background:#0a1120; --bg:#101a2c; --fg:#e8edf5; --muted:#93a0b4; --line:#24324a; --panel:#172338; --accent:#60a5fa; }
  * { box-sizing:border-box; }
  .app { display:grid; grid-template-columns:210px minmax(0,1fr); gap:16px; max-width:1280px; margin:0 auto; padding:12px; color:var(--fg);
    font-family:var(--paper-font-body1_-_font-family, Roboto, system-ui, sans-serif); font-size:14px; -webkit-font-smoothing:antialiased; }
  .side { background:var(--bg); border:1px solid var(--line); border-radius:16px; padding:10px; align-self:start; position:sticky; top:8px; }
  .side h3 { margin:6px 8px 8px; font-size:12px; letter-spacing:.06em; text-transform:uppercase; color:var(--muted); font-weight:600; }
  .node { display:flex; align-items:center; gap:8px; width:100%; padding:9px 10px; margin:2px 0; border:0; border-radius:10px; background:none; color:var(--fg); font:inherit; text-align:left; cursor:pointer; --mdc-icon-size:20px; }
  .node:hover { background:var(--panel); }
  .node.on { background:color-mix(in srgb, var(--accent) 14%, transparent); color:var(--accent); font-weight:600; }
  .node.l1 { margin-left:14px; width:calc(100% - 14px); }
  .node .dot { margin-left:auto; width:8px; height:8px; border-radius:50%; background:#22c55e; flex:none; }
  .node .dot.off { background:#94a3b8; } .node .dot.bad { background:#ef4444; } .node .dot.warn { background:#f59e0b; }
  .node .dot.blink { animation:dotblink 1.6s ease-in-out infinite; } .node .dot.blink.bad { animation-duration:.8s; }
  .node.blink, .node.blink.on { animation:dotblink 1.6s ease-in-out infinite; } .node.blink.bad { animation-duration:.8s; }
  .node.blink.warn, .node.blink.warn.on { color:#f59e0b; } .node.blink.bad, .node.blink.bad.on { color:#ef4444; }
  @keyframes dotblink { 0%,100% { opacity:1; } 50% { opacity:.2; } }
  .atag { font-size:11px; color:var(--muted); margin-left:8px; font-weight:400; } .atag.test { color:#f59e0b; }
  @media (prefers-reduced-motion: reduce) { .node .dot.blink, .node.blink { animation:none; } }
  .main { min-width:0; display:flex; flex-direction:column; gap:16px; }
  .content { display:flex; flex-direction:column; gap:16px; min-width:0; }
  .content > * { min-width:0; }
  .top { display:flex; align-items:center; gap:12px; flex-wrap:wrap; }
  .top .mark.logo-mark { background:none; padding:0; overflow:hidden; } .top .mark.logo-mark img { width:100%; height:100%; object-fit:cover; border-radius:10px; display:block; }
  .top .mark { width:44px; height:44px; border-radius:10px; background:color-mix(in srgb, var(--accent) 16%, transparent); color:var(--accent); display:flex; align-items:center; justify-content:center; --mdc-icon-size:26px; }
  .top h2 { margin:0; font-size:22px; font-weight:600; }
  .top .sub { color:var(--muted); font-size:13px; }
  .grow { flex:1; }
  .pill { display:flex; align-items:center; gap:8px; height:34px; padding:0 12px 0 8px; border-radius:17px; background:var(--bg); border:1px solid var(--line); font-size:12px; color:var(--muted); }
  .pill b { color:var(--fg); font-weight:600; font-variant-numeric:tabular-nums; }
  .ring { width:22px; height:22px; transform:rotate(-90deg); } .ring circle { fill:none; stroke-width:3; }
  .ring .bg { stroke:var(--line); } .ring .fg { stroke:#22c55e; stroke-linecap:round; }
  .tbtn { display:flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:17px; background:var(--bg); border:1px solid var(--line); color:var(--fg); cursor:pointer; --mdc-icon-size:18px; padding:0; }
  .tbtn:hover { border-color:var(--accent); }
  .card { background:var(--bg); border:1px solid var(--line); border-radius:16px; padding:16px; min-width:0; }
  .card h4 { margin:0 0 12px; font-size:15px; font-weight:600; display:flex; align-items:center; gap:8px; }
  .kpis { display:grid; grid-template-columns:repeat(6, minmax(0,1fr)); gap:12px; }
  .kpi { display:flex; align-items:center; gap:10px; padding:12px; border-radius:14px; background:var(--bg); border:1px solid var(--line); min-width:0; }
  .kpi .ic { flex:none; width:38px; height:38px; border-radius:11px; display:flex; align-items:center; justify-content:center; --mdc-icon-size:22px; color:#fff; }
  .kpi .n { font-size:20px; font-weight:650; line-height:1.1; font-variant-numeric:tabular-nums; white-space:nowrap; }
  .kpi .n small { font-size:12px; font-weight:500; color:var(--muted); margin-left:3px; }
  .kpi .n.txt { font-size:15px; white-space:normal; }
  .kpi .t { font-size:12px; color:var(--muted); }
  .stage { position:relative; width:100%; max-width:820px; margin:0 auto; aspect-ratio:1670/942; container-type:inline-size; border-radius:12px; overflow:hidden; background:var(--stage); }
  .stage > * { position:absolute; } .stage img, .stage canvas { display:block; }
  .stage .base { inset:0; width:100%; height:100%; }
  .stage .fx { inset:0; width:100%; height:100%; pointer-events:none; }
  .stage .fanbox { left:5.38922%; top:56.79406%; width:16.16766%; aspect-ratio:1/1; pointer-events:none; }
  .stage .fanbox img { position:absolute; inset:0; width:100%; height:100%; }
  .stage .fan.spin { animation:spin var(--p, 1.5s) linear infinite; transform-origin:50% 50%; }
  @keyframes spin { to { transform:rotate(360deg); } }
  .stage svg.hot { inset:0; width:100%; height:100%; }
  .hs { fill:transparent; stroke:transparent; stroke-width:3; cursor:pointer; }
  .hs:hover, .hs:focus { fill:rgba(96,165,250,.14); stroke:rgba(96,165,250,.8); outline:none; }
  .chip { transform:translate(-50%,-50%); padding:.1em .2em; background:none; border:0; color:var(--fg); font-weight:600;
    text-shadow:0 0 2px var(--halo),0 0 4px var(--halo),0 0 7px var(--halo),0 0 10px var(--halo);
    font-size:clamp(10px,1.5cqw,14px); line-height:1.3; white-space:nowrap; pointer-events:none; font-variant-numeric:tabular-nums; }
  .chip b { font-weight:650; } .chip small { opacity:.7; margin-left:.4em; }
  .chip.ontank { color:#e8edf5; text-shadow:0 0 3px #000,0 0 6px #000; }
  .chip.dhw { color:#3b82f6; }
  .chip.click { pointer-events:auto; cursor:pointer; } .chip.click:hover { color:var(--accent); }
  .chip .l2 { display:block; margin-top:.15em; font-size:.82em; opacity:.85; font-weight:500; }
  .logo { overflow:hidden; pointer-events:none; background-repeat:no-repeat; transition:filter .4s; }
  .chip .up { color:#f87171; } .chip .down { color:#60a5fa; } .chip .flat { color:#94a3b8; }
  .chip i.fd { display:inline-block; width:.7em; height:.7em; border-radius:50%; margin-right:.45em; }
  .dot2 { display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:6px; background:#94a3b8; } .dot2.on { background:#22c55e; } .dot2.bad { background:#ef4444; } .dot2.warn { background:#f59e0b; }
  .kpis.auto { grid-template-columns:repeat(auto-fill, minmax(165px,1fr)); }
  .cols { display:grid; grid-template-columns:repeat(auto-fit, minmax(330px,1fr)); gap:16px; }
  .sub2 { font-size:12px; color:var(--muted); margin:-6px 0 10px; }
  .row { display:flex; align-items:center; gap:10px; padding:9px 0; border-bottom:1px solid var(--line); font-size:13px; } .row:last-child { border-bottom:0; }
  .row .lab { flex:1; min-width:0; } .row .lab small { display:block; color:var(--muted); font-size:11px; }
  .row .val { font-weight:600; font-variant-numeric:tabular-nums; text-align:right; white-space:nowrap; } .row .val small { font-weight:500; color:var(--muted); margin-left:2px; }
  .row.act { background:color-mix(in srgb, #ef4444 12%, transparent); border-radius:8px; padding-left:8px; padding-right:8px; }
  .row.act.w { background:color-mix(in srgb, #f59e0b 12%, transparent); }
  .ctl { display:flex; align-items:center; gap:8px; }
  .ctl input[type=range] { width:150px; accent-color:var(--accent); } .ctl select { font:inherit; padding:5px 8px; border-radius:8px; border:1px solid var(--line); background:var(--bg); color:var(--fg); }
  .ctl .num { min-width:62px; text-align:right; font-weight:600; font-variant-numeric:tabular-nums; }
  .ctl button.pm { width:28px; height:28px; border-radius:8px; border:1px solid var(--line); background:var(--bg); color:var(--fg); cursor:pointer; font-size:16px; padding:0; }
  .ctl:has([disabled]) { opacity:.55; }
  .row:has(input[type=range]) { flex-direction:column; align-items:stretch; gap:6px; } .row:has(input[type=range]) .ctl input[type=range] { flex:1; width:auto; min-width:60px; }
  .ctl button.pm { flex:none; }
  .sw { position:relative; width:42px; height:24px; border-radius:12px; background:#94a3b8; border:0; cursor:pointer; padding:0; flex:none; } .sw::after { content:''; position:absolute; top:3px; left:3px; width:18px; height:18px; border-radius:50%; background:#fff; transition:left .15s; }
  .sw.on { background:#22c55e; } .sw.on::after { left:21px; } .sw[disabled] { opacity:.5; cursor:default; }
  .btn { border:1px solid var(--line); background:var(--bg); color:var(--fg); font:inherit; padding:7px 14px; border-radius:10px; cursor:pointer; } .btn.pri { background:var(--accent); color:#fff; border-color:var(--accent); } .btn[disabled] { opacity:.5; cursor:default; }
  .lockbar { display:flex; align-items:center; gap:12px; flex-wrap:wrap; } .lockbar .ic { width:42px; height:42px; border-radius:12px; display:flex; align-items:center; justify-content:center; color:#fff; --mdc-icon-size:24px; }
  .lockbar input { font:inherit; width:110px; padding:7px 10px; border-radius:10px; border:1px solid var(--line); background:var(--bg); color:var(--fg); }
  .toast { font-size:12px; color:var(--muted); min-height:16px; margin-top:6px; } .toast.err { color:#ef4444; }
  .tank { position:relative; width:96px; height:210px; border:2px solid var(--line); border-radius:16px; overflow:hidden; background:var(--panel); flex:none; }
  .tank .fill { position:absolute; left:0; right:0; bottom:0; transition:height .8s, background .8s; } .tank .mark { position:absolute; left:0; right:0; border-top:2px dashed var(--fg); } .tank .mark span { position:absolute; right:4px; top:2px; font-size:10px; color:var(--fg); }
  .tank .big { position:absolute; inset:0; display:flex; align-items:center; justify-content:center; font-size:22px; font-weight:700; text-shadow:0 1px 3px rgba(0,0,0,.4); color:#fff; }
  .tl { display:flex; flex-direction:column; gap:6px; } .tl .r { display:grid; grid-template-columns:130px minmax(0,1fr); align-items:center; gap:8px; font-size:12px; color:var(--muted); } .tl svg { width:100%; height:20px; display:block; border-radius:4px; background:var(--panel); } .tlax { position:relative; height:16px; font-size:11px; color:var(--muted); } .tlax span { position:absolute; top:0; transform:translateX(-50%); white-space:nowrap; }
  .bars svg { width:100%; height:auto; display:block; }
  table.t { width:100%; border-collapse:collapse; font-size:13px; } table.t th { text-align:right; font-weight:600; color:var(--muted); padding:6px 8px; border-bottom:1px solid var(--line); } table.t td { text-align:right; padding:7px 8px; border-bottom:1px solid var(--line); font-variant-numeric:tabular-nums; } table.t th:first-child, table.t td:first-child { text-align:left; }
  .warnbox { padding:10px 12px; border-radius:10px; background:color-mix(in srgb, #f59e0b 16%, transparent); font-size:12px; margin:8px 0; }
  .curve { touch-action:none; } .curve svg { width:100%; height:auto; display:block; }
  .cardsbox > * { display:block; margin-bottom:12px; }
  .note { margin-top:10px; font-size:12px; color:var(--muted); }
  .seg { display:inline-flex; border:1px solid var(--line); border-radius:10px; overflow:hidden; margin-left:auto; }
  .seg button { border:0; background:none; color:var(--fg); font:inherit; font-size:13px; padding:6px 12px; cursor:pointer; }
  .seg button.on { background:var(--accent); color:#fff; }
  .chart { position:relative; width:100%; min-height:180px; overflow:hidden; }
  .chart svg { width:100%; height:auto; display:block; }
  .chart .tt { position:absolute; pointer-events:none; padding:6px 9px; border-radius:8px; background:var(--fg); color:var(--bg); font-size:12px; line-height:1.5; white-space:nowrap; opacity:0; z-index:3; top:6px; }
  .legend { display:flex; flex-wrap:wrap; gap:4px 16px; margin-top:6px; font-size:12px; color:var(--muted); }
  .legend .lg { cursor:pointer; user-select:none; } .legend .lg.off { opacity:.45; }
  .legend i { display:inline-block; width:10px; height:10px; border-radius:3px; margin-right:5px; }
  .empty { padding:40px 0; text-align:center; color:var(--muted); }
  .stats { display:grid; grid-template-columns:repeat(auto-fill, minmax(180px,1fr)); gap:10px; }
  .stat { padding:12px; border-radius:12px; background:var(--panel); }
  .stat .n { font-size:18px; font-weight:650; font-variant-numeric:tabular-nums; } .stat .n small { font-size:12px; font-weight:500; color:var(--muted); margin-left:2px; }
  .stat .t { font-size:12px; color:var(--muted); margin-top:2px; }
  .pop { width:min(720px, 94vw); max-height:88vh; padding:0; border:none; border-radius:18px; overflow:auto; background:var(--bg); color:var(--fg); box-shadow:0 14px 56px rgba(0,0,0,.45); }
  .pop::backdrop { background:rgba(0,0,0,.5); }
  .pop .sheet { padding:16px 18px 18px; }
  .pop .bar { display:flex; align-items:center; gap:10px; margin-bottom:12px; }
  .pop .bar h2 { margin:0; font-size:20px; font-weight:600; flex:1; }
  .pop .x { border:0; background:none; color:var(--fg); font-size:18px; cursor:pointer; padding:6px 8px; }
  .pop h4 { margin:16px 0 8px; font-size:15px; }
  .msg { padding:30px; text-align:center; color:var(--muted); }
  @media (max-width:1180px) { .kpis { grid-template-columns:repeat(3, minmax(0,1fr)); } }
  @media (max-width:900px) {
    .app { grid-template-columns:minmax(0,1fr); }
    .side { position:static; display:flex; gap:6px; overflow-x:auto; padding:6px; } .side h3, .node .dot { display:none; }
    .node, .node.l1 { width:auto; margin:0; white-space:nowrap; flex:none; }
    .kpis { grid-template-columns:repeat(3, minmax(0,1fr)); }
  }
`;

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const BAD = ['unknown', 'unavailable', undefined, null, ''];

function niceTicks(lo, hi, n = 4) {
  if (!(hi > lo)) { hi = lo + 1; }
  const raw = (hi - lo) / n, p = 10 ** Math.floor(Math.log10(raw)), f = raw / p;
  const step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p;
  const a = Math.floor(lo / step) * step, b = Math.ceil(hi / step) * step, out = [];
  for (let v = a; v <= b + step / 2; v += step) out.push(+v.toFixed(6));
  return out;
}

class IgluHeatpumpApp extends HTMLElement {
  setConfig(config) {
    this._config = config || {};
    this._view = 'overview';
    this._range = '24h';
    this._cfg = null;
    this._L = {};
    this._cache = new Map();
    this._charts = new Map();
    this._hidden = new Set();
    this._lastData = 0;
    this._sig = '';
    if (!this.shadowRoot) this.attachShadow({ mode: 'open' });
    this.shadowRoot.innerHTML = `<style>${CSS}</style><div class="app"><nav class="side"></nav><div class="main"><div class="top"></div><div class="content"></div></div></div><dialog class="pop"></dialog>`;
    const $ = (s) => this.shadowRoot.querySelector(s);
    this._side = $('.side'); this._top = $('.top'); this._content = $('.content'); this._dialog = $('dialog');
    this.shadowRoot.addEventListener('click', (ev) => this._click(ev));
    this.shadowRoot.addEventListener('pointermove', (ev) => this._hover(ev));
    this.shadowRoot.addEventListener('pointerleave', () => this._hideTip(), true);
    this._dialog.addEventListener('click', (ev) => { if (ev.target === this._dialog || ev.target.closest('.x')) this._dialog.close(); });
    this._dialog.addEventListener('close', () => { this._popup = null; this._popupCards = null; this._dialog.innerHTML = ''; for (const id of [...this._charts.keys()]) if (id.startsWith('pop')) this._charts.delete(id); });
    this._applyTheme();
    if (this._hass) this.hass = this._hass;
  }

  static getStubConfig() { return {}; }
  getCardSize() { return 12; }
  getGridOptions() { return { columns: 'full' }; }

  connectedCallback() {
    this._tick = setInterval(() => this._ring(), 250);
    this._refresh = setInterval(() => this._redrawCharts(), 60000);
  }

  disconnectedCallback() {
    clearInterval(this._tick); clearInterval(this._refresh);
    if (this._fx) { this._fx.destroy(); this._fx = null; this._ov = null; }
    if (this._dialog && this._dialog.open) this._dialog.close();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._theme() === 'auto' && !!(hass.themes && hass.themes.darkMode) !== !!this._dark) this._applyTheme();
    if (!this._cfg) { this._load(); return; }
    if (!this._alogT || Date.now() - this._alogT > 10000) this._fetchAlog();
    const watched = this._scan();
    const sig = watched.map((id) => (hass.states[id] || {}).state).join('|');
    if (sig === this._sig) return;
    this._sig = sig;
    this._fetchAlog();
    this._update();
  }

  /* HA only pushes a state when it changes, so the newest change on any watched entity marks the last poll. */
  _scan() {
    const watched = Object.values(this._cfg.keys);
    for (const id of watched) {
      const st = this._hass.states[id]; const t = st ? Date.parse(st.last_reported || st.last_updated) || 0 : 0;
      if (t > this._lastData) this._lastData = Math.min(t, Date.now());
    }
    return watched;
  }

  async _fetchJson(path) { const r = await fetch(`${BASE}/${path}?v=${this._v || 0}&t=${path.startsWith('lang/') ? Date.now() : 0}`, path.startsWith('lang/') ? { cache: 'no-store' } : undefined); if (!r.ok) throw new Error(path); return r.json(); }

  async _load() {
    if (this._loading || Date.now() - (this._failedAt || 0) < 30000) return;
    this._loading = true;
    try {
      this._cfg = await this._hass.callWS({ type: `${DOMAIN}/config`, language: this._lang() });
      this._v = this._cfg.version;
      this._lcode = this._cfg.forced ? this._cfg.language : null; // language chosen in the integration options (null = follow Home Assistant)
      this._byId = {}; Object.entries(this._cfg.keys).forEach(([k, id]) => { this._byId[id] = k; });
      const lang = this._lang();
      const en = await this._fetchJson('lang/en.json');
      let own = {};
      if (lang !== 'en') { try { own = await this._fetchJson(`lang/${lang}.json`); } catch (e) { /* English is used */ } }
      this._L = { ...en, ...own };
      this._render();
      this._fetchAlog();
    } catch (err) {
      this._cfg = null; this._failedAt = Date.now();
      this._content.innerHTML = `<div class="msg">${err && err.code === 'not_configured' ? esc(this._L['err.notconfigured'] || 'Add the IGLU heat pump integration under Settings → Devices & services.') : esc((err && err.message) || err)}</div>`;
    } finally { this._loading = false; }
  }

  /* ---------- helpers ---------- */
  t(k) { return this._L[k] !== undefined ? this._L[k] : k; }
  get _loc() { return this._lang() === 'da' ? 'da-DK' : 'en-GB'; }
  get _tz() { return (this._hass && this._hass.config && this._hass.config.time_zone) || 'Europe/Copenhagen'; }
  _num(v, d = 0) { return v.toLocaleString(this._loc, { minimumFractionDigits: d, maximumFractionDigits: d }); }
  /* A key is the register key ("iglu_outdoor_t") or a full entity id ("number.iglu_hot_water_sp"). */
  _id(key) {
    if (!key) return undefined;
    if (key.includes('.')) return this._hass.states[key] ? key : undefined;
    if (this._cfg.keys[key]) return this._cfg.keys[key];
    for (const d of ['sensor', 'binary_sensor']) if (this._hass.states[`${d}.${key}`]) return `${d}.${key}`;
    return undefined;
  }
  _st(key) { const id = this._id(key); return id ? this._hass.states[id] : undefined; }
  _n(key) { const s = this._st(key); if (!s || BAD.includes(s.state)) return null; const v = parseFloat(s.state); return Number.isFinite(v) ? v : null; }
  _on(key) { const s = this._st(key); if (!s) return null; return s.state === 'on' ? true : s.state === 'off' ? false : null; }
  _has(key) { return !!this._id(key); }
  /* { v: '8.9', u: '°C' } or null when there is no number. */
  _val(key, d) {
    const s = this._st(key); const v = this._n(key); if (v === null) return null;
    const u = (s.attributes && s.attributes.unit_of_measurement) || '';
    const dec = d !== undefined ? d : (Number.isInteger(v) ? 0 : (u === 'kW' ? 2 : 1));
    return { v: this._num(v, dec), u };
  }
  /* Text of a value for the pages: number + unit, On/Off with a dot, or the state text itself. */
  _valHtml(key, d) {
    if (key === 'iglu_status') return esc(this.t(`status.${this._status()}`));
    const s = this._st(key); if (!s || BAD.includes(s.state)) return '–';
    if (s.state === 'on' || s.state === 'off') return `<span class="dot2 ${s.state === 'on' ? 'on' : ''}"></span>${esc(this.t(s.state))}`;
    const v = Number(s.state);
    if (s.state !== '' && Number.isFinite(v)) {
      const u = (s.attributes && s.attributes.unit_of_measurement) || '';
      const dec = d !== undefined && d !== '' ? +d : (Number.isInteger(v) ? 0 : (u === 'kW' || key === 'iglu_cop' ? 2 : 1));
      return `${this._num(v, dec)}${u ? `<small>${esc(u)}</small>` : ''}`;
    }
    return esc(this.tv(s.state, s.entity_id || this._id(key)));
  }
  /* 0 = ok, 1 = warning, 2 = alarm (from the alarm flags and the two summary sensors) */
  /* Same rule everywhere (Huawei Modbus too): only ACTIVE entries that are NOT yet checked count.
     2 = alarm (red, fast blink), 1 = warning only (yellow, slow blink), 0 = none / all checked (green, steady). */
  _alarmLevel() {
    const open = (this._alog || []).filter((e) => e.off == null && e.ack == null);
    return !open.length ? 0 : open.some((e) => /^Alarm/.test(e.type)) ? 2 : 1;
  }
  async _fetchAlog() {
    this._alogT = Date.now();
    try { const r = await this._hass.callWS({ type: 'iglu_modbus/alarm_log' }); this._alog = r.events || []; const lv = this._alarmLevel(); if (lv !== this._lv) { this._lv = lv; this._renderChrome(); } } catch (e) { /* retry in 10 s */ }
  }
  _lang() { return this._lcode || String((this._hass && this._hass.language) || 'en').slice(0, 2); }
  /* Danish values from the pump shown in English (English entity names come with v0.6.0) */
  /* Translated text of an entity state (Home Assistant's own state translations), with the option key as fallback */
  tv(x, id) {
    if (this._lcode && this._cfg && this._cfg.states) { const m = this._cfg.states[this._byId && this._byId[id]]; if (m && m[x] !== undefined) return m[x]; }
    try { const st = id && this._hass.states[id]; if (st && this._hass.formatEntityState) return this._hass.formatEntityState(st, x); } catch (e) { /* fall through */ }
    return String(x).replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());
  }
  _fillValues(root) { root.querySelectorAll('[data-v]').forEach((el) => { el.innerHTML = this._valHtml(el.dataset.v, el.dataset.d); }); }
  _txt(key, d) { const x = this._val(key, d); return x ? `${x.v}${x.u ? ` ${x.u}` : ''}` : '–'; }
  _status() {
    const s = this._st('iglu_status'); if (!s || BAD.includes(s.state)) return 'unknown';
    const w = String(s.state).toLowerCase();
    for (const [k, words] of Object.entries(STATUS)) if (words.includes(w)) return k;
    return 'unknown';
  }

  /* ---------- theme ---------- */
  _theme() { let v = this._config.theme; try { v = localStorage.getItem(THEME_KEY) || localStorage.getItem('iglu_heatpump_theme') || v; } catch (e) { /* no storage */ } return ['light', 'dark'].includes(v) ? v : 'auto'; }
  _applyTheme() {
    const t = this._theme(); if (t === 'auto') this.removeAttribute('theme'); else this.setAttribute('theme', t);
    /* the picture background follows the effective theme, also when the theme follows Home Assistant */
    const dark = t === 'dark' || (t === 'auto' && !!(this._hass && this._hass.themes && this._hass.themes.darkMode));
    this._dark = dark; if (dark) this.setAttribute('dark', ''); else this.removeAttribute('dark');
  }
  _cycleTheme() {
    const next = { auto: 'light', light: 'dark', dark: 'auto' }[this._theme()];
    try { localStorage.setItem(THEME_KEY, next); } catch (e) { /* no storage */ }
    this._applyTheme(); this._renderChrome(); this._redrawCharts();
  }

  /* ---------- menu and header ---------- */
  _renderChrome() {
    const st = this._status();
    this._side.innerHTML = `<h3>${esc(this.t('menu.devices'))}</h3>${NODES.map((n) => {
      const lv = this._alarmLevel();
      // Alarms item: green = ok, blinking yellow = warnings, blinking red = alarms
      const bl = n.id === 'alarms' && lv ? (lv === 2 ? ' blink bad' : ' blink warn') : '';
      const cls = bl ? bl.trim() : (st === 'unknown' ? 'off' : '');
      return `<button class="node l${n.l}${n.id === this._view ? ' on' : ''}${bl}" data-view="${n.id}"><ha-icon icon="${n.icon}"></ha-icon>${esc(this.t(n.label))}<span class="dot ${cls}"></span></button>`;
    }).join('')}`;
    const cur = NODES.find((n) => n.id === this._view) || NODES[0];
    const theme = this._theme();
    const icon = { auto: 'mdi:theme-light-dark', light: 'mdi:white-balance-sunny', dark: 'mdi:weather-night' }[theme];
    this._top.innerHTML = `<div class="mark logo-mark"><img src="${BASE}/img/logo.png?v=${this._v || 0}" alt="IGLU Modbus"></div><div><h2>${esc(this._view === 'overview' ? (this._config.title || 'IGLU Modbus') : this.t(cur.label))}</h2><div class="sub">${esc(this.t(`status.${st}`))}</div></div><div class="grow"></div>
      <div class="pill"><svg class="ring" viewBox="0 0 24 24"><circle class="bg" cx="12" cy="12" r="9"/><circle class="fg" cx="12" cy="12" r="9" stroke-dasharray="56.55" stroke-dashoffset="0"/></svg><span>${esc(this.t('live'))}</span><b class="secs">–</b></div>
      <button class="tbtn" data-act="theme" title="${esc(this.t(`theme.${theme}`))}"><ha-icon icon="${icon}"></ha-icon></button>`;
    this._ring();
  }

  _ring() {
    const fg = this.shadowRoot.querySelector('.ring .fg'), secs = this.shadowRoot.querySelector('.secs');
    if (!fg || !this._cfg) return;
    const every = this._cfg.fast_interval || 15, since = Math.max(0, (Date.now() - this._lastData) / 1000);
    if (!this._lastData) { secs.textContent = this.t('waiting'); fg.setAttribute('stroke-dashoffset', '56.55'); return; }
    const left = every - (since % every);
    secs.textContent = `${Math.ceil(left)} s`;
    fg.setAttribute('stroke-dashoffset', String(56.55 * (1 - left / every)));
  }

  /* ---------- pages ---------- */
  _render() {
    if (!this._cfg || !this._hass) return;
    this._scan();
    this._renderChrome();
    if (this._fx) { this._fx.destroy(); this._fx = null; }
    this._ov = null;
    this._page = null; this._content.onclick = null; this._content.onchange = null; this._content.oninput = null;
    if (this._view === 'overview') this._buildOverview();
    else this._buildPage(this._view);
  }

  _pagesMod() { return window.__igluPages || (window.__igluPages = import(`${BASE}/iglu-modbus-pages.js?t=${Date.now()}`)); }

  async _buildPage(view) {
    const tok = this._tok = (this._tok || 0) + 1;
    this._content.innerHTML = `<div class="msg">${esc(this.t('nodata'))}</div>`;
    try {
      const mod = await this._pagesMod();
      if (tok !== this._tok || this._view !== view) return;
      const page = mod.pages[view]; if (!page) throw new Error(`No page ${view}`);
      this._page = page;
      this._content.innerHTML = page.html(this);
      if (page.mount) page.mount(this);
      this._fillValues(this._content);
      if (page.draw) page.draw(this);
    } catch (err) { window.__igluPages = null; this._content.innerHTML = `<div class="msg">${esc((err && err.message) || err)}</div>`; }
  }

  _update() {
    try { localStorage.setItem('iglu_modbus_dash', location.pathname.split('/')[1] || ''); } catch (e) { /* ignore */ }
    this._renderChrome();
    if (this._view === 'overview' && this._ov) this._updateOverview();
    else if (this._page) { this._fillValues(this._content); if (this._page.update) this._page.update(this); }
    if (this._popup) this._fillPopup();
    if (this._popupCards) for (const c of this._popupCards) c.hass = this._hass;
  }

  _buildOverview() {
    const img = (f) => `${BASE}/img/${f}?v=${this._v || 0}`;
    const poly = (pts) => pts.map((p) => p.join(',')).join(' ');
    const spots = [
      ['outdoor', [[50, 501], [100, 475], [501, 475], [526, 484], [542, 501], [542, 837], [507, 853], [50, 853]], 'pic.outdoor'],
      ['tank', [[665, 180], [975, 180], [975, 875], [665, 875]], 'pic.tank'],
      ['pump', [[1105, 545], [1240, 545], [1240, 680], [1105, 680]], 'pic.pump'],
      ['manifold', [[1270, 545], [1640, 545], [1640, 885], [1270, 885]], 'pic.manifold'],
    ];
    const chip = (id, x, y, cls = '') => `<div class="chip ${cls}" data-chip="${id}"${id === 'outdoor' ? ' data-pop="weather"' : id === 'fan' ? ' data-pop="fan"' : ''} style="left:${(x / 1670 * 100).toFixed(2)}%;top:${(y / 942 * 100).toFixed(2)}%"></div>`;
    const tiles = [['status', 'tile.status', COLORS.tank], ['outdoor', 'tile.outdoor', COLORS.outdoor], ['flow', 'tile.flow', COLORS.flow], ['ret', 'tile.return', COLORS.ret], ['power', 'tile.power', COLORS.power], ['cop', 'tile.cop', '#10b981']];
    const icons = { status: STATUS_ICON.unknown, outdoor: 'mdi:thermometer', flow: 'mdi:thermometer-chevron-up', ret: 'mdi:thermometer-chevron-down', power: 'mdi:flash', cop: 'mdi:gauge' };
    this._content.innerHTML = `
      <div class="card"><div class="stage">
        <img class="base" src="${img('iglu_base.webp')}" alt="">
        <div class="logo" data-logo style="left:${(741/1670*100).toFixed(3)}%;top:${(293/942*100).toFixed(3)}%;width:${(52/1670*100).toFixed(3)}%;height:${(24/942*100).toFixed(3)}%;background-image:url(${img('iglu_base.webp')});background-size:${(1670/52*100).toFixed(1)}% ${(942/24*100).toFixed(1)}%;background-position:${(741/(1670-52)*100).toFixed(3)}% ${(293/(942-24)*100).toFixed(3)}%"></div>
        <div class="fanbox"><img src="${img('fan_cavity.webp')}" alt=""><img class="fan" src="${img('fan.webp')}" alt=""><img src="${img('fan_grille.webp')}" alt=""></div>
        <canvas class="fx"></canvas>
        <svg class="hot" viewBox="0 0 1670 942" preserveAspectRatio="none">${spots.map(([id, pts, tl]) => `<polygon class="hs" tabindex="0" data-pop="${id}" points="${poly(pts)}"><title>${esc(this.t(tl))}</title></polygon>`).join('')}</svg>
        ${chip('outdoor', 296, 372, 'click')}${chip('fan', 296, 446, 'click')}${chip('tank', 850, 222, 'ontank')}${chip('flowt', 1040, 652)}${chip('rett', 1040, 738)}${chip('pump', 1173, 520)}${chip('dhw', 1473, 520, 'dhw')}
      </div><div class="note">${esc(this.t('pic.note'))}</div></div>
      <div class="kpis">${tiles.map(([id, lab, col]) => `<div class="kpi"><div class="ic" style="background:${col}"><ha-icon data-ic="${id}" icon="${icons[id]}"></ha-icon></div><div><div class="n" data-n="${id}">–</div><div class="t">${esc(this.t(lab))}</div></div></div>`).join('')}</div>
      <div class="card"><h4>${esc(this.t('chart.title'))}<span class="seg">${['24h', '7d'].map((r) => `<button data-range="${r}" class="${r === this._range ? 'on' : ''}">${esc(this.t(`range.${r}`))}</button>`).join('')}</span></h4>
        <div class="chart" data-id="ov"></div><div class="legend" data-legend="ov"></div></div>`;
    this._ov = { el: this._content };
    const canvas = this._content.querySelector('canvas.fx');
    this._fx = typeof globalThis.IgluEffects === 'function' ? new globalThis.IgluEffects(canvas) : null;
    this._updateOverview();
    this._drawChart('ov', this._content, this._overviewSeries(), this._range === '7d' ? 168 : 24);
    this._outdoorStats();
  }

  _overviewSeries() {
    return [
      { key: 'iglu_water_out_t', name: this.t('series.flow'), color: COLORS.flow, axis: 'l' },
      { key: 'iglu_water_in_t', name: this.t('series.return'), color: COLORS.ret, axis: 'l' },
      { key: 'iglu_outdoor_t', name: this.t('series.outdoor'), color: COLORS.outdoor, axis: 'l' },
      { key: 'iglu_power_electricity', name: this.t('series.power'), color: COLORS.power, axis: 'r' },
    ];
  }

  _updateOverview() {
    const root = this._content, st = this._status();
    const set = (id, html) => { const e = root.querySelector(`[data-n="${id}"]`); if (e) e.innerHTML = html; };
    const tile = (key, d) => { const x = this._val(key, d); return x ? `${x.v}<small>${esc(x.u)}</small>` : '–'; };
    const sn = root.querySelector('[data-n="status"]'); if (sn) { sn.className = 'n txt'; sn.textContent = this.t(`status.${st}`); }
    const ic = root.querySelector('[data-ic="status"]'); if (ic) ic.setAttribute('icon', STATUS_ICON[st]);
    set('outdoor', tile('iglu_outdoor_t', 1)); set('flow', tile('iglu_water_out_t', 1)); set('ret', tile('iglu_water_in_t', 1)); set('power', tile('iglu_power_electricity', 2)); set('cop', tile('iglu_cop', 1));
    const chip = (id, html, show = true) => { const e = root.querySelector(`[data-chip="${id}"]`); if (e) { e.innerHTML = html; e.style.display = show && html ? '' : 'none'; } };
    const rpm = this._n('iglu_fan1_speed'), fanOn = this._on('iglu_fan_start');
    const arrow = (d) => (d === null || d === undefined ? '' : d > 0.3 ? '<span class="up">▲</span>' : d < -0.3 ? '<span class="down">▼</span>' : '<span class="flat">▶</span>');
    const o = this._out || {};
    const l2 = [o.avg !== undefined ? `${esc(this.t('out.avg'))} ${esc(this._num(o.avg, 1))} °C` : '', o.fc !== undefined ? `${esc(this.t('out.forecast'))} ${arrow(o.fc - (this._n('iglu_outdoor_t') ?? o.fc))} ${esc(this._num(o.fc, 1))} °C` : ''].filter(Boolean).join(' · ');
    chip('outdoor', `${esc(this.t('out.label'))}: <b>${esc(this._txt('iglu_outdoor_t', 1))}</b> ${arrow(o.trend)}${l2 ? `<span class="l2">${l2}</span>` : ''}`, this._has('iglu_outdoor_t'));
    const frac = rpm === null ? 0 : Math.min(1, rpm / (Number(this._config.fan_max_rpm) > 0 ? Number(this._config.fan_max_rpm) : FAN_MAX_RPM));
    chip('fan', `<i class="fd" style="background:${fanColor(frac)};box-shadow:0 0 6px ${fanColor(frac)}"></i>${esc(this.t('fan.label'))}: <b style="color:${rpm ? fanColor(frac) : '#94a3b8'}">${esc(this._num(rpm === null ? 0 : rpm, 0))} rpm</b>`, rpm !== null || this._has('iglu_fan1_speed'));
    const bt = this._n('iglu_boiler_t'), bsp = this._n('iglu_hot_water_sp') ?? this._n('number.iglu_hot_water_sp'), bh = this._n('number.iglu_hot_water_hist') ?? 5, bmax = this._n('number.iglu_max_boiler_t');
    const tcol = bt === null || bsp === null ? 'inherit' : (bmax !== null && bt > bmax) || bt < bsp - bh - 8 ? '#ef4444' : bt < bsp - bh ? '#f59e0b' : bt >= bsp ? '#22c55e' : '#84cc16';
    chip('tank', `${esc(this.t('menu.hotwater'))}: <b style="color:${tcol}">${esc(this._txt('iglu_boiler_t', 1))}</b>`, this._has('iglu_boiler_t'));
    const ft = this._n('iglu_water_out_t'), tg = this._n('iglu_target_water_t');
    const fcol = ft === null || tg === null || !this._on('iglu_in_pump_start') ? COLORS.flow : Math.abs(ft - tg) <= 2 ? '#22c55e' : ft < tg ? '#f59e0b' : '#ef4444';
    chip('flowt', `<b title="${esc(this.t('tile.flow'))}" style="color:${fcol}">${esc(this._txt('iglu_water_out_t', 1))}</b>`, this._has('iglu_water_out_t'));
    chip('rett', `<b title="${esc(this.t('tile.return'))}" style="color:${COLORS.ret}">${esc(this._txt('iglu_water_in_t', 1))}</b>`, this._has('iglu_water_in_t'));
    const lg = root.querySelector('[data-logo]'); if (lg) { const lv = this._alarmLevel(); lg.style.filter = lv === 2 ? 'hue-rotate(168deg) saturate(1.3) brightness(1.1)' : lv === 1 ? 'hue-rotate(-140deg) saturate(1.4) brightness(1.15)' : 'none'; lg.style.opacity = lv ? 1 : 0; }
    chip('pump', `<b>${esc(this._txt('iglu_in_pump_sp', 0))}</b>`, this._has('iglu_in_pump_sp') && this._on('iglu_in_pump_start') === true);
    chip('manifold', `<b>${esc(this._txt('iglu_water_out_t', 1))}</b><small>${esc(this.t('tile.flow'))}</small>`, this._has('iglu_water_out_t'));
    chip('dhw', esc(this.t('pic.dhw')), this._on('iglu_hot_water_valve_start') === true);
    /* Effects only from real signals; an unknown value counts as off. */
    const b = (k) => this._on(k) === true;
    /* Flow dots follow the real speeds: floor heating = pump speed %, outdoor unit pipes = fan rpm as % of FAN_MAX_RPM. */
    const pumpPct = this._n('iglu_in_pump_sp'), pumpOn = b('iglu_in_pump_start') && (pumpPct === null || pumpPct > 0);
    const fanMax = Number(this._config.fan_max_rpm) > 0 ? Number(this._config.fan_max_rpm) : FAN_MAX_RPM;
    const fanRun = fanOn === true && rpm !== null && rpm > 0;
    if (this._fx) {
      this._fx.setSpeed({ heating: pumpPct === null ? 0.5 : pumpPct / 100, source: fanRun ? rpm / fanMax : 0, dhw: 1 });
      this._fx.setState({ source: fanRun, heating: pumpOn, pump: pumpOn, dhw: b('iglu_hot_water_valve_start'), defrost: b('iglu_defrost') });
    }
    const fan = root.querySelector('.fan');
    if (fan) {
      if (fanOn === true && rpm !== null && rpm > 0) {
        /* The real speed is far too fast to look right on a screen: map it to a calm, visible turning speed. */
        fan.style.setProperty('--p', `${(3.2 - 2.6 * Math.min(rpm, 900) / 900).toFixed(2)}s`); fan.classList.add('spin');
      } else fan.classList.remove('spin');
    }
  }

  /* ---------- popups ---------- */
  _weatherId() {
    const own = this._config.weather_entity; if (own && this._hass.states[own]) return own;
    return Object.keys(this._hass.states).find((id) => id.startsWith('weather.') && !BAD.includes(this._hass.states[id].state));
  }

  async _openWeather() {
    const id = this._weatherId();
    this._popup = 'weather'; this._popupCards = [];
    this._dialog.innerHTML = `<div class="sheet"><div class="bar"><h2>${esc(this.t('popup.weather'))}</h2><button class="x" aria-label="${esc(this.t('close'))}">✕</button></div><div class="cardsbox"></div></div>`;
    if (!this._dialog.open) this._dialog.showModal();
    const box = this._dialog.querySelector('.cardsbox');
    if (!id || !window.loadCardHelpers) { box.innerHTML = `<div class="msg">${esc(this.t('nodata'))}</div>`; return; }
    const features = this._hass.states[id].attributes.supported_features || 0;
    let configs = [['daily', 1], ['hourly', 2]].filter((f) => features & f[1]).map(([type], i) => ({ type: 'weather-forecast', entity: id, forecast_type: type, show_current: i === 0, show_forecast: true }));
    if (!configs.length) configs = [{ type: 'weather-forecast', entity: id, show_forecast: false }];
    const helpers = await window.loadCardHelpers();
    if (this._popup !== 'weather') return;
    const make = (c) => { const el = helpers.createCardElement(c); el.hass = this._hass; el.addEventListener('ll-rebuild', (ev) => { ev.stopPropagation(); const f = make(c); el.replaceWith(f); this._popupCards[this._popupCards.indexOf(el)] = f; }, { once: true }); return el; };
    this._popupCards = configs.map(make); box.append(...this._popupCards);
  }

  /* Outdoor temperature: 24 h average, trend over the last 3 h and the forecast for +3 h (if a weather entity can give it). */
  async _outdoorStats() {
    if (!this._has('iglu_outdoor_t')) return;
    try {
      const end = Date.now(), start = end - 24 * 3600000, id = this._id('iglu_outdoor_t');
      const data = await this._history([id], start, end);
      const pts = (data[id] || []).map((p) => [(p.lu !== undefined ? p.lu * 1000 : Date.parse(p.last_updated)) || 0, parseFloat(p.s !== undefined ? p.s : p.state)]).filter((p) => Number.isFinite(p[1]));
      const out = {};
      if (pts.length) {
        out.avg = pts.reduce((a, p) => a + p[1], 0) / pts.length;
        const old = pts.filter((p) => p[0] <= end - 3 * 3600000).pop() || pts[0];
        out.trend = pts[pts.length - 1][1] - old[1];
      }
      const w = this._weatherId();
      if (w && Date.now() - (this._fcAt || 0) > 600000) {
        this._fcAt = Date.now();
        try {
          const r = await this._hass.callWS({ type: 'call_service', domain: 'weather', service: 'get_forecasts', service_data: { type: 'hourly' }, target: { entity_id: w }, return_response: true });
          const list = ((r.response || r)[w] || {}).forecast || [];
          const hit = list.find((f) => Date.parse(f.datetime) >= Date.now() + 3 * 3600000);
          this._fc = hit && Number.isFinite(hit.temperature) ? hit.temperature : undefined;
        } catch (e) { this._fc = undefined; }
      }
      if (this._fc !== undefined) out.fc = this._fc;
      this._out = out;
      if (this._view === 'overview' && this._ov) this._updateOverview();
    } catch (e) { /* the chip then shows only the temperature */ }
  }

  _open(id) {
    if (id === 'weather') { this._openWeather(); return; }
    const d = POPUPS[id]; if (!d) return;
    this._popup = id;
    this._dialog.innerHTML = `<div class="sheet"><div class="bar"><h2 style="color:${d.color}">${esc(this.t(d.title))}</h2><button class="x" aria-label="${esc(this.t('close'))}">✕</button></div><div class="stats"></div>
      <h4>${esc(this.t('chart.title'))} · ${esc(this.t('range.24h'))}</h4><div class="chart" data-id="pop"></div><div class="legend" data-legend="pop"></div></div>`;
    this._fillPopup();
    if (!this._dialog.open) this._dialog.showModal();
    this._drawChart('pop', this._dialog, d.chart.map((c) => ({ ...c, name: this.t(`l.${c.key}`), axis: 'l' })), 24);
  }

  _fillPopup() {
    const d = POPUPS[this._popup], box = this._dialog.querySelector('.stats'); if (!d || !box) return;
    const rows = d.rows.filter((k) => this._has(k)).map((k) => {
      const s = this._st(k); let v;
      if (s && ['on', 'off'].includes(s.state)) v = `<span style="color:${s.state === 'on' ? '#22c55e' : 'var(--muted)'}">●</span> ${esc(this.t(s.state))}`;
      else { const x = this._val(k, k === 'iglu_cop' ? 2 : undefined); v = x ? `${x.v}<small>${esc(x.u)}</small>` : '–'; }
      return `<div class="stat"><div class="n">${v}</div><div class="t">${esc(this.t(`l.${k}`))}</div></div>`;
    });
    box.innerHTML = rows.join('') || `<div class="msg">${esc(this.t('nodata'))}</div>`;
  }

  /* ---------- clicks ---------- */
  _click(ev) {
    const t = ev.target.closest('[data-view],[data-range],[data-act],[data-pop],[data-lg]');
    if (!t) return;
    if (t.dataset.lg) { const [id, k] = t.dataset.lg.split('|'); const key = `${id}|${k}`; if (this._hidden.has(key)) this._hidden.delete(key); else this._hidden.add(key); this._paint(id); return; }
    if (t.dataset.view) { this._view = t.dataset.view; this._sig = ''; this._render(); }
    else if (t.dataset.range) { this._range = t.dataset.range; this._render(); }
    else if (t.dataset.act === 'theme') this._cycleTheme();
    else if (t.dataset.pop) this._open(t.dataset.pop);
  }

  /* ---------- history chart ---------- */
  _redrawCharts() {
    this._cache.clear();
    if (this._view === 'overview' && this._ov) { this._drawChart('ov', this._content, this._overviewSeries(), this._range === '7d' ? 168 : 24); this._outdoorStats(); }
    else if (this._page && this._page.draw) this._page.draw(this);
    if (this._popup && POPUPS[this._popup] && this._dialog.open) { const d = POPUPS[this._popup]; this._drawChart('pop', this._dialog, d.chart.map((c) => ({ ...c, name: this.t(`l.${c.key}`), axis: 'l' })), 24); }
  }

  async _history(ids, start, end) {
    const key = `${ids.join()}|${Math.floor(start / 60000)}`;
    const hit = this._cache.get(key); if (hit && Date.now() - hit.at < 55000) return hit.data;
    const data = await this._hass.callWS({ type: 'history/history_during_period', start_time: new Date(start).toISOString(), end_time: new Date(end).toISOString(), entity_ids: ids, include_start_time_state: true, significant_changes_only: false, minimal_response: true, no_attributes: true });
    this._cache.set(key, { at: Date.now(), data }); return data;
  }

  async _drawChart(id, root, defs, hours) {
    const box = root.querySelector(`.chart[data-id="${id}"]`); if (!box) return;
    const end = Date.now(), start = end - hours * 3600000;
    const series = defs.map((d) => ({ ...d, id: this._id(d.key) })).filter((s) => s.id);
    if (!series.length) { box.innerHTML = `<div class="empty">${esc(this.t('chart.empty'))}</div>`; return; }
    try {
      const data = await this._history(series.map((s) => s.id), start, end);
      const buckets = 300, size = (end - start) / buckets;
      const lines = series.map((s) => {
        // Home Assistant stores a value only when it changes, so a steady value has no new points for a long time.
        // Hold the last value up to now; an 'unavailable' / 'unknown' stretch breaks the line (gap rule).
        const rows = (data[s.id] || []).map((p) => [Math.max(start, ((p.lu !== undefined ? p.lu * 1000 : Date.parse(p.last_updated)) || 0)), parseFloat(p.s !== undefined ? p.s : p.state)]).filter((p) => Number.isFinite(p[0]));
        const raw = [], hold = (t0, t1, v) => { for (let t = t0 + size * 2; t < t1; t += size * 2) raw.push([t, v]); };
        const short = Math.max(15 * 60000, size * 3); // an 'unavailable' stretch up to this length (e.g. a restart) does not break the line
        rows.forEach((p, i) => {
          if (!Number.isFinite(p[1])) return;
          raw.push(p);
          let j = i + 1; if (j >= rows.length) return;
          const nx = rows[j];
          if (Number.isFinite(nx[1])) { if (nx[0] - p[0] > size * 3) { hold(p[0], nx[0], p[1]); raw.push([nx[0] - 1, p[1]]); } return; }
          let k = j; while (k < rows.length && !Number.isFinite(rows[k][1])) k++;       // the next real value after the outage
          const bridge = k < rows.length && rows[k][0] - nx[0] <= short;
          const stop = bridge ? rows[k][0] : nx[0];
          if (stop - p[0] > size * 3) { hold(p[0], stop, p[1]); raw.push([stop - 1, p[1]]); }
        });
        const lastRow = rows[rows.length - 1]; if (lastRow && Number.isFinite(lastRow[1]) && end - lastRow[0] > size * 3) { hold(lastRow[0], end, lastRow[1]); raw.push([end, lastRow[1]]); }
        let pts = raw;
        if (raw.length > buckets) {
          const sum = new Map();
          for (const [t, v] of raw) { const b = Math.floor((t - start) / size); const o = sum.get(b) || [0, 0, 0]; o[0] += t; o[1] += v; o[2]++; sum.set(b, o); }
          pts = [...sum.entries()].sort((a, b) => a[0] - b[0]).map(([, o]) => [o[0] / o[2], o[1] / o[2]]);
        }
        return { ...s, pts };
      });
      this._charts.set(id, { id, root, lines, t0: start, t1: end, gap: Math.max(15 * 60000, size * 4) });
      if (!lines.some((l) => l.pts.length)) { box.innerHTML = `<div class="empty">${esc(this.t('chart.empty'))}</div>`; const lg = root.querySelector(`[data-legend="${id}"]`); if (lg) lg.innerHTML = ''; return; }
      this._paint(id);
    } catch (err) { box.innerHTML = `<div class="empty">${esc((err && err.message) || this.t('chart.empty'))}</div>`; }
  }

  _paint(id) {
    const c = this._charts.get(id); if (!c) return;
    const box = c.root.querySelector(`.chart[data-id="${id}"]`), lg = c.root.querySelector(`[data-legend="${id}"]`); if (!box) return;
    const vis = c.lines.filter((l) => !this._hidden.has(`${id}|${l.key}`) && l.pts.length);
    const W = 800, H = 250, pl = 40, pr = c.lines.some((l) => l.axis === 'r') ? 44 : 12, pt = 10, pb = 22;
    const ext = (axis) => { const v = vis.filter((l) => l.axis === axis).flatMap((l) => l.pts.map((p) => p[1])); return v.length ? [Math.min(...v), Math.max(...v)] : null; };
    const scale = {};
    for (const a of ['l', 'r']) { const e = ext(a); if (e) { const zero = a === 'r' || vis.some((l) => l.axis === a && l.zero); const tk = niceTicks(zero ? Math.min(0, e[0]) : e[0], e[1]); scale[a] = { tk, lo: tk[0], hi: tk[tk.length - 1] }; } }
    const X = (t) => pl + (t - c.t0) / (c.t1 - c.t0) * (W - pl - pr);
    const Y = (a, v) => { const s = scale[a]; return pt + (1 - (v - s.lo) / ((s.hi - s.lo) || 1)) * (H - pt - pb); };
    let g = '';
    if (scale.l) for (const v of scale.l.tk) g += `<line x1="${pl}" x2="${W - pr}" y1="${Y('l', v)}" y2="${Y('l', v)}" stroke="var(--line)"/><text x="${pl - 5}" y="${Y('l', v) + 4}" text-anchor="end" font-size="11" fill="var(--muted)">${esc(this._num(v, v % 1 ? 1 : 0))}</text>`;
    if (scale.r) for (const v of scale.r.tk) g += `<text x="${W - pr + 5}" y="${Y('r', v) + 4}" font-size="11" fill="${COLORS.power}">${esc(this._num(v, v % 1 ? 1 : 0))}</text>`;
    const fmtH = new Intl.DateTimeFormat('en-GB', { hour: 'numeric', hourCycle: 'h23', timeZone: this._tz });
    const long = c.t1 - c.t0 > 36 * 3600000;
    for (let t = Math.ceil(c.t0 / 3600000) * 3600000; t <= c.t1; t += 3600000) {
      const h = +fmtH.format(new Date(t));
      if (long ? h !== 0 : h % 4 !== 0) continue;
      const label = long ? new Date(t).toLocaleDateString(this._loc, { weekday: 'short', timeZone: this._tz }) : `${String(h).padStart(2, '0')}:00`;
      g += `<line x1="${X(t)}" x2="${X(t)}" y1="${pt}" y2="${H - pb}" stroke="var(--line)" stroke-dasharray="2 4"/><text x="${X(t)}" y="${H - 6}" text-anchor="middle" font-size="11" fill="var(--muted)">${esc(label)}</text>`;
    }
    for (const l of vis) {
      let d = '', prev = null;
      for (const [t, v] of l.pts) { d += `${prev === null || t - prev > c.gap ? 'M' : 'L'}${X(t).toFixed(1)},${Y(l.axis, v).toFixed(1)}`; prev = t; }
      let stroke = l.color;
      if (l.grad && scale[l.axis]) {
        const gid = `g_${id}_${l.key}`, sc = scale[l.axis];
        g += `<defs><linearGradient id="${gid}" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="${Y(l.axis, sc.lo)}" y2="${Y(l.axis, sc.hi)}"><stop offset="0" stop-color="#64748b"/><stop offset=".12" stop-color="${fanColor(0.12)}"/><stop offset=".5" stop-color="${fanColor(0.5)}"/><stop offset="1" stop-color="${fanColor(1)}"/></linearGradient></defs>`;
        stroke = `url(#${gid})`;
      }
      g += `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="${l.grad ? 2.4 : 1.8}" stroke-linejoin="round"/>`;
    }
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" data-chart="${id}">${g}<line class="cursor" y1="${pt}" y2="${H - pb}" stroke="var(--muted)" opacity="0"/></svg><div class="tt"></div>`;
    c.geo = { W, pl, pr, H, pt, pb, X, Y };
    if (lg) lg.innerHTML = c.lines.map((l) => `<span class="lg${this._hidden.has(`${id}|${l.key}`) ? ' off' : ''}" data-lg="${id}|${l.key}"><i style="background:${l.color}"></i>${esc(l.name)}</span>`).join('');
  }

  _hover(ev) {
    const svg = ev.target.closest && ev.target.closest('svg[data-chart]'); if (!svg) { return; }
    const c = this._charts.get(svg.dataset.chart); if (!c || !c.geo) return;
    const r = svg.getBoundingClientRect(), g = c.geo;
    const x = (ev.clientX - r.left) / r.width * g.W;
    if (x < g.pl || x > g.W - g.pr) { this._hideTip(); return; }
    const t = c.t0 + (x - g.pl) / (g.W - g.pl - g.pr) * (c.t1 - c.t0);
    const rows = [];
    for (const l of c.lines) {
      if (this._hidden.has(`${c.id}|${l.key}`) || !l.pts.length) continue;
      let best = l.pts[0]; for (const p of l.pts) if (Math.abs(p[0] - t) < Math.abs(best[0] - t)) best = p;
      if (Math.abs(best[0] - t) > c.gap) continue;
      rows.push(`<div><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${l.color};margin-right:6px"></i>${esc(l.name)}: <b>${esc(this._num(best[1], 1))}</b></div>`);
    }
    const tt = svg.parentElement.querySelector('.tt'), cur = svg.querySelector('.cursor');
    const when = new Date(t).toLocaleString(this._loc, { weekday: 'short', hour: '2-digit', minute: '2-digit', timeZone: this._tz });
    tt.innerHTML = `<b>${esc(when)}</b>${rows.join('')}`;
    const px = (x / g.W) * r.width;
    tt.style.opacity = rows.length ? '.96' : '0';
    const w = tt.offsetWidth || 150;                      // measured: the popup must stay inside the chart box, never widen the page
    const left = px + 12 + w > r.width ? px - 12 - w : px + 12; // flip to the left of the cursor near the right edge
    tt.style.left = `${Math.max(0, Math.min(left, r.width - w))}px`;
    cur.setAttribute('x1', x); cur.setAttribute('x2', x); cur.setAttribute('opacity', '.5');
  }

  _hideTip() {
    this.shadowRoot.querySelectorAll('.tt').forEach((e) => { e.style.opacity = '0'; });
    this.shadowRoot.querySelectorAll('.cursor').forEach((e) => e.setAttribute('opacity', '0'));
  }
}

if (!customElements.get('iglu-modbus-card')) {
  customElements.define('iglu-modbus-card', IgluHeatpumpApp);
  /* dashboards made for the first draft (iglu_heatpump) used this element name */
  if (!customElements.get('iglu-heatpump-app')) customElements.define('iglu-heatpump-app', class extends IgluHeatpumpApp {});
  window.customCards = window.customCards || [];
  window.customCards.push({ type: 'iglu-modbus-card', name: 'IGLU Modbus', description: 'Menu with all IGLU Modbus pages' });
}


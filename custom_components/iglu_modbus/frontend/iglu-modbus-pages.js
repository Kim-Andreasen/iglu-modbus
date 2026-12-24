/* IGLU Modbus: the pages under the menu. Loaded by iglu-modbus-card.js when a page is opened.
   Every page is { html(a), mount(a), update(a), draw(a) } where `a` is the card. Values use data-v="key" and are filled by the card. */
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const C = { flow: '#ef4444', ret: '#22b8e6', outdoor: '#94a3b8', power: '#f5b301', tank: '#8b5cf6', fan: '#10b981', cop: '#10b981', blue: '#3b82f6', orange: '#f97316', pink: '#ec4899' };
const hours = (a) => (a._range === '7d' ? 168 : 24);

/* ---------- building blocks ---------- */
const tiles = (a, list) => `<div class="kpis auto">${list.filter(([k]) => a._has(k)).map(([k, lab, icon, col, d]) =>
  `<div class="kpi"><div class="ic" style="background:${col}"><ha-icon icon="${icon}"></ha-icon></div><div><div class="n${d === 't' ? ' txt' : ''}" data-v="${k}" ${d !== undefined && d !== 't' ? `data-d="${d}"` : ''}>–</div><div class="t">${esc(a.t(lab))}</div></div></div>`).join('')}</div>`;
const seg = (a) => `<span class="seg">${['24h', '7d'].map((r) => `<button data-range="${r}" class="${r === a._range ? 'on' : ''}">${esc(a.t(`range.${r}`))}</button>`).join('')}</span>`;
const chartCard = (a, id, title, withSeg = true) => `<div class="card"><h4>${esc(a.t(title))}${withSeg ? seg(a) : ''}</h4><div class="chart" data-id="${id}"></div><div class="legend" data-legend="${id}"></div></div>`;
const line = (a, key, color, axis = 'l', extra = {}) => ({ key, name: a.t(`l.${key}`), color, axis, ...extra });
const rowHtml = (a, k, d) => a._has(k) ? `<div class="row"><div class="lab">${esc(a.t(`l.${k}`))}</div><div class="val" data-v="${k}" ${d !== undefined ? `data-d="${d}"` : ''}>–</div></div>` : '';

/* On/off timeline: one thin row per signal, a coloured block where it was on. */
async function timeline(a, el, rows, hrs) {
  if (!el) return;
  const end = Date.now(), start = end - hrs * 3600000;
  const have = rows.filter((r) => a._id(r.key));
  if (!have.length) { el.innerHTML = `<div class="empty">${esc(a.t('chart.empty'))}</div>`; return; }
  try {
    const ids = have.map((r) => a._id(r.key));
    const data = await a._history(ids, start, end);
    // time scale: the same ticks as the charts (every 4 h for 24 h, midnight for 7 days)
    const long = hrs > 36, fmtH = new Intl.DateTimeFormat('en-GB', { hour: 'numeric', hourCycle: 'h23', timeZone: a._tz });
    const ticks = [];
    for (let t = Math.ceil(start / 3600000) * 3600000; t <= end; t += 3600000) {
      const h = +fmtH.format(new Date(t)); if (long ? h !== 0 : h % 4 !== 0) continue;
      ticks.push({ x: (t - start) / (end - start) * 100, label: long ? new Date(t).toLocaleDateString(a._loc, { weekday: 'short', timeZone: a._tz }) : `${String(h).padStart(2, '0')}:00` });
    }
    const tm = (t) => new Date(t).toLocaleTimeString(a._loc, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: a._tz });
    const dm = (t) => (long ? `${new Date(t).toLocaleDateString(a._loc, { weekday: 'short', timeZone: a._tz })} ` : '') + tm(t);
    const mins = (ms) => { const m = Math.max(1, Math.round(ms / 60000)); return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60} min`; };
    const grid = ticks.map((k) => `<line x1="${(k.x * 10).toFixed(1)}" x2="${(k.x * 10).toFixed(1)}" y1="0" y2="20" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3" vector-effect="non-scaling-stroke"/>`).join('');
    const rowsHtml = have.map((r) => {
      const pts = (data[a._id(r.key)] || []).map((p) => [Math.max(start, ((p.lu !== undefined ? p.lu * 1000 : Date.parse(p.last_updated)) || 0)), p.s !== undefined ? p.s : p.state]);
      let rects = '';
      pts.forEach(([t, st], i) => {
        if (st !== 'on') return;
        const t2 = i + 1 < pts.length ? pts[i + 1][0] : end;
        const x = (t - start) / (end - start) * 1000, w = Math.max(1.5, (t2 - t) / (end - start) * 1000);
        rects += `<rect x="${x.toFixed(1)}" y="0" width="${w.toFixed(1)}" height="20" fill="${r.color}"><title>${esc(a.t('on'))} ${esc(dm(t))} – ${esc(dm(t2))} (${esc(mins(t2 - t))})</title></rect>`;
      });
      return `<div class="r"><span>${esc(a.t(`l.${r.key}`))}</span><svg viewBox="0 0 1000 20" preserveAspectRatio="none">${grid}${rects}</svg></div>`;
    }).join('');
    const axis = `<div class="r"><span></span><div class="tlax">${ticks.map((k) => `<span style="left:${k.x.toFixed(2)}%">${esc(k.label)}</span>`).join('')}</div></div>`;
    el.innerHTML = `<div class="tl">${rowsHtml}${axis}</div>`;
  } catch (e) { el.innerHTML = `<div class="empty">${esc(e.message || a.t('chart.empty'))}</div>`; }
}

/* Stacked daily bars from the recorder statistics (change per day). */
async function bars(a, el, series, days, unit) {
  if (!el) return;
  const have = series.filter((s) => a._id(s.key));
  if (!have.length) { el.innerHTML = `<div class="empty">${esc(a.t('chart.empty'))}</div>`; return; }
  try {
    const end = new Date(), start = new Date(end.getTime() - days * 86400000); start.setHours(0, 0, 0, 0);
    const r = await a._hass.callWS({ type: 'recorder/statistics_during_period', start_time: start.toISOString(), end_time: end.toISOString(), statistic_ids: have.map((s) => a._id(s.key)), period: 'day', types: ['change'] });
    const ms = (v) => (typeof v === 'number' ? v : Date.parse(v));
    const byDay = new Map();
    for (const s of have) for (const p of (r[a._id(s.key)] || [])) { const d = ms(p.start); const o = byDay.get(d) || {}; o[s.key] = Math.max(0, p.change || 0); byDay.set(d, o); }
    const dayList = [...byDay.keys()].sort((x, y) => x - y);
    if (!dayList.length) { el.innerHTML = `<div class="empty">${esc(a.t('chart.empty'))}</div>`; return; }
    const tot = (o) => have.reduce((n, s) => n + (o[s.key] || 0), 0);
    const mx = Math.max(...dayList.map((d) => tot(byDay.get(d)))) || 1;
    const W = 800, H = 230, pl = 40, pr = 8, pt = 10, pb = 22, bw = (W - pl - pr) / dayList.length;
    const lo = 0; const hi = mx * 1.08;
    const Y = (v) => pt + (1 - (v - lo) / (hi - lo)) * (H - pt - pb);
    let g = '';
    for (let i = 0; i <= 4; i++) { const v = hi * i / 4; g += `<line x1="${pl}" x2="${W - pr}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text x="${pl - 5}" y="${Y(v) + 4}" text-anchor="end" font-size="11" fill="var(--muted)">${esc(a._num(v, v < 10 ? 1 : 0))}</text>`; }
    dayList.forEach((d, i) => {
      const o = byDay.get(d); let y0 = 0; const x = pl + i * bw + bw * 0.12;
      for (const s of have) { const v = o[s.key] || 0; if (!v) continue; g += `<rect x="${x.toFixed(1)}" y="${Y(y0 + v).toFixed(1)}" width="${(bw * 0.76).toFixed(1)}" height="${(Y(y0) - Y(y0 + v)).toFixed(1)}" fill="${s.color}" rx="1.5"><title>${esc(new Date(d).toLocaleDateString(a._loc, { day: 'numeric', month: 'short' }))} · ${esc(s.name)}: ${esc(a._num(v, 1))} ${esc(unit)}</title></rect>`; y0 += v; }
      if (i % Math.ceil(dayList.length / 8) === 0) g += `<text x="${(x + bw * 0.38).toFixed(1)}" y="${H - 6}" text-anchor="middle" font-size="11" fill="var(--muted)">${esc(new Date(d).toLocaleDateString(a._loc, { day: 'numeric', month: 'short' }))}</text>`;
    });
    el.innerHTML = `<div class="bars"><svg viewBox="0 0 ${W} ${H}">${g}</svg></div><div class="legend">${have.map((s) => `<span><i style="background:${s.color}"></i>${esc(s.name)}</span>`).join('')}<span>(${esc(unit)})</span></div>`;
  } catch (e) { el.innerHTML = `<div class="empty">${esc(e.message || a.t('chart.empty'))}</div>`; }
}

/* ---------- heating curve (view and editor) ---------- */
const CURVE = ['m20', 'm15', 'm10', 'm5', '0', 'p5', 'p10', 'p15', 'p20'].map((s, i) => ({ key: `iglu_heating_curve_${s}`, x: -20 + 5 * i }));
const cv = { draft: null, orig: null, drag: null, editable: false, el: null, msg: '' };
function curveVals(a) { return CURVE.map((p) => a._n(p.key)); }
function curveSvg(a, vals, editing) {
  const W = 640, H = 300, pl = 44, pr = 16, pt = 16, pb = 34, lo = 20, hi = 50;
  const X = (x) => pl + (x + 20) / 40 * (W - pl - pr), Y = (v) => pt + (1 - (v - lo) / (hi - lo)) * (H - pt - pb);
  let g = '';
  for (let v = lo; v <= hi; v += 5) g += `<line x1="${pl}" x2="${W - pr}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text x="${pl - 6}" y="${Y(v) + 4}" text-anchor="end" font-size="11" fill="var(--muted)">${v}</text>`;
  CURVE.forEach((p) => { g += `<line x1="${X(p.x)}" x2="${X(p.x)}" y1="${pt}" y2="${H - pb}" stroke="var(--line)" stroke-dasharray="2 4"/><text x="${X(p.x)}" y="${H - 12}" text-anchor="middle" font-size="11" fill="var(--muted)">${p.x}</text>`; });
  const ok = vals.every((v) => v !== null);
  if (ok) g += `<path d="${vals.map((v, i) => `${i ? 'L' : 'M'}${X(CURVE[i].x).toFixed(1)},${Y(v).toFixed(1)}`).join('')}" fill="none" stroke="${C.flow}" stroke-width="2.4" stroke-linejoin="round"/>`;
  const out = a._n('iglu_outdoor_t'), tgt = a._n('iglu_curve_sp');
  if (out !== null) { const xo = X(Math.max(-20, Math.min(20, out))); g += `<line x1="${xo}" x2="${xo}" y1="${pt}" y2="${H - pb}" stroke="${C.outdoor}" stroke-width="1.5" stroke-dasharray="5 4"/><text x="${xo + 4}" y="${pt + 11}" font-size="11" fill="${C.outdoor}">${esc(a._num(out, 1))} °C</text>`; }
  if (out !== null && tgt !== null) g += `<circle cx="${X(Math.max(-20, Math.min(20, out)))}" cy="${Y(tgt)}" r="5" fill="none" stroke="${C.power}" stroke-width="2.2"><title>${esc(a._num(tgt, 1))} °C</title></circle>`;
  if (ok) vals.forEach((v, i) => { g += `<circle data-i="${i}" cx="${X(CURVE[i].x)}" cy="${Y(v)}" r="${editing ? 8 : 4.5}" fill="${editing ? '#fff' : C.flow}" stroke="${C.flow}" stroke-width="2.4" style="${editing ? 'cursor:ns-resize' : ''}"><title>${CURVE[i].x} °C → ${esc(a._num(v, 1))} °C</title></circle>${editing ? `<text x="${X(CURVE[i].x)}" y="${Y(v) - 13}" text-anchor="middle" font-size="11" font-weight="600" fill="var(--fg)">${esc(a._num(v, 1))}</text>` : ''}`; });
  return `<svg viewBox="0 0 ${W} ${H}" data-curve>${g}</svg>`;
}
function curveCard(a, editable) {
  return `<div class="card"><h4>${esc(a.t('curve.title'))}</h4><div class="sub2">${esc(a.t('curve.sub'))}</div><div class="curve" data-curvebox></div>${editable ? `<div class="lockbar" style="margin-top:8px"><button class="btn pri" data-do="curve-save" style="display:none">${esc(a.t('curve.save'))}</button><button class="btn" data-do="curve-cancel" style="display:none">${esc(a.t('curve.cancel'))}</button><span class="toast" data-toast="curve"></span></div>` : ''}</div>`;
}
function curvePaint(a) {
  const box = a._content.querySelector('[data-curvebox]'); if (!box) return;
  const editing = cv.editable && (a._hass.states['lock.iglu_control'] || {}).state === 'unlocked';
  const vals = cv.draft && editing ? cv.draft : curveVals(a);
  box.innerHTML = curveSvg(a, vals, editing);
  const dirty = editing && cv.draft && cv.draft.some((v, i) => v !== cv.orig[i]);
  const save = a._content.querySelector('[data-do="curve-save"]'), cancel = a._content.querySelector('[data-do="curve-cancel"]');
  if (save) { save.style.display = dirty ? '' : 'none'; cancel.style.display = dirty ? '' : 'none'; }
}
function curveMount(a, editable) {
  cv.editable = editable; cv.draft = null; cv.orig = null; cv.drag = null;
  const box = a._content.querySelector('[data-curvebox]'); if (!box) return;
  box.onpointerdown = (ev) => {
    const c = ev.target.closest('circle[data-i]'); if (!c || !cv.editable) return;
    if ((a._hass.states['lock.iglu_control'] || {}).state !== 'unlocked') return;
    if (!cv.draft) { cv.orig = curveVals(a); cv.draft = [...cv.orig]; }
    cv.drag = +c.dataset.i; box.setPointerCapture(ev.pointerId); ev.preventDefault();
  };
  box.onpointermove = (ev) => {
    if (cv.drag === null || !cv.draft) return;
    const svg = box.querySelector('svg'), r = svg.getBoundingClientRect();
    const y = (ev.clientY - r.top) / r.height * 300, pt = 16, pb = 34;
    let v = 50 - (y - pt) / (300 - pt - pb) * 30;
    v = Math.max(20, Math.min(50, Math.round(v * 2) / 2));
    if (v === cv.draft[cv.drag]) return;
    cv.draft[cv.drag] = v; curvePaint(a);
  };
  box.onpointerup = () => { cv.drag = null; };
}
async function curveSave(a) {
  const toast = a._content.querySelector('[data-toast="curve"]');
  try { toast.className = 'toast'; toast.textContent = a.t('saving'); await a._hass.callService('iglu_modbus', 'set_heating_curve', { values: cv.draft }); cv.draft = null; toast.textContent = a.t('saved'); curvePaint(a); }
  catch (e) { toast.className = 'toast err'; toast.textContent = (e && e.message) || String(e); }
}

/* ---------- pages ---------- */
export const pages = {};

pages.heatpump = {
  html: (a) => `${tiles(a, [
    ['iglu_compressor_on', 'l.iglu_compressor_on', 'mdi:engine', C.blue], ['iglu_compressor_sp', 'l.iglu_compressor_sp', 'mdi:speedometer', C.tank, 0], ['iglu_current', 'l.iglu_current', 'mdi:current-ac', C.power, 1],
    ['iglu_fan1_speed', 'l.iglu_fan1_speed', 'mdi:fan', C.fan, 0], ['iglu_defrost', 'l.iglu_defrost', 'mdi:snowflake-melt', C.outdoor], ['iglu_outdoor_t', 'l.iglu_outdoor_t', 'mdi:thermometer', C.outdoor, 1],
    ['iglu_refrigenerant_evaporator_t', 'l.iglu_refrigenerant_evaporator_t', 'mdi:thermometer', C.ret, 1], ['iglu_liquid_line_t', 'l.iglu_liquid_line_t', 'mdi:thermometer', C.blue, 1], ['iglu_refrigenerant_compressor_t', 'l.iglu_refrigenerant_compressor_t', 'mdi:thermometer-high', C.flow, 1],
    ['iglu_heater_rq', 'l.iglu_heater_rq', 'mdi:flash', C.orange], ['iglu_power_heater', 'l.iglu_power_heater', 'mdi:flash', C.orange, 2], ['iglu_time_compressor1', 'l.iglu_time_compressor1', 'mdi:timer-outline', C.tank, 0], ['iglu_time_heater', 'l.iglu_time_heater', 'mdi:timer-outline', C.orange, 0], ['iglu_time_operation', 'l.iglu_time_operation', 'mdi:timer-outline', C.blue, 0]])}
    ${chartCard(a, 'hp1', 'hp.compressor')}${chartCard(a, 'hp2', 'hp.fan', false)}${chartCard(a, 'hp3', 'hp.refrigerant', false)}
    <div class="card"><h4>${esc(a.t('hp.operation'))}</h4><div data-tl="hp"></div></div>`,
  draw(a) {
    const h = hours(a), r = a._content;
    a._drawChart('hp1', r, [line(a, 'iglu_compressor_sp', C.tank, 'l', { zero: true }), line(a, 'iglu_current', C.power, 'r')], h);
    a._drawChart('hp2', r, [line(a, 'iglu_fan1_speed', C.fan, 'l', { grad: true, zero: true })], h);
    a._drawChart('hp3', r, [line(a, 'iglu_refrigenerant_evaporator_t', C.ret), line(a, 'iglu_liquid_line_t', C.blue), line(a, 'iglu_refrigenerant_compressor_t', C.flow), line(a, 'iglu_outdoor_t', C.outdoor)], h);
    timeline(a, r.querySelector('[data-tl="hp"]'), [{ key: 'iglu_compressor_on', color: C.blue }, { key: 'iglu_defrost', color: C.ret }, { key: 'iglu_hot_water_valve_start', color: C.tank }, { key: 'iglu_heater_rq', color: C.orange }, { key: 'iglu_heater_3kw_start', color: C.orange }, { key: 'iglu_heater_6kw_start', color: C.flow }], h);
  },
};

pages.heating = {
  html: (a) => `${tiles(a, [
    ['iglu_water_out_t', 'l.iglu_water_out_t', 'mdi:thermometer-chevron-up', C.flow, 1], ['iglu_water_in_t', 'l.iglu_water_in_t', 'mdi:thermometer-chevron-down', C.ret, 1], ['iglu_target_water_t', 'l.iglu_target_water_t', 'mdi:target', C.power, 1], ['iglu_delta_t', 'l.iglu_delta_t', 'mdi:delta', C.tank, 1],
    ['iglu_indoor_t', 'l.iglu_indoor_t', 'mdi:home-thermometer', C.orange, 1], ['iglu_indoor_sp', 'l.iglu_indoor_sp', 'mdi:thermostat', C.blue, 1], ['iglu_curve_sp', 'l.iglu_curve_sp', 'mdi:chart-bell-curve', C.power, 1], ['iglu_outdoor_t', 'l.iglu_outdoor_t', 'mdi:thermometer', C.outdoor, 1],
    ['iglu_in_pump_sp', 'l.iglu_in_pump_sp', 'mdi:pump', C.ret, 0], ['iglu_in_pump_start', 'l.iglu_in_pump_start', 'mdi:pump', C.fan], ['iglu_mode', 'l.iglu_mode', 'mdi:sun-snowflake', C.tank, 't'], ['iglu_heat_type_mode', 'l.iglu_heat_type_mode', 'mdi:fire', C.orange, 't']])}
    ${chartCard(a, 'ht1', 'ht.temps')}${chartCard(a, 'ht2', 'ht.pump', false)}${curveCard(a, false)}`,
  mount: (a) => curveMount(a, false),
  update: (a) => curvePaint(a),
  draw(a) {
    const h = hours(a), r = a._content;
    a._drawChart('ht1', r, [line(a, 'iglu_water_out_t', C.flow), line(a, 'iglu_water_in_t', C.ret), line(a, 'iglu_target_water_t', C.power), line(a, 'iglu_indoor_t', C.orange), line(a, 'iglu_outdoor_t', C.outdoor)], h);
    a._drawChart('ht2', r, [line(a, 'iglu_in_pump_sp', C.ret, 'l', { zero: true }), line(a, 'iglu_delta_t', C.tank, 'r')], h);
    curvePaint(a);
  },
};

pages.hotwater = {
  html: (a) => `<div class="card"><div style="display:flex;gap:20px;align-items:center;flex-wrap:wrap"><div class="tank"><div class="fill" data-tankfill></div><div class="mark" data-tankmark><span>${esc(a.t('hw.setpoint'))}</span></div><div class="big" data-v="iglu_boiler_t" data-d="1">–</div></div>
    <div style="flex:1;min-width:260px">${tiles(a, [['iglu_boiler_t', 'l.iglu_boiler_t', 'mdi:water-boiler', C.tank, 1], ['iglu_hot_water_sp', 'l.iglu_hot_water_sp', 'mdi:target', C.power, 1], ['number.iglu_hot_water_hist', 'l.iglu_hot_water_hist', 'mdi:arrow-expand-vertical', C.blue, 1], ['number.iglu_max_boiler_t', 'l.iglu_max_boiler_t', 'mdi:thermometer-high', C.flow, 1],
      ['iglu_hot_water_valve_start', 'l.iglu_hot_water_valve_start', 'mdi:valve', C.ret], ['iglu_hot_water_en', 'l.iglu_hot_water_en', 'mdi:power', C.fan], ['iglu_disinfection_day', 'l.iglu_disinfection_day', 'mdi:shield-bug', C.orange, 't'], ['iglu_disinfection_hour', 'l.iglu_disinfection_hour', 'mdi:clock-outline', C.orange, 0],
      ['iglu_electricity_hot_water', 'l.iglu_electricity_hot_water', 'mdi:flash', C.power, 1], ['iglu_energy_hot_water', 'l.iglu_energy_hot_water', 'mdi:fire', C.flow, 1]])}</div></div></div>
    ${chartCard(a, 'hw1', 'hw.temps')}<div class="card"><h4>${esc(a.t('hw.charging'))}</h4><div data-tl="hw"></div></div>`,
  update(a) { this.tank(a); },
  tank(a) {
    const t = a._n('iglu_boiler_t'), sp = a._n('iglu_hot_water_sp'), mx = a._n('number.iglu_max_boiler_t') || 70, lo = 20;
    const f = t === null ? 0 : Math.max(0, Math.min(1, (t - lo) / (mx - lo)));
    const fill = a._content.querySelector('[data-tankfill]'), mark = a._content.querySelector('[data-tankmark]');
    if (fill) { fill.style.height = `${(f * 100).toFixed(0)}%`; fill.style.background = `linear-gradient(0deg, #3b82f6, hsl(${Math.round(210 - 210 * f)} 80% 50%))`; }
    if (mark) { if (sp === null) mark.style.display = 'none'; else { mark.style.display = ''; mark.style.bottom = `${(Math.max(0, Math.min(1, (sp - lo) / (mx - lo))) * 100).toFixed(0)}%`; } }
  },
  mount(a) { this.tank(a); },
  draw(a) {
    const h = hours(a), r = a._content; this.tank(a);
    a._drawChart('hw1', r, [line(a, 'iglu_boiler_t', C.tank), line(a, 'iglu_hot_water_sp', C.power), line(a, 'iglu_water_out_t', C.flow)], h);
    timeline(a, r.querySelector('[data-tl="hw"]'), [{ key: 'iglu_hot_water_valve_start', color: C.ret }, { key: 'iglu_heater_rq', color: C.orange }], h);
  },
};



/* Statistics like the IGLU app: heat / hot water / total, day / week / month / year, produced against used. */
const ST = { type: 'heat', per: 'day', off: 0 };
const ST_KEYS = { heat: { p: ['iglu_energy_heating'], u: ['iglu_electricity_heating'] }, hotwater: { p: ['iglu_energy_hot_water'], u: ['iglu_electricity_hot_water'] }, total: { p: ['iglu_energy_heating', 'iglu_energy_hot_water'], u: ['iglu_electricity_heating', 'iglu_electricity_hot_water', 'iglu_electricity_heater'] } };
function stRange() {
  const n = new Date(); let s0, n0, period;
  if (ST.per === 'day') { s0 = new Date(n.getFullYear(), n.getMonth(), n.getDate() + ST.off); n0 = 24; period = 'hour'; }
  else if (ST.per === 'week') { const wd = (n.getDay() + 6) % 7; s0 = new Date(n.getFullYear(), n.getMonth(), n.getDate() - wd + 7 * ST.off); n0 = 7; period = 'day'; }
  else if (ST.per === 'month') { s0 = new Date(n.getFullYear(), n.getMonth() + ST.off, 1); n0 = new Date(s0.getFullYear(), s0.getMonth() + 1, 0).getDate(); period = 'day'; }
  else { s0 = new Date(n.getFullYear() + ST.off, 0, 1); n0 = 12; period = 'month'; }
  const e0 = ST.per === 'day' ? new Date(s0.getFullYear(), s0.getMonth(), s0.getDate() + 1) : ST.per === 'week' ? new Date(s0.getFullYear(), s0.getMonth(), s0.getDate() + 7) : ST.per === 'month' ? new Date(s0.getFullYear(), s0.getMonth() + 1, 1) : new Date(s0.getFullYear() + 1, 0, 1);
  return { s0, e0, n0, period };
}
function statsHtml(a) {
  const b = (grp, items) => `<span class="seg" style="display:flex;width:100%">${items.map(([k, l]) => `<button data-st="${grp}:${k}" style="flex:1" class="${ST[grp === 'type' ? 'type' : 'per'] === k ? 'on' : ''}">${esc(a.t(l))}</button>`).join('')}</span>`;
  return `<div class="card"><h4>${esc(a.t('st.title'))}</h4>${b('type', [['heat', 'st.heat'], ['hotwater', 'st.hotwater'], ['total', 'st.total']])}
    <div class="lockbar" style="justify-content:space-between;margin:10px 0"><button class="btn" data-st="nav:-1">‹</button><b data-stlabel></b><button class="btn" data-st="nav:1">›</button></div>
    <div data-stchart></div><div style="margin-top:10px">${b('per', [['day', 'st.day'], ['week', 'st.week'], ['month', 'st.month'], ['year', 'st.year']])}</div></div>`;
}
async function statsDraw(a) {
  const root = a._content.querySelector('[data-stchart]'); if (!root) return;
  const { s0, e0, n0, period } = stRange(), K = ST_KEYS[ST.type];
  const loc = a._loc; const lab = a._content.querySelector('[data-stlabel]');
  lab.textContent = ST.per === 'day' ? s0.toLocaleDateString(loc, { weekday: 'long', day: 'numeric', month: 'long' }) : ST.per === 'week' ? `${s0.toLocaleDateString(loc, { day: 'numeric', month: 'short' })} – ${new Date(e0.getTime() - 1).toLocaleDateString(loc, { day: 'numeric', month: 'short' })}` : ST.per === 'month' ? s0.toLocaleDateString(loc, { month: 'long', year: 'numeric' }) : String(s0.getFullYear());
  const ids = [...K.p, ...K.u].map((k) => a._id(k)).filter(Boolean);
  if (!ids.length) { root.innerHTML = `<div class="empty">${esc(a.t('st.nodata'))}</div>`; return; }
  try {
    const r = await a._hass.callWS({ type: 'recorder/statistics_during_period', start_time: s0.toISOString(), end_time: e0.toISOString(), statistic_ids: ids, period, types: ['change'] });
    const idx = (ms) => (period === 'hour' ? Math.floor((ms - s0.getTime()) / 3600000) : period === 'day' ? Math.round((ms - s0.getTime()) / 86400000) : new Date(ms).getMonth());
    const P = Array(n0).fill(0), U = Array(n0).fill(0), has = Array(n0).fill(false);
    const add = (keys, arr) => keys.forEach((k) => { const id = a._id(k); (r[id] || []).forEach((x) => { const ms = typeof x.start === 'number' ? x.start : Date.parse(x.start); const i = idx(ms); if (i >= 0 && i < n0 && x.change > 0) { arr[i] += x.change; has[i] = true; } }); });
    add(K.p, P); add(K.u, U);
    const tp = P.reduce((x, y) => x + y, 0), tu = U.reduce((x, y) => x + y, 0);
    const W = 800, H = 240, pl = 8, pr = 8, pt = 8, pb = 24, bw = (W - pl - pr) / n0, mx = Math.max(...P, ...U, 0.1) * 1.05;
    const Y = (v) => pt + (1 - v / mx) * (H - pt - pb);
    let g = '';
    for (let i = 0; i < n0; i++) {
      const x = pl + i * bw + bw * 0.14, w = bw * 0.72, d = new Date(s0.getTime()); let lbl = '';
      if (ST.per === 'day') lbl = i % 2 === 0 ? String(i).padStart(2, '0') : '';
      else if (ST.per === 'week') lbl = new Date(s0.getFullYear(), s0.getMonth(), s0.getDate() + i).toLocaleDateString(loc, { weekday: 'short' });
      else if (ST.per === 'month') lbl = (i + 1) % 2 === 1 ? String(i + 1) : '';
      else lbl = new Date(2000, i, 1).toLocaleDateString(loc, { month: 'short' });
      if (P[i] > 0) g += `<rect x="${x.toFixed(1)}" y="${Y(P[i]).toFixed(1)}" width="${w.toFixed(1)}" height="${(Y(0) - Y(P[i])).toFixed(1)}" rx="2" fill="#a9c1e2"><title>${esc(a.t('st.produced'))}: ${esc(a._num(P[i], 1))} kWh</title></rect>`;
      if (U[i] > 0) g += `<rect x="${x.toFixed(1)}" y="${Y(U[i]).toFixed(1)}" width="${w.toFixed(1)}" height="${(Y(0) - Y(U[i])).toFixed(1)}" rx="2" fill="#3d62a0"><title>${esc(a.t('st.used'))}: ${esc(a._num(U[i], 1))} kWh</title></rect>`;
      g += `<text x="${(x + w / 2).toFixed(1)}" y="${H - 7}" text-anchor="middle" font-size="${n0 > 20 ? 10 : 12}" fill="var(--muted)">${esc(lbl)}</text>`;
    }
    root.innerHTML = `<div class="bars"><svg viewBox="0 0 ${W} ${H}">${g}</svg></div>
      <div class="kpis auto" style="margin-top:8px"><div class="kpi"><div><div class="n">${tu > 0.3 ? esc(a._num(tp / tu, 2)) : '–'}</div><div class="t">${esc(a.t('st.cop'))}</div></div></div><div class="kpi"><div class="ic" style="background:#3d62a0"></div><div><div class="n">${esc(a._num(tu, 2))}<small>kWh</small></div><div class="t">${esc(a.t('st.used'))}</div></div></div><div class="kpi"><div class="ic" style="background:#a9c1e2"></div><div><div class="n">${esc(a._num(tp, 2))}<small>kWh</small></div><div class="t">${esc(a.t('st.produced'))}</div></div></div></div>`;
  } catch (e) { root.innerHTML = `<div class="empty">${esc(e.message || a.t('st.nodata'))}</div>`; }
}

pages.energy = {
  html: (a) => `${tiles(a, [
    ['iglu_power_heating', 'l.iglu_power_heating', 'mdi:fire', C.flow, 2], ['iglu_power_electricity', 'l.iglu_power_electricity', 'mdi:flash', C.power, 2], ['iglu_power_heater', 'l.iglu_power_heater', 'mdi:flash', C.orange, 2], ['iglu_cop', 'l.iglu_cop', 'mdi:gauge', C.cop, 2],
    ['iglu_scop_lifetime', 'l.iglu_scop_lifetime', 'mdi:chart-line', C.cop, 2], ['iglu_heat_produced_total', 'l.iglu_heat_produced_total', 'mdi:fire', C.flow, 0], ['iglu_electricity_total', 'l.iglu_electricity_total', 'mdi:flash', C.power, 0],
    ['iglu_time_compressor1', 'l.iglu_time_compressor1', 'mdi:timer-outline', C.tank, 0], ['iglu_time_heater', 'l.iglu_time_heater', 'mdi:timer-outline', C.orange, 0], ['iglu_time_operation', 'l.iglu_time_operation', 'mdi:timer-outline', C.blue, 0]])}
    ${statsHtml(a)}${chartCard(a, 'en1', 'en.power')}
    <div class="card"><h4>${esc(a.t('en.elday'))}</h4><div data-bars="el"></div></div><div class="card"><h4>${esc(a.t('en.heatday'))}</h4><div data-bars="heat"></div></div>`,
  mount(a) {
    a._content.onclick = (ev) => { const t = ev.target.closest('[data-st]'); if (!t) return; const [g, v] = t.dataset.st.split(':'); if (g === 'type') ST.type = v; else if (g === 'per') { ST.per = v; ST.off = 0; } else ST.off = Math.min(0, ST.off + Number(v)); a._content.querySelectorAll('[data-st]').forEach((b) => { const [g2, v2] = b.dataset.st.split(':'); if (g2 !== 'nav') b.classList.toggle('on', ST[g2 === 'type' ? 'type' : 'per'] === v2); }); statsDraw(a); };
  },
  draw(a) {
    const r = a._content; statsDraw(a);
    a._drawChart('en1', r, [line(a, 'iglu_power_heating', C.flow, 'l', { zero: true }), line(a, 'iglu_power_electricity', C.power), line(a, 'iglu_power_heater', C.orange), line(a, 'iglu_cop', C.cop, 'r')], hours(a));
    bars(a, r.querySelector('[data-bars="el"]'), [{ key: 'iglu_electricity_heating', name: a.t('l.iglu_electricity_heating'), color: C.flow }, { key: 'iglu_electricity_hot_water', name: a.t('l.iglu_electricity_hot_water'), color: C.ret }, { key: 'iglu_electricity_heater', name: a.t('l.iglu_electricity_heater'), color: C.orange }], 30, 'kWh');
    bars(a, r.querySelector('[data-bars="heat"]'), [{ key: 'iglu_energy_heating', name: a.t('l.iglu_energy_heating'), color: C.flow }, { key: 'iglu_energy_hot_water', name: a.t('l.iglu_energy_hot_water'), color: C.ret }], 30, 'kWh');
  },
};

/* Alarm log lives in Home Assistant storage (websocket iglu_modbus/alarm_log); "Check" only marks entries as seen. */
const alFmt = (a, ts) => new Date(ts * 1000).toLocaleString(a._loc, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: a._tz });
const alTags = (a, type, sim) => `<span class="atag">${esc(type)}</span>${sim ? `<span class="atag test">${esc(a.t('al.test'))}</span>` : ''}`;
const alDur = (a, s) => { const m = Math.max(0, Math.round(s / 60)); return m < 60 ? `${m} ${a.t('al.min')}` : `${Math.floor(m / 60)} ${a.t('al.h')} ${m % 60} ${a.t('al.min')}`; };
pages.alarms = {
  flags(a) {
    const names = a._cfg.names || {}, byId = {}; Object.entries(a._cfg.keys).forEach(([k, id]) => { byId[id] = k; });
    return Object.values(a._cfg.keys).map((id) => { const s = a._hass.states[id]; return s && { ...s, entity_id: id }; }).filter((s) => s && s.attributes && s.attributes.type && /^(Alarm|Warning)/.test(s.attributes.type))
      .map((s) => ({ id: s.entity_id, key: byId[s.entity_id], on: s.state === 'on', type: s.attributes.type, name: names[byId[s.entity_id]] || (s.attributes.friendly_name || s.entity_id).replace(/^IGLU (Modbus|varmepumpe)\s*/i, '') }))
      .sort((x, y) => (y.on - x.on) || x.name.localeCompare(y.name));
  },
  async load(a) {
    try { const r = await a._hass.callWS({ type: `iglu_modbus/alarm_log` }); a._alog = r.events || []; a._alogT = Date.now(); a._lv = a._alarmLevel(); a._renderChrome(); } catch (e) { a._alog = a._alog || []; }
    const w = a._content && a._content.querySelector('[data-alarmlist]'); if (w) w.innerHTML = this.list(a);
  },
  list(a) {
    const f = this.flags(a), act = f.filter((x) => x.on), log = a._alog || [], names = a._cfg.names || {};
    const open = {}; log.forEach((e) => { if (e.off == null && !open[e.key]) open[e.key] = e; });
    const nm = (k) => names[k] || k;
    const chk = (e) => (e.ack != null ? `<span class="chk done">${esc(a.t('al.checked'))} ${esc(alFmt(a, e.ack))}</span>` : `<button class="btn" data-do="al-ack" data-id="${e.id}">${esc(a.t('al.check'))}</button>`);
    const row = (x) => { const e = open[x.key];
      return `<div class="row${x.on ? (/^Warning/.test(x.type) ? ' act w' : ' act') : ''}" style="padding:6px 12px;gap:10px"><div class="lab">${esc(x.name)}${alTags(a, x.type, e && e.sim)}${e ? `<small style="display:block;margin:2px 0 0">${esc(a.t('al.since'))} ${esc(alFmt(a, e.on))}</small>` : ''}</div>${e ? `<div class="val">${chk(e)}</div>` : ''}<div class="val"><span class="dot2 ${x.on ? (/^Warning/.test(x.type) ? 'warn' : 'bad') : ''}"></span>${esc(a.t(x.on ? 'on' : 'off'))}</div></div>`; };
    const hist = log.filter((e) => e.off != null).slice(0, 60);
    const hrow = (e) => `<div class="row" style="padding:6px 12px;gap:10px"><div class="lab">${esc(nm(e.key))}${alTags(a, e.type, e.sim)}<small style="display:block;margin:2px 0 0">${esc(alFmt(a, e.on))} – ${esc(alFmt(a, e.off))} · ${esc(alDur(a, e.off - e.on))}</small></div><div class="val">${chk(e)}</div></div>`;
    const unchecked = log.some((e) => e.ack == null);
    const allBtn = unchecked ? `<button class="btn pri" data-do="al-ackall" style="margin-left:auto">${esc(a.t('al.checkall'))}</button>` : '';
    return `<div class="card"><h4>${esc(a.t('al.active'))}${allBtn}</h4>${act.length ? act.map(row).join('') : `<div class="sub2" style="margin:4px 0 0"><span class="dot2 on"></span>${esc(a.t('al.none'))}</div>`}<div class="sub2" style="margin:10px 0 0;font-size:12px">${esc(a.t('al.checknote'))}</div></div>
      <div class="card"><h4>${esc(a.t('al.history'))}<span class="grow"></span><small style="color:var(--muted);font-weight:500">${hist.length}</small></h4><div style="max-height:350px;overflow-y:auto;padding-right:4px">${hist.map(hrow).join('') || `<div class="sub2" style="margin:4px 0 0">${esc(a.t('al.nohistory'))}</div>`}</div></div>
      <div class="card"><h4>${esc(a.t('al.all'))}<span class="grow"></span><small style="color:var(--muted);font-weight:500">${f.length}</small></h4><div style="max-height:350px;overflow-y:auto;padding-right:4px">${f.map((x) => { const last = log.find((e) => e.key === x.key); return `<div class="row" style="padding:6px 12px;gap:10px"><div class="lab">${esc(x.name)}${alTags(a, x.type, last && last.sim)}<small style="display:block;margin:2px 0 0">${last ? `${esc(a.t(x.on ? 'al.since' : 'al.last'))} ${esc(alFmt(a, last.on))}` : esc(a.t('al.never'))}</small></div><div class="val"><span class="dot2 ${x.on ? (/^Warning/.test(x.type) ? 'warn' : 'bad') : ''}"></span>${esc(a.t(x.on ? 'on' : 'off'))}</div></div>`; }).join('') || `<div class="msg">${esc(a.t('nodata'))}</div>`}</div></div>`;
  },
  html: (a) => `${tiles(a, [['iglu_active_alarms', 'l.iglu_active_alarms', 'mdi:alert', C.flow, 't'], ['iglu_active_warnings', 'l.iglu_active_warnings', 'mdi:alert-outline', C.orange, 't'], ['iglu_status', 'tile.status', 'mdi:heat-pump', C.tank, 't']])}<div data-alarmlist style="display:grid;gap:16px">${pages.alarms.list(a)}</div>`,
  tiles(a) {
    // several active signals do not fit in a tile: show the count, the names are in the list below
    const f = this.flags(a);
    [['iglu_active_alarms', /^Alarm/], ['iglu_active_warnings', /^Warning/]].forEach(([k, re]) => {
      const el = a._content.querySelector(`[data-v="${k}"]`); const on = f.filter((x) => x.on && re.test(x.type));
      if (el && on.length > 1) { el.textContent = `${on.length} ${a.t('al.nactive')}`; el.title = on.map((x) => x.name).join(', '); }
    });
  },
  mount(a) {
    this.tiles(a);
    this.load(a);
    a._content.onclick = async (ev) => {
      const t = ev.target.closest('[data-do]'); if (!t) return;
      const d = t.dataset.do; if (d !== 'al-ack' && d !== 'al-ackall') return;
      try { await a._hass.callService("iglu_modbus", 'acknowledge_alarms', d === 'al-ack' ? { id: Number(t.dataset.id) } : {}); } catch (e) { /* shown again on the next refresh */ }
      this.load(a);
    };
  },
  update(a) { this.tiles(a); this.load(a); },
  draw(a) { this.tiles(a); },
};

/* ---------- Settings / Controls ---------- */
const LOCK = 'lock.iglu_control';
const GROUPS = [
  { t: 'set.operation', icon: 'mdi:heat-pump', items: [['switch', 'switch.iglu_on'], ['select', 'select.iglu_mode'], ['switch', 'switch.iglu_comfort'], ['number', 'number.iglu_comfort_t'], ['switch', 'switch.iglu_eco'], ['number', 'number.iglu_eco_t']] },
  { t: 'set.hotwater', icon: 'mdi:water-boiler', items: [['switch', 'switch.iglu_hot_water_en'], ['number', 'number.iglu_hot_water_sp'], ['number', 'number.iglu_max_boiler_t'], ['number', 'number.iglu_hot_water_hist'], ['select', 'select.iglu_disinfection_day'], ['number', 'number.iglu_disinfection_hour']] },
  { t: 'set.heating', icon: 'mdi:radiator', items: [['number', 'number.iglu_indoor_sp'], ['number', 'number.iglu_indoor_t_hist'], ['number', 'number.iglu_curve_offset'], ['number', 'number.iglu_max_water_t'], ['number', 'number.iglu_min_pump_speed_winter']] },
  { t: 'set.season', icon: 'mdi:weather-sunny', items: [['number', 'number.iglu_winter_t_on'], ['number', 'number.iglu_summer_t_on'], ['switch', 'switch.iglu_outdoor_unit_silent_mode_en'], ['select', 'select.iglu_heat_type_mode']] },
];
const unlocked = (a) => (a._hass.states[LOCK] || {}).state === 'unlocked';
function ctlHtml(kind, id) {
  if (kind === 'switch') return `<button class="sw" data-do="sw" data-id="${id}" aria-label="toggle"></button>`;
  if (kind === 'select') return `<select data-do="sel" data-id="${id}"></select>`;
  return `<button class="pm" data-do="step" data-dir="-1" data-id="${id}">−</button><input type="range" data-do="num" data-id="${id}"><button class="pm" data-do="step" data-dir="1" data-id="${id}">+</button><span class="num" data-numval></span>`;
}
function lockHtml(a) {
  const s = a._hass.states[LOCK]; if (!s) return `<div class="card"><div class="msg">${esc(a.t('nodata'))}</div></div>`;
  return `<div class="card"><div class="lockbar"><div class="ic" data-lockic></div><div style="flex:1;min-width:200px"><div style="font-weight:600" data-locktitle></div><div class="sub2" style="margin:0" data-locksub></div></div>
    <input data-lockcode type="password" inputmode="numeric" autocomplete="off" placeholder="${esc(a.t('set.code'))}" style="display:none"><button class="btn pri" data-do="unlock">${esc(a.t('set.unlock'))}</button><button class="btn" data-do="lock">${esc(a.t('set.lock'))}</button></div><div class="toast" data-toast="lock"></div></div>`;
}
function syncControls(a) {
  const root = a._content, un = unlocked(a), ls = a._hass.states[LOCK];
  const ic = root.querySelector('[data-lockic]');
  if (ic && ls) {
    ic.style.background = un ? '#22c55e' : '#94a3b8'; ic.innerHTML = `<ha-icon icon="${un ? 'mdi:lock-open-variant' : 'mdi:lock'}"></ha-icon>`;
    root.querySelector('[data-locktitle]').textContent = a.t(un ? 'set.unlocked' : 'set.locked'); root.querySelector('[data-locksub]').textContent = a.t(un ? 'set.unlockedsub' : 'set.lockedsub');
    const code = root.querySelector('[data-lockcode]'); code.style.display = !un && ls.attributes.code_format ? '' : 'none';
    root.querySelector('[data-do="unlock"]').style.display = un ? 'none' : ''; root.querySelector('[data-do="lock"]').style.display = un ? '' : 'none';
  }
  root.querySelectorAll('[data-do="sw"]').forEach((b) => { const s = a._hass.states[b.dataset.id]; b.classList.toggle('on', !!s && s.state === 'on'); b.disabled = !un || !s; });
  root.querySelectorAll('[data-do="sel"]').forEach((el) => {
    const s = a._hass.states[el.dataset.id]; if (!s) return; const opts = s.attributes.options || [];
    if (el.options.length !== opts.length) el.innerHTML = opts.map((o) => `<option value="${esc(o)}">${esc(a.tv(o, el.dataset.id))}</option>`).join('');
    if (a.shadowRoot.activeElement !== el) el.value = s.state; el.disabled = !un;
  });
  root.querySelectorAll('[data-do="num"]').forEach((el) => {
    const s = a._hass.states[el.dataset.id]; if (!s) return; const at = s.attributes;
    el.min = at.min; el.max = at.max; el.step = at.step || 1;
    if (a.shadowRoot.activeElement !== el && !el.dataset.drag) el.value = s.state;
    el.disabled = !un; const row = el.closest('.ctl');
    row.querySelector('[data-numval]').textContent = `${a._num(Number(el.value), (at.step && at.step < 1) ? 1 : 0)}${at.unit_of_measurement ? ` ${at.unit_of_measurement}` : ''}`;
    row.querySelectorAll('[data-do="step"]').forEach((b) => { b.disabled = !un; });
  });
}
async function call(a, domain, service, data) {
  const toast = a._content.querySelector('[data-toast="lock"]');
  try { await a._hass.callService(domain, service, data); if (toast) { toast.className = 'toast'; toast.textContent = a.t('saved'); } }
  catch (e) { if (toast) { toast.className = 'toast err'; toast.textContent = (e && e.message) || String(e); } }
}
pages.settings = {
  html: (a) => `${lockHtml(a)}<div class="cols">${GROUPS.map((g) => {
    const rows = g.items.filter(([, id]) => a._hass.states[id]).map(([k, id]) => `<div class="row"><div class="lab">${esc(a.t(`c.${id.split('.')[1]}`))}</div><div class="ctl" data-ctl="${id}">${ctlHtml(k, id)}</div></div>`).join('');
    return rows ? `<div class="card"><h4><ha-icon icon="${g.icon}"></ha-icon>${esc(a.t(g.t))}</h4>${rows}</div>` : '';
  }).join('')}</div>${curveCard(a, true)}`,
  mount(a) {
    curveMount(a, true); syncControls(a); curvePaint(a);
    a._content.onclick = (ev) => {
      const t = ev.target.closest('[data-do]'); if (!t) return;
      const d = t.dataset.do;
      if (d === 'unlock') { const code = a._content.querySelector('[data-lockcode]').value; call(a, 'lock', 'unlock', code ? { entity_id: LOCK, code } : { entity_id: LOCK }); }
      else if (d === 'lock') call(a, 'lock', 'lock', { entity_id: LOCK });
      else if (d === 'sw' && unlocked(a)) { const on = (a._hass.states[t.dataset.id] || {}).state === 'on'; call(a, 'switch', on ? 'turn_off' : 'turn_on', { entity_id: t.dataset.id }); }
      else if (d === 'step' && unlocked(a)) {
        const s = a._hass.states[t.dataset.id]; if (!s) return; const at = s.attributes, step = Number(at.step) || 1;
        const v = Math.max(Number(at.min), Math.min(Number(at.max), Math.round((Number(s.state) + step * Number(t.dataset.dir)) / step) * step));
        call(a, 'number', 'set_value', { entity_id: t.dataset.id, value: Math.round(v * 100) / 100 });
      } else if (d === 'curve-save') curveSave(a);
      else if (d === 'curve-cancel') { cv.draft = null; curvePaint(a); }
    };
    a._content.oninput = (ev) => { const el = ev.target.closest('[data-do="num"]'); if (!el) return; el.dataset.drag = '1'; const at = a._hass.states[el.dataset.id].attributes; el.closest('.ctl').querySelector('[data-numval]').textContent = `${a._num(Number(el.value), (at.step && at.step < 1) ? 1 : 0)}${at.unit_of_measurement ? ` ${at.unit_of_measurement}` : ''}`; };
    a._content.onchange = (ev) => {
      const el = ev.target.closest('[data-do="num"],[data-do="sel"]'); if (!el || !unlocked(a)) return;
      if (el.dataset.do === 'num') { delete el.dataset.drag; call(a, 'number', 'set_value', { entity_id: el.dataset.id, value: Number(el.value) }); }
      else call(a, 'select', 'select_option', { entity_id: el.dataset.id, option: el.value });
    };
  },
  update(a) { syncControls(a); curvePaint(a); },
  draw(a) { curvePaint(a); },
};

async function api(path, opts = {}) {
  const res = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...opts });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

let profiles = [];
let commands = [];
let config = null;

const els = {
  manufacturerSelect: document.getElementById('manufacturerSelect'),
  manufacturerDetails: document.getElementById('manufacturerDetails'),
  modeSelect: document.getElementById('modeSelect'),
  pollHz: document.getElementById('pollHz'),
  runtimeStatus: document.getElementById('runtimeStatus'),
  events: document.getElementById('events'),
  bindingsBody: document.getElementById('bindingsBody'),
  statusPill: document.getElementById('statusPill'),
};

function esc(s) { return String(s ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;'); }

function renderManufacturerDetails() {
  const id = els.manufacturerSelect.value;
  const p = profiles.find(x => x.id === id);
  if (!p) { els.manufacturerDetails.innerHTML = ''; return; }
  const caps = Object.entries(p.capabilities || {}).map(([k,v]) => `${k}: ${v ? 'yes' : 'no'}`).join(' · ');
  els.manufacturerDetails.innerHTML = `
    <div><strong>${esc(p.name)}</strong> <span class="meta">(${esc(p.country)})</span></div>
    <div class="meta">Models: ${esc((p.models||[]).join(', '))}</div>
    <div class="meta">${esc(p.notes)}</div>
    <div class="meta">Capabilities: ${esc(caps)}</div>
  `;
}

function commandOptions(selected) {
  return commands.map(c => `<option value="${esc(c.id)}" ${c.id===selected?'selected':''}>${esc(c.id)}</option>`).join('');
}

function renderBindings() {
  const bindings = config.bindings || [];
  els.bindingsBody.innerHTML = bindings.map((b, idx) => `
    <tr>
      <td><input data-idx="${idx}" data-field="label" value="${esc(b.label||'')}" /></td>
      <td>
        <select data-idx="${idx}" data-field="input_type">
          ${['button','axis','hat'].map(t => `<option value="${t}" ${b.input_type===t?'selected':''}>${t}</option>`).join('')}
        </select>
      </td>
      <td><input data-idx="${idx}" data-field="input_id" value="${esc(b.input_id||'')}" /></td>
      <td><select data-idx="${idx}" data-field="command">${commandOptions(b.command)}</select></td>
      <td><input class="small" data-idx="${idx}" data-field="scale" type="number" step="0.1" value="${esc(b.scale ?? 1)}" /></td>
      <td><input class="small" data-idx="${idx}" data-field="deadzone" type="number" step="0.01" value="${esc(b.deadzone ?? 0.15)}" /></td>
      <td style="text-align:center"><input data-idx="${idx}" data-field="requires_enable" type="checkbox" ${b.requires_enable?'checked':''} /></td>
      <td><button class="danger-btn" data-remove="${idx}">Remove</button></td>
    </tr>
  `).join('');

  els.bindingsBody.querySelectorAll('[data-field]').forEach(el => {
    el.addEventListener('change', (e) => {
      const idx = Number(e.target.dataset.idx);
      const field = e.target.dataset.field;
      const b = config.bindings[idx];
      if (!b) return;
      if (field === 'requires_enable') b[field] = e.target.checked;
      else if (field === 'scale' || field === 'deadzone') b[field] = Number(e.target.value);
      else b[field] = e.target.value;
    });
  });
  els.bindingsBody.querySelectorAll('[data-remove]').forEach(btn => {
    btn.addEventListener('click', () => {
      const idx = Number(btn.dataset.remove);
      config.bindings.splice(idx, 1);
      renderBindings();
    });
  });
}

function addBinding() {
  config.bindings.push({
    input_type: 'button', input_id: 'button:0', command: 'store_image',
    label: 'New binding', scale: 1.0, deadzone: 0.15, inverted: false, requires_enable: false
  });
  renderBindings();
}

async function loadAll() {
  [profiles, commands, config] = await Promise.all([
    api('/api/profiles'), api('/api/commands'), api('/api/config')
  ]);
  els.manufacturerSelect.innerHTML = profiles.map(p => `<option value="${esc(p.id)}">${esc(p.name)} — ${esc(p.id)}</option>`).join('');
  els.manufacturerSelect.value = config.manufacturer || profiles[0]?.id;
  els.modeSelect.value = config.mode || 'carm';
  els.pollHz.value = config.poll_hz || 30;
  document.getElementById('shadowMode').checked = !!config.shadow_mode;
  document.getElementById('xrayDeadman').checked = !!config.xray_requires_deadman;
  renderManufacturerDetails();
  renderBindings();
  await refreshStatus();
}

async function refreshStatus() {
  const st = await api('/api/status');
  const rt = st.runtime || {};
  els.runtimeStatus.innerHTML = `
    <div><strong>Gamepad:</strong> ${rt.gamepad_connected ? 'connected' : 'not connected'} ${rt.gamepad_name ? `(${esc(rt.gamepad_name)})` : ''}</div>
    <div class="meta">Manufacturer: ${esc(st.config?.manufacturer || '')} · Mode: ${esc(st.config?.mode || '')} · Poll: ${esc(st.config?.poll_hz || '')} Hz</div>
    <div class="meta">Shadow mode: ${esc(String(st.config?.shadow_mode))} · X-ray deadman required: ${esc(String(st.config?.xray_requires_deadman))} · Watchdog tripped: ${esc(String(rt.watchdog_tripped||false))}</div>
    <div class="meta">Last axes: ${esc(JSON.stringify(rt.last_snapshot_axes || {}))}</div>
  `;
  const shadow = !!(st.config && st.config.shadow_mode);
  els.statusPill.textContent = (shadow ? '[SHADOW] ' : '[LIVE] ') + (rt.gamepad_connected ? `Gamepad connected: ${rt.gamepad_name || ''}` : 'No gamepad connected (UI-only)');
  els.statusPill.style.color = shadow ? '#f4c76b' : '#ff9b9b';

  const events = await api('/api/events');
  els.events.innerHTML = events.slice(0, 60).map(e => {
    const cls = e.blocked_reason ? 'event blocked' : 'event';
    const ts = e.timestamp ? new Date(e.timestamp * 1000).toLocaleTimeString() : '';
    const reason = e.blocked_reason ? ` — BLOCKED: ${esc(e.blocked_reason)}` : '';
    return `<div class="${cls}"><span class="ts">${esc(ts)}</span>${esc(e.command)} val=${Number(e.value||0).toFixed(2)} → ${esc(e.vendor_command||'')} [${esc(e.manufacturer||'')}/${esc(e.mode||'')}]${reason}</div>`;
  }).join('') || '<div class="muted">No events yet. Move a mapped control.</div>';
}

async function saveSystem() {
  config.manufacturer = els.manufacturerSelect.value;
  config.mode = els.modeSelect.value;
  config.poll_hz = Number(els.pollHz.value || 30);
  config.shadow_mode = document.getElementById('shadowMode').checked;
  config.xray_requires_deadman = document.getElementById('xrayDeadman').checked;
  config = await api('/api/config', { method: 'POST', body: JSON.stringify(config) });
  renderManufacturerDetails();
  await refreshStatus();
}

async function toggleShadow() {
  const shadow = !document.getElementById('shadowMode').checked;
  config = await api('/api/shadow', { method:'POST', body: JSON.stringify({shadow_mode: shadow}) });
  document.getElementById('shadowMode').checked = !!config.shadow_mode;
  await refreshStatus();
}

async function saveBindings() {
  // sync any pending field values by reading DOM (in case change not fired)
  els.bindingsBody.querySelectorAll('[data-field]').forEach(el => {
    const idx = Number(el.dataset.idx); const field = el.dataset.field; const b = config.bindings[idx]; if (!b) return;
    if (field === 'requires_enable') b[field] = el.checked;
    else if (field === 'scale' || field === 'deadzone') b[field] = Number(el.value);
    else b[field] = el.value;
  });
  config = await api('/api/config', { method: 'POST', body: JSON.stringify({ bindings: config.bindings }) });
  renderBindings();
  els.statusPill.textContent = 'Bindings saved';
}

async function resetDefaults() {
  if (!confirm('Reset bindings to defaults? This will overwrite current mappings.')) return;
  // load defaults from a fresh config by asking server? easier: keep a local copy by reloading after a reset endpoint isn't present.
  // We'll reconstruct by fetching default file pattern via a small trick: just reload page after saving default from embedded.
  const resp = await fetch('/api/config');
  const current = await resp.json();
  // naive reset: fetch static default by calling save with no bindings? Not supported. Instead do it client-side using known defaults.
  // Simpler: tell user to delete config; but we can implement by pulling defaults from a JS constant.
  config.bindings = defaultBindings();
  config = await api('/api/config', { method: 'POST', body: JSON.stringify({ bindings: config.bindings }) });
  renderBindings();
}

function defaultBindings() {
  // Mirror of python default_bindings() for UI reset convenience.
  const B = (input_type,input_id,command,label,scale=1.0,deadzone=0.15,requires_enable=false) => ({input_type,input_id,command,label,scale,deadzone,inverted:false,requires_enable});
  return [
    B('button','button:4','enable_motion','LB - Deadman enable (hold for motion)',1,0.15,false),
    B('button','button:7','emergency_stop','Start - Emergency stop',1,0.15,false),
    B('button','button:6','park','Back - Park',1,0.15,false),
    B('button','button:5','mode_toggle','RB - Toggle C-arm/Table mode',1,0.15,false),
    B('axis','axis:5:+','fluoro','RT - Fluoro (hold)',1,0.05,false),
    B('button','button:0','acquire','A - Acquire/Cine',1,0.15,false),
    B('button','button:1','store_image','B - Store image',1,0.15,false),
    B('button','button:2','roadmap','X - Roadmap',1,0.15,false),
    B('button','button:3','freeze','Y - Freeze/LIH',1,0.15,false),
    B('axis','axis:4:+','dsa','LT - DSA (hold)',1,0.05,false),
    B('axis','axis:0:-','carm_lao','Left stick left - LAO',1,0.18,true),
    B('axis','axis:0:+','carm_rao','Left stick right - RAO',1,0.18,true),
    B('axis','axis:1:-','carm_cra','Left stick up - Cranial',1,0.18,true),
    B('axis','axis:1:+','carm_cau','Left stick down - Caudal',1,0.18,true),
    B('axis','axis:3:-','table_up','Right stick up - Table up',1,0.18,true),
    B('axis','axis:3:+','table_down','Right stick down - Table down',1,0.18,true),
    B('axis','axis:2:-','table_west','Right stick left - Table lateral left',1,0.18,true),
    B('axis','axis:2:+','table_east','Right stick right - Table lateral right',1,0.18,true),
    B('hat','hat:0:up','collimate_close','D-pad up - Collimate close',1,0.15,true),
    B('hat','hat:0:down','collimate_open','D-pad down - Collimate open',1,0.15,true),
    B('hat','hat:0:left','zoom_out','D-pad left - Zoom out',1,0.15,true),
    B('hat','hat:0:right','zoom_in','D-pad right - Zoom in',1,0.15,true),
    B('button','button:9','table_north','Left stick click - Table north/head',1,0.15,true),
    B('button','button:10','table_south','Right stick click - Table south/feet',1,0.15,true),
  ];
}

document.getElementById('saveSystem').addEventListener('click', saveSystem);
document.getElementById('saveBindings').addEventListener('click', saveBindings);
document.getElementById('addBinding').addEventListener('click', addBinding);
document.getElementById('resetDefaults').addEventListener('click', resetDefaults);
document.getElementById('refresh').addEventListener('click', loadAll);
document.getElementById('toggleShadow').addEventListener('click', toggleShadow);
els.manufacturerSelect.addEventListener('change', renderManufacturerDetails);

loadAll().catch(err => {
  els.statusPill.textContent = 'Error loading config';
  els.runtimeStatus.textContent = err.message;
});
setInterval(() => { refreshStatus().catch(()=>{}); }, 1500);

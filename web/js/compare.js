// FALCON map, compare.js: Cargo: the Sea vs air and Nearby ports views, and the wording of limits.
// Loaded in order by index.html; all files share one global scope.

// ------------------------------------------------------ cargo: compare
// Planner screen, step 2. A side-by-side view is the same plan run once per option (comparisons.py,
// _column): the Plan, everything by sea, everything that can fly by air; or the destination and the
// nearby ports. A view never picks: each option says when its last ton is in and what holds it.
// A cell makes the date when its last ton arrives by then (closure, with the lift on hand).
const late = c => !c.available || c.closure == null || c.closure > due + 1e-9;
const r1 = x => Math.round(x * 10) / 10;
const signed = (x, d = 1) => `${x > 0 ? "+" : ""}${fmt(x, d)}`;
const turnName = i => i ? `What-if ${i}` : "Start";

// What sets a cell's closure. The server sends it as fields (see lift.py); these are the only places that word it.
// limitLabel names the resource ("Subic Bay discharge rate"); limitText states it with its numbers.
// A lift type's short name, from the data (lift_rules.json "short").
const liftShort = type => meta && (meta.lift.ships[type] || meta.lift.aircraft[type] || {}).short || type;
const fromText = l => l.from && l.from.length ? ` (from ${l.from.join(", ")})` : "";
function limitLabel(l) {
  if (!l) return "";
  const s = liftShort(l.type);
  return { port: () => `${l.place} ${l.work === "loading" ? "loading" : "discharge"} rate`,
           ships: () => `${s} ships on hand`, ships_arriving: () => `${s} reaching ${l.at}`, no_ships: () => `No ${s} can reach ${l.at}`,
           aircraft: () => `${s} sortie rate`, mog: () => `Working MOG at ${l.place}`,
           aircraft_arriving: () => `${s} reaching ${l.at}`, no_aircraft: () => `No ${s} on hand`,
           road: () => `Trucking ${l.from} to ${l.to}` }[l.kind]();
}
// The numbers behind a limit, short: "5,500 st at 2,000 st/d".
function limitNumbers(l) {
  if (!l) return "";
  return { port: () => `${fmt(l.demand_st)} st at ${fmt(l.rate_st_per_day)} st/d`,
           ships: () => `${l.count} for ${l.loads} loads`, aircraft: () => `${l.count} aircraft, ${fmt(l.sorties_per_day, 1)} sorties a day`,
           mog: () => `${fmt(l.sorties_per_day, 1)} sorties a day`,
           ships_arriving: () => l.from.length ? `from ${l.from.join(", ")}` : "", aircraft_arriving: () => l.from.length ? `from ${l.from.join(", ")}` : "",
           no_ships: () => "", no_aircraft: () => "",
           road: () => `${fmt(l.demand_st)} st at ${fmt(l.rate_st_per_day)} st/d` }[l.kind]();
}
function limitText(l) {
  if (!l) return "";
  return { port: () => `${l.place} ${l.work} ${fmt(l.demand_st)} short tons at ${fmt(l.rate_st_per_day)} a day`,
           ships: () => `${l.count} ${l.name}${l.count === 1 ? "" : "s"} for ${l.loads} loads`,
           ships_arriving: () => `${l.name}s reaching ${l.at}${fromText(l)}`,
           no_ships: () => `No ${l.name.toLowerCase()} can reach ${l.at}`,
           aircraft: () => `${l.count} ${l.name}${fromText(l)}: ${fmt(l.sorties_per_day, 1)} sorties a day`,
           mog: () => `${l.place}: ${fmt(l.sorties_per_day, 1)} sorties a day (working MOG)`,
           aircraft_arriving: () => `${l.name} reaching ${l.at}${fromText(l)}`, no_aircraft: () => `No ${l.name} on hand`,
           road: () => `trucking ${l.from} to ${l.to}: ${fmt(l.demand_st)} short tons at ${fmt(l.rate_st_per_day)} a day (${l.trucks} trucks)` }[l.kind]();
}

// A sea cell's distance and named passages.
function seaFacts(r, c) {
  const legs = c.legs.map(k => r.legs[k]).filter(l => l.mode === "sea");
  return { nm: legs.reduce((n, l) => n + l.length_nm, 0), via: [...new Set(legs.flatMap(l => l.passages))] };
}

// ------------------------------------------------------ side by side
// One line per option: when the last ton is in, the option, and what holds it. Everything else (tons each
// way, ships, sorties, the port, the road on, the classes) opens under the line on a click, so the eye
// reads one number per option. Colour is on the date only: red after the arrive-by day.
let openCol = null;
const isLate = last => last == null || last > due + 1e-9;
const ROAD_WHY = { no_land: "not joined to %s by land", denied: "the road to %s crosses an area of denial" };

function optionSub(r, col) {
  const parts = [];
  if (r.lens === "pod") {
    if (col.distance_nm) parts.push(`${fmt(col.distance_nm)} nm away`);
    else parts.push("the destination");
    if (col.onward && !col.onward.reachable) parts.push(ROAD_WHY[col.onward.reason].replace("%s", byId[currentTo].name));
  } else parts.push(col.sub);
  if (col.limit) parts.push(`held by ${limitLabel(col.limit)}`);
  else if (col.last != null) parts.push("nothing waits after the first loads");
  else if (col.last == null && col.why && !(col.onward && !col.onward.reachable)) parts.push(col.why.replace(/\.$/, ""));
  return parts.join(" · ");
}

function optionMargin(col) {
  if (col.last == null) return "can't get there";
  const m = r1(due - col.last);
  return m > 0 ? `${fmt(m, 1)} d to spare` : m < 0 ? `${fmt(-m, 1)} d late` : "on the day";
}

// The classes in one option, grouped where mode and day are the same, latest first.
function classGroups(r, col) {
  const groups = [];
  for (const x of r.rows) {
    const c = x.cells[col.id], mode = c.available ? (c.mode === "sea" ? "sea" : "air") : "—";
    const day = c.available ? c.closure : null, g = groups.find(k => k.mode === mode && k.day === day && !k.fell && !c.fallback);
    if (g) { g.ids.push(x.class); g.tons += x.short_tons || 0; }
    else groups.push({ ids: [x.class], mode, day, tons: x.short_tons || 0, fell: c.fallback || (!c.available && c.why) || null,
                       name: x.name });
  }
  return groups.sort((a, b) => (b.day ?? 1e9) - (a.day ?? 1e9));
}

function optionDetail(r, col) {
  const kv = [];
  if (col.limit && limitNumbers(col.limit)) kv.push(["Limit", esc(limitNumbers(col.limit))]);
  kv.push(["By sea / air", `${fmt(col.tons.sea)} / ${fmt(col.tons.air)} short tons`]);
  const sorties = Object.entries(col.sorties).map(([k, n]) => `${liftShort(k)} ${fmt(n)}`).join(", ");
  kv.push(["Lift", `${col.ships} ship${col.ships === 1 ? "" : "s"} sail${sorties ? ` · sorties: ${sorties}` : ""}`]);
  if (r.lens === "pod") {
    const p = col.port;
    kv.push(["Port", `${p.harbor_size || "unrated"} harbor · discharges ${fmt(p.rate_st_per_day)} st/d${p.figure ? "" : " (what-if)"}`]);
    if (col.onward && col.onward.reachable)
      kv.push(["On by road", `${fmt(col.onward.nm)} nm to ${esc(byId[currentTo].name)}, ${fmt(col.onward.hours, 1)} h` +
               (col.onward.rate_st_per_day ? ` · trucks move ${fmt(col.onward.rate_st_per_day)} st/d` : "")]);
    else if (col.onward) kv.push(["On by road", esc(ROAD_WHY[col.onward.reason].replace("%s", byId[currentTo].name))]);
  }
  const bcol = r.base && r.base.columns.find(k => k.id === col.id);
  if (bcol) kv.push([turnName(base), dPlus(bcol.last)]);
  let h = `<div class="sod"><div class="kv">${kv.map(([k, v]) => `<span>${k}</span><span>${v}</span>`).join("")}</div>`;
  h += `<table class="tb"><thead><tr><th>Class</th><th>Mode</th><th class="r">Short tons</th><th class="r">All in</th></tr></thead><tbody>`;
  for (const g of classGroups(r, col)) {
    const on = picked && picked.col === col.id && g.ids.includes(picked.cls);
    const name = g.ids.length === 1 ? `<b>${g.ids[0]}</b> ${esc(g.name)}` : `<b>${g.ids.join(", ")}</b>`;
    h += `<tr class="cls${on ? " pick" : ""}" data-cls="${g.ids[0]}" data-col="${esc(col.id)}"${g.fell ? ` title="${esc(g.fell)}"` : ""}>` +
      `<td>${name}${g.fell ? `<span class="fell">*</span>` : ""}</td><td>${g.mode}</td><td class="r">${fmt(g.tons)}</td>` +
      `<td class="r${isLate(g.day) ? " late" : ""}">${g.day == null ? (g.mode === "—" ? "no way" : "no lift") : fmt(g.day, 1)}</td></tr>`;
  }
  h += `</tbody></table>`;
  if (r.lens === "mode" && col.id !== "plan")
    h += `<button class="tryopt" data-col="${esc(col.id)}">Try ${esc(col.label.toLowerCase())} as a what-if</button>`;
  return h + `</div>`;
}

// Try a Sea vs air option: the classes' modes become that option's, in a what-if.
function tryOption(col) {
  forkIfBaseline();
  const t = turns[cur];
  t.modes = {}; t.why = { ...(t.why || {}) };
  for (const [cid, m] of Object.entries(col.modes)) {
    if (m !== meta.lift.normal_mode[cid] && !(m === "air" && meta.flies[cid] === "none")) { t.modes[cid] = m; t.why["mode:" + cid] = "sea_air"; }
    else delete t.why["mode:" + cid];
  }
  picked = null; openCol = null; setMode(null); drawAreas(); go();
}

function renderSideBySide() {
  const r = cmp;
  if (openCol && !r.columns.some(c => c.id === openCol)) openCol = null;
  let h = changesBox() + sec(r.lens === "pod" ? "Where the sea cargo lands" : "How it moves", "click one to open it");
  h += `<div class="sbs">`;
  for (const col of r.columns) {
    const open = openCol === col.id;
    h += `<div class="so${open ? " open" : ""}" data-col="${esc(col.id)}">` +
      `<span class="d ${isLate(col.last) ? "late" : "ok"}">${col.last == null ? "—" : dPlus(col.last)}</span>` +
      `<span><span class="n">${esc(col.label)}</span><span class="s">${esc(optionSub(r, col))}</span></span>` +
      `<span class="m">${optionMargin(col)}</span></div>`;
    if (open) h += optionDetail(r, col);
  }
  h += `</div>`;
  if (r.lens === "pod") h += `<div class="tnote">Air cargo still flies to ${esc(byId[currentTo].name)}. Sea cargo landed at a nearby port goes on by truck, and the date is when it reaches ${esc(byId[currentTo].name)}.</div>`;
  h += figuresBlock(r.figures, []);
  el("plan").innerHTML = h;
  el("plan").querySelectorAll(".chg button").forEach(b => b.onclick = () => changeList[+b.dataset.u].undo());
  el("plan").querySelectorAll(".so").forEach(d => d.onclick = () => {
    openCol = openCol === d.dataset.col ? null : d.dataset.col; picked = null;
    renderSideBySide(); drawCargo(); drawMarks();
  });
  el("plan").querySelectorAll("tr.cls").forEach(tr => tr.onclick = () => {
    const same = picked && picked.cls === tr.dataset.cls && picked.col === tr.dataset.col;
    picked = same ? null : { cls: tr.dataset.cls, col: tr.dataset.col };
    renderSideBySide(); drawCargo(); drawMarks();
  });
  el("plan").querySelectorAll("button.tryopt").forEach(b => b.onclick = () => tryOption(r.columns.find(c => c.id === b.dataset.col)));
  const f = el("plan").querySelector("details.figs");
  if (f) f.ontoggle = e => { figsOpen = e.target.open; };
  renderDetail();
}

function renderCompare() {
  const r = cmp;
  el("rhead").textContent = `${turnName(cur)} · ${currentFrom ? byId[currentFrom].name : "?"} → ${currentTo ? byId[currentTo].name : "?"} · arrive by D+${due}`;
  const l = meta && meta.lenses.find(x => x.id === lens);
  el("lensNote").textContent = l && lens !== "plan" ? l.note : "";
  for (const b of el("lens").querySelectorAll("button")) b.classList.toggle("on", b.dataset.lens === lens);
  document.body.classList.toggle("plan-lens", lens === "plan");
  el("csum").textContent = "";
  if (!r) { el("plan").innerHTML = ""; el("detail").innerHTML = ""; return; }
  if (r.lens === "plan") renderPlan(); else renderSideBySide();
}

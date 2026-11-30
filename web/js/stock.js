// FALCON map, stock.js: the Stock tab. Where the need on the left comes from: each stock posture
// (where the stock for it is held), side by side, in this what-if's situation and the baseline's.
// Loaded in order by index.html; all files share one global scope.

let stk = null, openPosture = null;
const POSTURE_COLOUR = ["#e8b04c", "#4ad4a0", "#7fb0ee", "#c58bdd"];
const stockSite = id => meta.stock.sites.find(s => s.id === id);

async function goStock(fit) {
  const msg = el("msg");
  const cargo = meta.classes.filter(c => el("cls-" + c.id).checked).map(c => ({ class: c.id, short_tons: tons[c.id] }));
  if (!cargo.length) { msg.className = "err"; msg.textContent = "Pick at least one class of supply."; stk = null; renderCompare(); drawStock(); return; }
  const split = list => ({ areas: plain(list.filter(a => a.kind !== "wez")), wez: plain(list.filter(a => a.kind === "wez")) });
  const counts = t => Object.fromEntries(liftTypes().map(([k]) => [k, liftGroups(t, k).reduce((n, g) => n + g.count, 0)]));
  const body = { to: currentTo, cargo, ...split(turns[cur].areas), lift: counts(turns[cur]),
                 base: cur === base ? null : split(turns[base].areas) };
  msg.className = ""; msg.textContent = "";
  el("csum").textContent = "Working it out...";
  const ticket = ++pending;
  const data = await post("/api/postures", body).catch(e => ({ error: String(e) }));
  if (ticket !== pending || appMode !== "cargo" || lens !== "stock") return;
  if (data.error) { msg.className = "err"; msg.textContent = data.error; stk = null; renderCompare(); drawStock(); return; }
  stk = data; cmp = null;
  el("right").title = `Worked out in ${data.ms} ms`;
  renderCompare(); drawCargo(); drawStock(); drawMarks();
  if (fit) fitStock();
}

const pct = x => `${Math.round(x * 100)}%`;
// The most of the need a posture gets in, at the last check day: what's left when sites are cut off.
const reach = p => p.share[stk.check_days[stk.check_days.length - 1]];

function renderStock() {
  const r = stk;
  let h = changesBox();
  h += sec("Where the need comes from", "click one to open it");
  h += `<div class="sbs">`;
  r.postures.forEach((p, i) => {
    const b = r.base && r.base.postures.find(x => x.id === p.id);
    const open = openPosture === p.id;
    const margin = p.complete == null ? `<span class="late">${pct(reach(p))} at most</span>`
      : `<span class="${p.complete > due + 1e-9 ? "late" : "ok"}">${p.complete > due + 1e-9 ? `${fmt(p.complete - due, 1)} d late` : `${fmt(due - p.complete, 1)} d to spare`}</span>`;
    const lost = p.cut_off.length ? ` · <span class="late">cut off: ${p.cut_off.map(x => esc(x.short)).join(", ")}</span>` : "";
    h += `<div class="so${open ? " open" : ""}" data-p="${esc(p.id)}">` +
      `<span class="d" style="color:${POSTURE_COLOUR[i]}">${p.complete == null ? "never" : dPlus(p.complete)}</span>` +
      `<span><span class="n">${esc(p.name)}</span><span class="s">${b ? `${turnName(base)}: ${b.complete == null ? "never" : dPlus(b.complete)}` : `${Object.keys(p.held).length} site${Object.keys(p.held).length === 1 ? "" : "s"}`}${lost}</span></span>` +
      `${margin}</div>`;
    if (open) h += stockDetail(p, b);
  });
  h += `</div>`;
  h += `<p class="tnote">Each posture holds the stock for this need, in illustrative shares; only where it sits differs. ` +
       `A site inside an area of denial is cut off. The sites in a posture share one aircraft fleet, split by tons; ships aren't shared yet. ` +
       `Destination: ${esc(byId[currentTo].name)}. The origin port isn't used on this tab.</p>`;
  el("plan").innerHTML = h;
  el("plan").querySelectorAll(".chg button").forEach(btn => btn.onclick = () => changeList[+btn.dataset.u].undo());
  el("plan").querySelectorAll(".so").forEach(d => d.onclick = () => {
    openPosture = openPosture === d.dataset.p ? null : d.dataset.p; renderStock(); drawStock();
  });
  el("detail").innerHTML = "";
}

function stockDetail(p, b) {
  let h = `<div class="sod"><div class="bars">` + stk.check_days.map(d =>
    `<div><span>By day ${d}</span><b>${pct(p.share[d])}</b>${b ? `<i>${turnName(base)}: ${pct(b.share[d])}</i>` : ""}` +
    `<div class="track"><div style="width:${pct(p.share[d])}"></div></div></div>`).join("") + `</div>`;
  if (p.classes.every(c => !c.draws.some(x => x.tons))) {            // nothing comes at all: say it once
    const why = [...new Set(p.classes.flatMap(c => c.cannot.map(x => x.short)))];
    return h + `<div class="tnote late">All ${fmt(p.classes.reduce((n, c) => n + c.unmet_st, 0))} short tons have nowhere to come from` +
      `${why.length ? `: ${why.map(esc).join(", ")} ${why.length === 1 ? "is" : "are"} cut off or unreachable` : ""}.</div></div>`;
  }
  h += `<table class="tb"><thead><tr><th>Class</th><th>From</th><th class="r">Short tons</th><th class="r">First</th><th class="r">All in</th><th>Way</th></tr></thead><tbody>`;
  for (const c of p.classes) {
    for (const x of c.draws.filter(x => x.tons)) {
      h += `<tr><td><b>${c.class}</b></td><td>${esc(x.short)}</td><td class="r">${fmt(x.tons)}</td>` +
        `<td class="r">${fmt(x.first, 1)}</td><td class="r${x.closure > due + 1e-9 ? " late" : ""}">${fmt(x.closure, 1)}</td><td>${MODE_TEXT[x.mode] || x.mode}</td></tr>`;
    }
    if (c.unmet_st) h += `<tr><td><b>${c.class}</b></td><td class="late" colspan="5">${fmt(c.unmet_st)} short tons with nowhere to come from` +
      `${c.cannot.length ? `: ${c.cannot.map(x => esc(x.short)).join(", ")} cut off or unreachable` : ""}</td></tr>`;
  }
  return h + `</tbody></table></div>`;
}

// The map on the Stock tab: each posture's sites, sized by share; a cut-off site crossed out.
function drawStock() {
  const g = el("stock"); g.innerHTML = "";
  if (appMode !== "cargo" || lens !== "stock" || !stk || !meta) return;
  const s = scale(), placed = {};
  stk.postures.forEach((p, i) => {
    if (openPosture && openPosture !== p.id) return;
    const cut = new Set(p.cut_off.map(x => x.site));
    for (const [sid, share] of Object.entries(p.held)) {
      const site = stockSite(sid);
      if (!site) continue;
      const [x, y] = projection([site.lon, site.lat]);
      const k = (placed[site.port] = (placed[site.port] || 0) + 1) - 1;    // sites sharing a port: rings outward
      const r = (6 + 7 * Math.sqrt(share) + k * 5) * s;
      g.appendChild(svgEl("circle", { cx: x, cy: y, r, fill: k ? "none" : POSTURE_COLOUR[i], "fill-opacity": .35,
        stroke: POSTURE_COLOUR[i], "stroke-width": 2.5, "vector-effect": "non-scaling-stroke" }));
      if (cut.has(sid)) g.appendChild(svgEl("path", { d: `M${x - r} ${y - r}L${x + r} ${y + r}M${x + r} ${y - r}L${x - r} ${y + r}`,
        stroke: "var(--deny)", "stroke-width": 3, "vector-effect": "non-scaling-stroke" }));
      const t = svgEl("text", { x: x + r + 4 * s, y: y + (4 + 13 * k) * s, class: "lbl", "font-size": 12 * s, "stroke-width": 3 * s });
      t.textContent = `${site.short}${share < 1 ? ` ${pct(share)}` : ""}${cut.has(sid) ? " (cut off)" : ""}`;
      g.appendChild(t);
    }
  });
}

function fitStock() {
  const pts = [];
  for (const p of stk.postures) for (const sid of Object.keys(p.held)) { const s = stockSite(sid); if (s) pts.push(projection([s.lon, s.lat])); }
  if (currentTo && byId[currentTo]) pts.push(projection([byId[currentTo].lon, byId[currentTo].lat]));
  if (pts.length < 2) return;
  const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
  const pad = 40, w = Math.max(...xs) - Math.min(...xs) + 2 * pad, hgt = Math.max(...ys) - Math.min(...ys) + 2 * pad;
  const aspect = W / H, vw = Math.max(w, hgt * aspect), vh = vw / aspect;
  setView({ x: (Math.min(...xs) + Math.max(...xs)) / 2 - vw / 2, y: (Math.min(...ys) + Math.max(...ys)) / 2 - vh / 2, w: vw, h: vh });
}

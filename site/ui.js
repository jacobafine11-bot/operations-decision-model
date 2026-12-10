/* ui.js: page helpers, a small SVG chart kit, and the section router. */
(function (G) {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmt = {
    pct: (x, d = 1) => (x == null || !isFinite(x) ? "n/a" : (x * 100).toFixed(d) + "%"),
    spct: (x, d = 1) => (x == null || !isFinite(x) ? "n/a" : (x >= 0 ? "+" : "") + (x * 100).toFixed(d) + "%"),
    money: (x) => (x == null || !isFinite(x) ? "n/a" : (x < 0 ? "-$" : "$") + Math.round(Math.abs(x)).toLocaleString("en-US")),
    n: (x, d = 2) => (x == null || !isFinite(x) ? (x === Infinity ? "unbounded" : "n/a") : Number(x).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d })),
    int: (x) => Math.round(x).toLocaleString("en-US"),
    p: (p) => (p == null ? "n/a" : p < 1e-4 ? p.toExponential(1).replace("e", "×10^") : p < 0.01 ? p.toFixed(4) : p.toFixed(3)),
    min: (h, d = 2) => (h === Infinity ? "unbounded" : (h * 60).toFixed(d) + " min"),
  };
  const chip = (ok, yes = "Pass", no = "Fail") => `<span class="chip ${ok ? "pass" : "fail"}">${ok ? yes : no}</span>`;
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const COL = { model: "var(--model)", sim: "var(--sim)", real: "var(--real)", ink: "var(--ink)", ink3: "var(--ink3)", tape: "var(--tape)", pass: "var(--pass)", fail: "var(--fail)" };
  const legend = (items) => `<div class="legend">${items.map(([n, c, dash]) => `<span class="role"><i style="background:${c};${dash ? "height:0;border-top:2px dashed " + c : ""}"></i>${esc(n)}</span>`).join("")}</div>`;
  function md(s) { // tiny markdown: bold, code, lists, tables, paragraphs
    const lines = String(s).split("\n"); let out = "", list = null, tbl = [];
    const inline = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`([^`]+)`/g, "<code>$1</code>");
    const flushT = () => { if (!tbl.length) return; const rows = tbl.filter((r) => !/^\|[\s:|-]+\|$/.test(r)).map((r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim()));
      out += `<div class="tablewrap"><table><thead><tr>${rows[0].map((c) => `<th>${inline(c)}</th>`).join("")}</tr></thead><tbody>${rows.slice(1).map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`; tbl = []; };
    const flushL = () => { if (list) { out += `</${list}>`; list = null; } };
    let para = [];
    const flushP = () => { if (para.length) { out += `<p>${inline(para.join(" "))}</p>`; para = []; } };
    for (const raw of lines) { const l = raw.trimEnd();
      if (l.startsWith("|")) { flushP(); flushL(); tbl.push(l); continue; } else flushT();
      let m;
      if ((m = l.match(/^\s*[-*] (.*)/))) { flushP(); if (list !== "ul") { flushL(); out += "<ul>"; list = "ul"; } out += `<li>${inline(m[1])}</li>`; continue; }
      if ((m = l.match(/^\s*\d+\. (.*)/))) { flushP(); if (list !== "ol") { flushL(); out += "<ol>"; list = "ol"; } out += `<li>${inline(m[1])}</li>`; continue; }
      if (/^\s+\S/.test(l) && list) { out = out.replace(/<\/li>$/, " " + inline(l.trim()) + "</li>"); continue; }
      if (!l.trim()) { flushP(); flushL(); continue; }
      flushL(); para.push(l.trim());
    }
    flushP(); flushL(); flushT(); return out;
  }
  function table(head, rows, opts = {}) {
    const al = opts.align || [];
    return `<div class="tablewrap"><table><thead><tr>${head.map((h, i) => `<th class="${al[i] === "r" ? "r" : ""}">${h}</th>`).join("")}</tr></thead><tbody>${rows.map((r, ri) => `<tr${opts.rowAttr ? " " + opts.rowAttr(ri) : ""}>${r.map((c, i) => `<td class="${al[i] === "r" ? "r" : ""}">${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
  }
  const explain = (shows, read, source) => `<div class="explain"><div><b>What it shows</b>${shows}</div><div><b>How to read it</b>${read}</div><div><b>Source</b>${source}</div></div>`;

  // ------------------------------------------------------------ chart kit
  function ticks(lo, hi, n = 5) { const span = hi - lo || 1, step0 = span / n, mag = Math.pow(10, Math.floor(Math.log10(step0)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= n) || 10 * mag;
    const out = []; for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9 * step; v += step) out.push(+v.toPrecision(12)); return out; }
  function frame(el, o) {
    const W = o.width || 760, H = o.height || 300, m = Object.assign({ t: 14, r: 18, b: 44, l: 58 }, o.margin || {});
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const xs = o.xlog ? (v) => m.l + (Math.log10(v) - Math.log10(o.x[0])) / (Math.log10(o.x[1]) - Math.log10(o.x[0])) * iw : (v) => m.l + (v - o.x[0]) / (o.x[1] - o.x[0]) * iw;
    const ys = o.ylog ? (v) => m.t + ih - (Math.log10(v) - Math.log10(o.y[0])) / (Math.log10(o.y[1]) - Math.log10(o.y[0])) * ih : (v) => m.t + ih - (v - o.y[0]) / (o.y[1] - o.y[0]) * ih;
    const xt = o.xticks || (o.xlog ? logTicks(o.x) : ticks(o.x[0], o.x[1], o.nx || 6)), yt = o.yticks || (o.ylog ? logTicks(o.y) : ticks(o.y[0], o.y[1], o.ny || 5));
    const xf = o.xf || ((v) => v), yf = o.yf || ((v) => v);
    let g = `<g class="grid">${yt.map((v) => `<line x1="${m.l}" x2="${m.l + iw}" y1="${ys(v)}" y2="${ys(v)}"/>`).join("")}</g>`;
    g += `<g class="axis"><path d="M${m.l},${m.t + ih}H${m.l + iw}" fill="none"/></g>`;
    g += yt.map((v) => `<text x="${m.l - 8}" y="${ys(v) + 4}" text-anchor="end">${yf(v)}</text>`).join("");
    g += (o.xcats ? "" : xt.map((v) => `<text x="${xs(v)}" y="${m.t + ih + 17}" text-anchor="middle">${xf(v)}</text>`).join(""));
    if (o.xl) g += `<text x="${m.l + iw / 2}" y="${H - 6}" text-anchor="middle">${esc(o.xl)}</text>`;
    if (o.yl) g += `<text transform="translate(13,${m.t + ih / 2}) rotate(-90)" text-anchor="middle">${esc(o.yl)}</text>`;
    return { W, H, m, iw, ih, xs, ys, g };
  }
  function logTicks([a, b]) { const out = []; for (let e = Math.floor(Math.log10(a)); e <= Math.ceil(Math.log10(b)); e++) [1, 2, 5].forEach((k) => { const v = k * 10 ** e; if (v >= a * 0.999 && v <= b * 1.001) out.push(v); }); return out; }
  function mount(el, f, body, hover) {
    el.classList.add("chart");
    el.innerHTML = `<svg viewBox="0 0 ${f.W} ${f.H}" role="img">${f.g}${body}<rect class="hit" x="${f.m.l}" y="${f.m.t}" width="${f.iw}" height="${f.ih}" fill="transparent"/></svg><div class="tip" hidden></div>`;
    if (!hover) return;
    const svg = el.querySelector("svg"), tip = el.querySelector(".tip"), hit = el.querySelector(".hit");
    const move = (ev) => { const r = svg.getBoundingClientRect(), sx = f.W / r.width, px = (ev.clientX - r.left) * sx, py = (ev.clientY - r.top) * sx;
      const res = hover(px, py); if (!res) { tip.hidden = true; return; } tip.hidden = false; tip.innerHTML = res.html;
      tip.style.left = (res.x / sx) + "px"; tip.style.top = (res.y / sx) + "px"; };
    hit.addEventListener("pointermove", move); hit.addEventListener("pointerleave", () => (tip.hidden = true));
  }
  // series: [{name,color,pts:[[x,y]],dash,width,band:[[x,lo,hi]],dots}]
  function line(el, o) {
    const all = o.series.flatMap((s) => [...(s.pts || []), ...(s.band || []).flatMap((b) => [[b[0], b[1]], [b[0], b[2]]])]).concat((o.hlines || []).map((h) => [null, h.y]));
    const xv = all.map((p) => p[0]).filter((v) => v != null), yv = all.map((p) => p[1]).filter((v) => isFinite(v));
    const x = o.x || [Math.min(...xv), Math.max(...xv)]; let y = o.y || [Math.min(0, ...yv), Math.max(...yv) * 1.08];
    const f = frame(el, { ...o, x, y });
    let b = "";
    for (const s of o.series) {
      if (s.band) b += `<path d="${s.band.map((p, i) => `${i ? "L" : "M"}${f.xs(p[0])},${f.ys(p[2])}`).join("")}${[...s.band].reverse().map((p) => `L${f.xs(p[0])},${f.ys(p[1])}`).join("")}Z" fill="${s.color}" fill-opacity="0.14" stroke="none"/>`;
      if (s.pts && s.pts.length && !s.dotsOnly) b += `<path d="${s.pts.map((p, i) => `${i ? "L" : "M"}${f.xs(p[0])},${f.ys(Math.max(y[0], Math.min(y[1], p[1])))}`).join("")}" fill="none" stroke="${s.color}" stroke-width="${s.width || 2}" ${s.dash ? 'stroke-dasharray="6 4"' : ""} stroke-linejoin="round"/>`;
      if (s.dots || s.dotsOnly) b += s.pts.map((p) => `<circle cx="${f.xs(p[0])}" cy="${f.ys(p[1])}" r="${s.r || 4}" fill="${s.color}" stroke="var(--panel)" stroke-width="2"/>`).join("");
    }
    for (const h of o.hlines || []) b += `<line x1="${f.m.l}" x2="${f.m.l + f.iw}" y1="${f.ys(h.y)}" y2="${f.ys(h.y)}" stroke="${h.color}" stroke-width="${h.width || 2}" ${h.dash ? 'stroke-dasharray="6 4"' : ""}/>` +
      (h.label ? `<text x="${f.m.l + f.iw - 4}" y="${f.ys(h.y) - 6}" text-anchor="end" style="fill:${h.color}">${esc(h.label)}</text>` : "");
    b += `<line class="xh" x1="0" x2="0" y1="${f.m.t}" y2="${f.m.t + f.ih}" stroke="var(--ink3)" stroke-dasharray="3 3" visibility="hidden"/>`;
    mount(el, f, b, (px) => {
      const svg = el.querySelector("svg"), xh = svg.querySelector(".xh");
      const xval = x[0] + (px - f.m.l) / f.iw * (x[1] - x[0]); const rows = [];
      let nearX = null;
      for (const s of o.series) { if (!s.pts || !s.pts.length || s.noTip) continue; let best = s.pts[0];
        for (const p of s.pts) if (Math.abs(p[0] - xval) < Math.abs(best[0] - xval)) best = p; nearX = best[0];
        rows.push(`<span style="color:${s.color === "var(--ink)" ? "inherit" : s.color}">■</span> ${esc(s.name)}: ${(o.tf || o.yf || ((v) => v))(best[1])}`); }
      if (nearX == null) return null; xh.setAttribute("x1", f.xs(nearX)); xh.setAttribute("x2", f.xs(nearX)); xh.setAttribute("visibility", "visible");
      return { x: f.xs(nearX), y: f.m.t + 10, html: `${(o.txf || o.xf || ((v) => v))(nearX)}<br>${rows.join("<br>")}` };
    });
    el.querySelector(".hit").addEventListener("pointerleave", () => el.querySelector(".xh").setAttribute("visibility", "hidden"));
  }
  // points: [{x,y,color,tip,r,hollow}], diag: draw y=x
  function scatter(el, o) {
    const xv = o.points.map((p) => p.x), yv = o.points.map((p) => p.y);
    const lo = Math.min(...xv, ...yv), hi = Math.max(...xv, ...yv);
    const x = o.x || (o.diag ? [o.xlog ? lo * 0.8 : 0, hi * 1.1] : [Math.min(...xv), Math.max(...xv)]), y = o.y || (o.diag ? x : [Math.min(0, ...yv), Math.max(...yv) * 1.1]);
    const f = frame(el, { ...o, x, y });
    let b = "";
    if (o.diag) b += `<line x1="${f.xs(x[0])}" y1="${f.ys(x[0])}" x2="${f.xs(Math.min(x[1], y[1]))}" y2="${f.ys(Math.min(x[1], y[1]))}" stroke="var(--ink3)" stroke-dasharray="4 4"/>`;
    for (const band of o.bands || []) b += `<path d="M${f.xs(x[0])},${f.ys(x[0] * band)}L${f.xs(x[1])},${f.ys(Math.min(x[1] * band, y[1]))}" stroke="var(--line)" stroke-dasharray="2 4" fill="none"/>`;
    for (const h of o.hlines || []) b += `<line x1="${f.m.l}" x2="${f.m.l + f.iw}" y1="${f.ys(h.y)}" y2="${f.ys(h.y)}" stroke="${h.color}" ${h.dash ? 'stroke-dasharray="5 4"' : ""}/>`;
    b += o.points.map((p) => `<circle cx="${f.xs(p.x)}" cy="${f.ys(p.y)}" r="${p.r || 4.5}" fill="${p.hollow ? "var(--panel)" : p.color}" stroke="${p.hollow ? p.color : "var(--panel)"}" stroke-width="${p.hollow ? 2 : 1.5}" fill-opacity="${p.hollow ? 1 : 0.85}"/>`).join("");
    mount(el, f, b, (px, py) => { let best = null, bd = 1e9;
      for (const p of o.points) { const d = Math.hypot(f.xs(p.x) - px, f.ys(p.y) - py); if (d < bd) { bd = d; best = p; } }
      return best && bd < 24 ? { x: f.xs(best.x), y: f.ys(best.y), html: best.tip } : null; });
  }
  // grouped bars: cats:[..], series:[{name,color,values}]
  function bars(el, o) {
    const n = o.cats.length, k = o.series.length, vals = o.series.flatMap((s) => s.values).filter(isFinite);
    const y = o.y || [Math.min(0, ...vals), Math.max(...vals) * 1.1];
    const f = frame(el, { ...o, x: [0, n], y, xcats: true, margin: Object.assign({ b: o.rot ? 92 : 44 }, o.margin || {}) });
    const bw = f.iw / n, gap = Math.min(10, bw * 0.2), inner = (bw - gap) / k; let b = "";
    o.cats.forEach((c, i) => {
      o.series.forEach((s, j) => { const v = s.values[i]; if (!isFinite(v)) return; const x0 = f.m.l + i * bw + gap / 2 + j * inner, y0 = f.ys(Math.max(0, v)), y1 = f.ys(Math.min(0, v));
        b += `<rect x="${x0 + 1}" y="${y0}" width="${Math.max(1, inner - 2)}" height="${Math.max(0.5, y1 - y0)}" rx="2" fill="${s.color}"/>`; });
      const cx = f.m.l + i * bw + bw / 2;
      b += o.rot ? `<text transform="translate(${cx},${f.m.t + f.ih + 10}) rotate(-38)" text-anchor="end">${esc(c)}</text>` : (n <= 12 || i % Math.ceil(n / 10) === 0 ? `<text x="${cx}" y="${f.m.t + f.ih + 17}" text-anchor="middle">${esc(c)}</text>` : "");
    });
    if (y[0] < 0) b += `<line x1="${f.m.l}" x2="${f.m.l + f.iw}" y1="${f.ys(0)}" y2="${f.ys(0)}" stroke="var(--ink3)"/>`;
    for (const h of o.hlines || []) b += `<line x1="${f.m.l}" x2="${f.m.l + f.iw}" y1="${f.ys(h.y)}" y2="${f.ys(h.y)}" stroke="${h.color}" stroke-dasharray="5 4"/>` + (h.label ? `<text x="${f.m.l + f.iw - 4}" y="${f.ys(h.y) - 5}" text-anchor="end" style="fill:${h.color}">${esc(h.label)}</text>` : "");
    mount(el, f, b, (px) => { const i = Math.floor((px - f.m.l) / bw); if (i < 0 || i >= n) return null;
      return { x: f.m.l + i * bw + bw / 2, y: f.m.t + 8, html: `${esc(o.cats[i])}<br>${o.series.map((s) => `<span style="color:${s.color}">■</span> ${esc(s.name)}: ${(o.tf || o.yf || ((v) => v))(s.values[i])}`).join("<br>")}` }; });
  }
  function hist(xs, nb, lo, hi) { lo = lo ?? Math.min(...xs); hi = hi ?? Math.max(...xs); const w = (hi - lo) / nb || 1, c = new Array(nb).fill(0);
    xs.forEach((x) => { const i = Math.min(nb - 1, Math.max(0, Math.floor((x - lo) / w))); c[i]++; }); return c.map((v, i) => ({ lo: lo + i * w, hi: lo + (i + 1) * w, n: v })); }
  function histChart(el, o) { // o.bins from hist(), o.curve [[x,y]] in counts
    const ymax = Math.max(...o.bins.map((b) => b.n), ...(o.curve || []).map((p) => p[1])) * 1.1;
    const f = frame(el, { ...o, x: [o.bins[0].lo, o.bins[o.bins.length - 1].hi], y: [0, ymax] }); let b = "";
    o.bins.forEach((bn) => { const x0 = f.xs(bn.lo), x1 = f.xs(bn.hi); b += `<rect x="${x0 + 1}" y="${f.ys(bn.n)}" width="${Math.max(1, x1 - x0 - 2)}" height="${f.ys(0) - f.ys(bn.n)}" rx="2" fill="${o.color}"/>`; });
    if (o.curve) b += `<path d="${o.curve.map((p, i) => `${i ? "L" : "M"}${f.xs(p[0])},${f.ys(p[1])}`).join("")}" fill="none" stroke="${o.curveColor || "var(--ink)"}" stroke-width="2" stroke-dasharray="6 4"/>`;
    for (const v of o.vlines || []) b += `<line x1="${f.xs(v.x)}" x2="${f.xs(v.x)}" y1="${f.m.t}" y2="${f.m.t + f.ih}" stroke="${v.color}" stroke-width="2" ${v.dash ? 'stroke-dasharray="5 4"' : ""}/>` + (v.label ? `<text x="${f.xs(v.x) + 5}" y="${f.m.t + 12}" style="fill:${v.color}">${esc(v.label)}</text>` : "");
    mount(el, f, b, (px) => { const bn = o.bins.find((q) => px >= f.xs(q.lo) && px < f.xs(q.hi)); return bn ? { x: f.xs((bn.lo + bn.hi) / 2), y: f.ys(bn.n), html: `${(o.xf || ((v) => v.toFixed(2)))(bn.lo)} to ${(o.xf || ((v) => v.toFixed(2)))(bn.hi)}: ${bn.n}` } : null; });
  }
  // range strip: items [{x(index or value), lo, mid, hi, color, tip}]
  function ranges(el, o) {
    const ys = o.items.flatMap((i) => [i.lo, i.hi, i.mid]).filter((v) => typeof v === "number" && isFinite(v) && v > 0);
    const y = o.y || [Math.min(...ys) * 0.9, Math.max(...ys) * 1.1];
    const f = frame(el, { ...o, x: o.x || [0, o.items.length], y }); let b = "";
    for (const h of o.hlines || []) b += `<line x1="${f.m.l}" x2="${f.m.l + f.iw}" y1="${f.ys(h.y)}" y2="${f.ys(h.y)}" stroke="${h.color}" stroke-width="${h.width || 1.5}" ${h.dash ? 'stroke-dasharray="5 4"' : ""}/>`;
    const num = (v, d) => (typeof v === "number" && isFinite(v) && v > 0 ? v : d);
    o.items.forEach((it, i) => { const xx = f.xs(it.x ?? i + 0.5), lo = Math.min(y[1], Math.max(y[0], num(it.lo, y[0]))), hi = Math.max(y[0], Math.min(y[1], num(it.hi, y[1])));
      b += `<line x1="${xx}" x2="${xx}" y1="${f.ys(lo)}" y2="${f.ys(hi)}" stroke="${it.color}" stroke-width="${o.w || 2}" stroke-opacity="0.75"/>` + `<circle cx="${xx}" cy="${f.ys(Math.min(y[1], Math.max(y[0], it.mid)))}" r="${o.r || 2.4}" fill="${it.color}"/>`; });
    mount(el, f, b, (px) => { let best = null, bd = 1e9; o.items.forEach((it, i) => { const d = Math.abs(f.xs(it.x ?? i + 0.5) - px); if (d < bd) { bd = d; best = { it, i }; } });
      return best && bd < 8 ? { x: f.xs(best.it.x ?? best.i + 0.5), y: f.ys(Math.min(y[1], Math.max(y[0], best.it.mid))), html: best.it.tip } : null; });
  }

  // ------------------------------------------------------------ router
  const VIEWS = [];
  const register = (v) => VIEWS.push(v);
  let DATA = null;
  async function typeset(el) {
    for (let i = 0; i < 80 && !(G.MathJax && G.MathJax.typesetPromise); i++) await new Promise((r) => setTimeout(r, 100));
    if (G.MathJax && G.MathJax.typesetPromise) { try { await G.MathJax.typesetPromise([el]); } catch (e) { console.warn(e); } }
  }
  function tabs(el, names, onPick, key) {
    const bar = document.createElement("div"); bar.className = "tabs"; bar.setAttribute("role", "tablist");
    let cur = 0; try { cur = Math.min(names.length - 1, +(localStorage.getItem("tab:" + key) || 0)); } catch (e) {}
    const pane = document.createElement("div");
    const show = (i) => { $$("button", bar).forEach((x, j) => x.setAttribute("aria-selected", String(j === i)));
      try { localStorage.setItem("tab:" + key, i); } catch (e) {}
      pane.innerHTML = ""; try { onPick(i, pane); } catch (e) { pane.innerHTML = `<div class="note">Error: ${esc(e.message)}</div>`; console.error(e); } typeset(pane); };
    names.forEach((n, i) => { const b = document.createElement("button"); b.type = "button"; b.textContent = n; b.setAttribute("role", "tab");
      b.onclick = () => show(i); bar.appendChild(b); });
    el.appendChild(bar); el.appendChild(pane); show(isFinite(cur) ? cur : 0); return pane;
  }
  function route() {
    const id = (location.hash || "#home").slice(1), v = VIEWS.find((x) => x.id === id) || VIEWS.find((x) => x.id === "home");
    $$(".rail a.nav").forEach((a) => a.setAttribute("aria-current", a.dataset.id === v.id ? "page" : "false"));
    $("#mnav").value = v.id;
    const main = $("#main"); main.innerHTML = `<div class="view" id="v-${v.id}"></div>`; const el = main.firstChild;
    try { v.render(el, DATA);
      const pm = (window.PAGEMAP || {})[v.id], hero = el.querySelector(".hero");
      if (pm && hero) hero.insertAdjacentHTML("afterend", `<div class="onpage"><div><b>What this page is for</b>${esc(pm.job)}</div><div><b>Math it uses</b>${esc(pm.math)}</div><div><b>What it outputs</b>${esc(pm.out)}</div>${pm.say ? `<div><b>What to say about it</b>${esc(pm.say)}</div>` : ""}</div>`);
    } catch (e) { el.innerHTML += `<div class="note">This section hit an error: ${esc(e.message)}</div>`; console.error(e); }
    el.insertAdjacentHTML("beforeend", `<div class="footer">Operations Decision Model · Jacob Fine · Mathematics Research with Ms. Badalian, Jericho High School · Results as of the last verification run (December 10, 2026). Every simulation on this site runs in your browser.</div>`);
    document.title = v.id === "home" ? "Operations Decision Model" : `${v.title} · Operations Decision Model`;
    window.scrollTo(0, 0); typeset(el);
  }
  async function boot() {
    const order = ["Start", "The research", "Independent Study 3", "Use the model", "How we know it works", "The record"];
    VIEWS.sort((a, b) => order.indexOf(a.group) - order.indexOf(b.group)); VIEWS.forEach((v, i) => (v.key = String(i).padStart(2, "0")));
    let groups = {}; VIEWS.forEach((v) => (groups[v.group] = groups[v.group] || []).push(v));
    $("#railnav").innerHTML = Object.entries(groups).map(([g, vs]) => `<div class="navgroup eyebrow">${esc(g)}</div>` + vs.map((v) => `<a class="nav" href="#${v.id}" data-id="${v.id}"><span class="k">${v.key}</span>${esc(v.title)}</a>`).join("")).join("");
    $("#mnav").innerHTML = Object.entries(groups).map(([g, vs]) => `<optgroup label="${esc(g)}">${vs.map((v) => `<option value="${v.id}">${v.key} ${esc(v.title)}</option>`).join("")}</optgroup>`).join("");
    $("#mnav").onchange = (e) => (location.hash = e.target.value);
    $("#themebtn").onclick = () => { const r = document.documentElement, dark = r.dataset.theme ? r.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
      r.dataset.theme = dark ? "light" : "dark"; try { localStorage.setItem("theme", r.dataset.theme); } catch (e) {} };
    try { const t = localStorage.getItem("theme"); if (t) document.documentElement.dataset.theme = t; } catch (e) {}
    try { DATA = await (await fetch("data.json")).json(); } catch (e) { $("#main").innerHTML = `<div class="view"><p>Could not load the results file. Reload the page to try again.</p></div>`; return; }
    G.addEventListener("hashchange", route); route();
  }
  G.UI = { $, $$, esc, fmt, chip, COL, legend, md, table, explain, line, scatter, bars, hist, histChart, ranges, register, tabs, typeset, boot, css, sleep: (ms) => new Promise((r) => setTimeout(r, ms)) };
})(window);

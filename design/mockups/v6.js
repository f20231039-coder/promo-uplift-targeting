// Shared charts and interactions for the v6 mockups. Real numbers come from data.js (window.NUDGE).
(function () {
  const D = window.NUDGE, NS = "http://www.w3.org/2000/svg";
  // chart colours: pages may override with CSS variables (--chart-*); defaults are the v6 coral palette
  const cs = getComputedStyle(document.documentElement), v = (n, d) => (cs.getPropertyValue(n).trim() || d);
  const C = { coral: v("--chart-accent", "#cf4529"), coralSoft: v("--chart-soft", "#ffc9b8"), plum: v("--chart-second", "#4b2a6b"),
    slate: v("--chart-muted", "#b3abbd"), ink: v("--chart-ink", "#241a33"), grid: v("--chart-grid", "#f3ebe6"), zero: v("--chart-zero", "#d9ccc5") };
  const fmtR = (v) => (v < 0 ? "−" : "+") + "₽" + Math.abs(Math.round(v)).toLocaleString("en");

  function tip(box) {
    const t = document.createElement("div"); t.className = "tip"; box.appendChild(t);
    return {
      show(x, y, html) { t.innerHTML = html; t.style.left = x + "px"; t.style.top = y + "px"; box.classList.add("on"); },
      hide() { box.classList.remove("on"); },
    };
  }
  const svgEl = (tag, attrs) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); return e; };

  // reveal-on-scroll for anything with .draw / .grow / .growx
  const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { threshold: 0.3 });
  const watch = (el) => io.observe(el);

  window.V6 = {
    profit(box, { height = 320 } = {}) {
      const W = 720, H = height, L = 56, R = 16, T = 16, B = H - 34, lo = -50000, hi = 70000;
      const x = (s) => L + s * (W - L - R), y = (v) => T + (hi - v) / (hi - lo) * (B - T);
      const s = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Incremental profit by share of customers messaged" });
      [-40000, -20000, 0, 20000, 40000, 60000].forEach((t) => {
        s.appendChild(svgEl("line", { x1: L, x2: W - R, y1: y(t), y2: y(t), stroke: t ? C.grid : C.zero }));
        const tx = svgEl("text", { x: L - 10, y: y(t) + 4, "text-anchor": "end" }); tx.textContent = (t ? (t > 0 ? "+" : "−") : "") + Math.abs(t / 1000) + "k"; s.appendChild(tx);
      });
      [0, .25, .5, .75, 1].forEach((t) => { const tx = svgEl("text", { x: x(t), y: H - 8, "text-anchor": "middle" }); tx.textContent = t * 100 + "%"; s.appendChild(tx); });
      const d = (a) => a.map((v, i) => `${i ? "L" : "M"}${x(D.shares[i]).toFixed(1)},${y(v).toFixed(1)}`).join("");
      s.appendChild(svgEl("path", { d: d(D.profit.uplift) + `L${x(1)},${y(0)}L${x(0)},${y(0)}Z`, fill: "url(#fadeC)", opacity: .9 }));
      const defs = svgEl("defs", {}); defs.innerHTML = `<linearGradient id="fadeC" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="${C.coral}" stop-opacity=".18"/><stop offset="1" stop-color="${C.coral}" stop-opacity="0"/></linearGradient>`; s.prepend(defs);
      [[D.profit.response, C.slate, 2.5], [D.profit.uplift, C.coral, 3.5]].forEach(([a, col, w]) => { const p = svgEl("path", { d: d(a), fill: "none", stroke: col, "stroke-width": w, "stroke-linejoin": "round", "stroke-linecap": "round", class: "line" }); s.appendChild(p); });
      const rx = x(.35), ry = y(D.recommended.profit);
      s.appendChild(svgEl("line", { x1: rx, x2: rx, y1: ry, y2: B, stroke: C.coral, "stroke-dasharray": "3 4" }));
      s.appendChild(svgEl("circle", { cx: rx, cy: ry, r: 7, fill: "#fff", stroke: C.coral, "stroke-width": 3 }));
      const lab = svgEl("text", { x: rx + 14, y: ry - 12, style: `font-weight:600;fill:${C.ink};font-size:13px` }); lab.textContent = "Recommended: top 35%"; s.appendChild(lab);
      const cross = svgEl("line", { y1: T, y2: B, stroke: C.ink, "stroke-opacity": .25, visibility: "hidden" }); s.appendChild(cross);
      const dotU = svgEl("circle", { r: 5, fill: C.coral, visibility: "hidden" }), dotR = svgEl("circle", { r: 5, fill: C.slate, visibility: "hidden" }); s.append(dotU, dotR);
      box.appendChild(s); const tt = tip(box);
      s.addEventListener("pointermove", (e) => {
        const r = s.getBoundingClientRect(), px = (e.clientX - r.left) / r.width * W;
        const i = Math.max(0, Math.min(20, Math.round((px - L) / (W - L - R) * 20))), sx = x(D.shares[i]);
        cross.setAttribute("x1", sx); cross.setAttribute("x2", sx); cross.setAttribute("visibility", "visible");
        dotU.setAttribute("cx", sx); dotU.setAttribute("cy", y(D.profit.uplift[i])); dotR.setAttribute("cx", sx); dotR.setAttribute("cy", y(D.profit.response[i]));
        dotU.setAttribute("visibility", "visible"); dotR.setAttribute("visibility", "visible");
        tt.show(sx / W * r.width, Math.min(y(D.profit.uplift[i]), y(D.profit.response[i])) / H * r.height,
          `Message top <b>${Math.round(D.shares[i] * 100)}%</b><br><span style="color:#ffb59f">Uplift model ${fmtR(D.profit.uplift[i])}</span><br>Likely-buyer list ${fmtR(D.profit.response[i])}`);
      });
      s.addEventListener("pointerleave", () => { tt.hide(); [cross, dotU, dotR].forEach((n) => n.setAttribute("visibility", "hidden")); });
      s.querySelectorAll("path.line").forEach((p) => p.style.setProperty("--len", p.getTotalLength()));
      box.classList.add("draw"); watch(box);
    },

    deciles(box) {
      const W = 720, H = 280, L = 40, T = 20, B = 244, max = 12, n = 10, gap = 10, bw = (W - L - gap * n) / n;
      const y = (v) => B - v / max * (B - T);
      const s = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Observed uplift by predicted-uplift decile" });
      [0, 4, 8, 12].forEach((t) => { s.appendChild(svgEl("line", { x1: L, x2: W, y1: y(t), y2: y(t), stroke: t ? C.grid : C.zero })); const tx = svgEl("text", { x: L - 8, y: y(t) + 4, "text-anchor": "end" }); tx.textContent = t + " pp"; s.appendChild(tx); });
      const tt = tip(box);
      D.deciles.forEach((v, i) => {
        const bx = L + gap / 2 + i * (bw + gap), top = i === 0;
        const r = svgEl("rect", { x: bx, y: y(v), width: bw, height: B - y(v), rx: 6, fill: top ? C.coral : C.coralSoft, class: "bar" });
        r.style.transitionDelay = i * 50 + "ms"; s.appendChild(r);
        s.appendChild(svgEl("line", { x1: bx + 6, x2: bx + bw - 6, y1: y(D.predicted[i]), y2: y(D.predicted[i]), stroke: C.plum, "stroke-width": 2.5, "stroke-linecap": "round" }));
        const lx = svgEl("text", { x: bx + bw / 2, y: H - 14, "text-anchor": "middle" }); lx.textContent = i === 0 ? "Top 10%" : `${i * 10 + 10}%`; s.appendChild(lx);
        if (top) { const vt = svgEl("text", { x: bx + bw / 2, y: y(v) - 10, "text-anchor": "middle", style: `font-weight:700;fill:${C.ink};font-size:14px` }); vt.textContent = "+" + v.toFixed(1) + " pp"; s.appendChild(vt); }
        const hit = svgEl("rect", { x: bx - gap / 2, y: T, width: bw + gap, height: B - T, fill: "transparent" }); s.appendChild(hit);
        hit.addEventListener("pointerenter", () => { const rr = s.getBoundingClientRect(); tt.show((bx + bw / 2) / W * rr.width, y(Math.max(v, D.predicted[i])) / H * rr.height, `<b>${i === 0 ? "Top 10%" : `Group ${i + 1} of 10`}</b><br>Observed lift +${v.toFixed(2)} pp<br>Model predicted +${D.predicted[i].toFixed(2)} pp`); });
        hit.addEventListener("pointerleave", () => tt.hide());
      });
      box.appendChild(s); box.classList.add("grow"); watch(box);
    },

    segments(box) {
      const W = 720, rowH = 44, L = 210, R = 70, max = 8, H = D.segments.length * rowH + 30, x = (v) => L + v / max * (W - L - R);
      const s = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Lift by customer segment with 95% intervals" });
      [0, 2, 4, 6, 8].forEach((t) => { s.appendChild(svgEl("line", { x1: x(t), x2: x(t), y1: 0, y2: H - 24, stroke: t ? C.grid : C.zero })); const tx = svgEl("text", { x: x(t), y: H - 6, "text-anchor": "middle" }); tx.textContent = t + " pp"; s.appendChild(tx); });
      const avg = svgEl("line", { x1: x(3.32), x2: x(3.32), y1: 0, y2: H - 24, stroke: C.plum, "stroke-dasharray": "4 4" }); s.appendChild(avg);
      D.segments.forEach((g, i) => {
        const cy = i * rowH + rowH / 2, hot = g.lift > 3.32;
        const nm = svgEl("text", { x: 0, y: cy + 5, style: `font-size:14px;fill:${C.ink}` }); nm.textContent = g.name; s.appendChild(nm);
        s.appendChild(svgEl("line", { x1: x(g.lo), x2: x(g.hi), y1: cy, y2: cy, stroke: hot ? C.coralSoft : "#ddd4e3", "stroke-width": 8, "stroke-linecap": "round" }));
        s.appendChild(svgEl("circle", { cx: x(g.lift), cy, r: 7, fill: hot ? C.coral : C.slate }));
        const v = svgEl("text", { x: W - 4, y: cy + 5, "text-anchor": "end", style: `font-weight:600;fill:${C.ink};font-size:14px` }); v.textContent = "+" + g.lift.toFixed(1) + " pp"; s.appendChild(v);
      });
      const al = svgEl("text", { x: x(3.32) + 6, y: 12, style: `fill:${C.plum};font-size:12px` }); al.textContent = "average +3.3"; s.appendChild(al);
      box.appendChild(s);
    },

    countUp(root = document) {
      root.querySelectorAll("[data-count]").forEach((el) => {
        const target = parseFloat(el.dataset.count), dec = (el.dataset.count.split(".")[1] || "").length, pre = el.dataset.pre || "", suf = el.dataset.suf || "";
        if (matchMedia("(prefers-reduced-motion: reduce)").matches) { el.textContent = pre + target.toLocaleString("en", { minimumFractionDigits: dec }) + suf; return; }
        const t0 = performance.now(), dur = 1100;
        const step = (t) => { const k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 4); el.textContent = pre + (target * e).toLocaleString("en", { minimumFractionDigits: dec, maximumFractionDigits: dec }) + suf; if (k < 1) requestAnimationFrame(step); };
        requestAnimationFrame(step);
      });
    },

    matrix(box) {
      const order = ["persuadable", "sure_thing", "sleeping_dog", "lost_cause"], by = Object.fromEntries(D.quadrants.map((q) => [q.key, q]));
      box.innerHTML = order.map((k) => { const q = by[k], go = k === "persuadable";
        return `<div class="cell ${go ? "go" : ""}"><div><div class="pct">${Math.round(q.share)}%</div><h3>${q.name}</h3><p>${q.note}</p></div><span class="act">${go ? "✓ " : ""}${q.action}</span></div>`; }).join("");
    },

    // sample answers (real numbers from the warehouse); the live app runs the agent instead
    answers: {
      quadrant: { q: D.ask.q, text: D.ask.answer, cols: ["quadrant", "customers"], rows: [["sure_thing", 16797], ["persuadable", 11608], ["lost_cause", 10029], ["sleeping_dog", 1575]], sql: D.ask.sql, ms: "2.4 s" },
      age: { q: "How much did the SMS lift purchases in each age band?", text: "The lift grows with age: from +1.4 pp for under-25s to +5.9 pp for customers 65 and over.", cols: ["age_band", "lift_pp"],
        rows: [["<25", 1.39], ["25-34", 1.58], ["35-44", 3.06], ["45-54", 3.38], ["55-64", 4.01], ["65+", 5.9]],
        sql: "select age_band,\n  round(100 * (avg(target) filter (where treatment_flg = 1)\n    - avg(target) filter (where treatment_flg = 0)), 2) as lift_pp\nfrom experiment_units\nwhere age_band <> 'unknown'\ngroup by age_band\norder by age_band\nlimit 1000", ms: "2.9 s" },
      work: { q: "Did the SMS work?", text: "Yes. 63.7% of customers who got the SMS bought something, against 60.3% of those who didn't: +3.32 percentage points.", cols: ["group", "purchase_rate"],
        rows: [["got SMS", 63.7], ["no SMS", 60.3]],
        sql: "select case treatment_flg when 1 then 'got SMS' else 'no SMS' end as \"group\",\n  round(100 * avg(target), 1) as purchase_rate\nfrom experiment_units\ngroup by 1\norder by 1\nlimit 1000", ms: "2.1 s" },
    },

    ask(root) {
      const A = this.answers, inp = root.querySelector("input"), out = root.querySelector(".answer");
      const kw = /\b(select|from|where|group by|order by|limit|case|when|then|else|end|as|and|round|avg|filter|count)\b/gi;
      const render = (a) => {
        inp.value = a.q;
        const max = Math.max(...a.rows.map((r) => r[1]));
        out.querySelector(".text").textContent = a.text;
        out.querySelector("table").innerHTML = `<tr><th>${a.cols[0]}</th><th></th><th>${a.cols[1]}</th></tr>` + a.rows.map((r) => `<tr><td>${r[0]}</td><td class="barcell"><span style="width:${r[1] / max * 100}%"></span></td><td>${r[1].toLocaleString("en")}</td></tr>`).join("");
        out.querySelector("pre").innerHTML = a.sql.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c])).replace(kw, (m) => `<span class="k">${m}</span>`);
        out.querySelector(".ms").textContent = a.ms;
      };
      root.querySelectorAll("[data-answer]").forEach((b) => b.addEventListener("click", () => render(A[b.dataset.answer])));
      render(A.quadrant);
    },
  };
})();

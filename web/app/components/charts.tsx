"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { deciles, fmtRub, predicted, profit, recommended, readout, segments, shares } from "../data";

const C = {
  accent: "var(--accent)", soft: "var(--soft)", muted: "var(--muted)", ink: "var(--ink)",
  grid: "var(--grid)", zero: "var(--zero)", second: "var(--second)",
};

/** Adds class "in" once the element scrolls into view (drives the draw/grow CSS transitions). */
function useReveal<T extends Element>() {
  const ref = useRef<T>(null);
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setShown(true); io.disconnect(); } }, { threshold: 0.3 });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return [ref, shown] as const;
}

function Tip({ x, y, children }: { x: number; y: number; children: ReactNode }) {
  // keep the tooltip inside the chart: anchor its edge instead of its centre near the sides
  const shift = x > 78 ? "-100%" : x < 22 ? "0%" : "-50%";
  return <div className="tip" style={{ left: `${x}%`, top: `${y}%`, transform: `translate(${shift}, calc(-100% - 12px))` }}>{children}</div>;
}

export function ProfitChart({ height = 340 }: { height?: number }) {
  const W = 720, H = height, L = 56, R = 16, T = 16, B = H - 34, lo = -50000, hi = 70000;
  const x = (s: number) => L + s * (W - L - R);
  const y = (v: number) => T + ((hi - v) / (hi - lo)) * (B - T);
  const path = (a: number[]) => a.map((v, i) => `${i ? "L" : "M"}${x(shares[i]).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const [ref, shown] = useReveal<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const lines = useRef<(SVGPathElement | null)[]>([]);
  useEffect(() => { lines.current.forEach((p) => p?.style.setProperty("--len", String(p.getTotalLength()))); }, []);
  const rx = x(recommended.share), ry = y(recommended.profit);

  function move(e: React.PointerEvent<SVGSVGElement>) {
    const r = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * W;
    setHover(Math.max(0, Math.min(20, Math.round(((px - L) / (W - L - R)) * 20))));
  }

  return (
    <div ref={ref} className={`chart draw ${shown ? "in" : ""}`}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Incremental profit by share of customers messaged: the uplift model peaks around the top 10–35%, the likely-buyer list loses money until about 55%." onPointerMove={move} onPointerLeave={() => setHover(null)}>
        <defs>
          <linearGradient id="fade" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor="var(--accent)" stopOpacity=".18" />
            <stop offset="1" stopColor="var(--accent)" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[-40000, -20000, 0, 20000, 40000, 60000].map((t) => (
          <g key={t}>
            <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} stroke={t ? C.grid : C.zero} />
            <text x={L - 10} y={y(t) + 4} textAnchor="end">{t ? (t > 0 ? "+" : "−") + Math.abs(t / 1000) + "k" : "0"}</text>
          </g>
        ))}
        {[0, 0.25, 0.5, 0.75, 1].map((t) => <text key={t} x={x(t)} y={H - 8} textAnchor="middle">{t * 100}%</text>)}
        <path d={path(profit.uplift) + `L${x(1)},${y(0)}L${x(0)},${y(0)}Z`} fill="url(#fade)" />
        {([[profit.response, C.muted, 2.5], [profit.uplift, C.accent, 3.5]] as const).map(([a, col, w], i) => (
          <path key={i} ref={(el) => { lines.current[i] = el; }} className="line" d={path([...a])} fill="none" stroke={col} strokeWidth={w} strokeLinejoin="round" strokeLinecap="round" />
        ))}
        <line x1={rx} x2={rx} y1={ry} y2={B} stroke={C.accent} strokeDasharray="3 4" />
        <circle cx={rx} cy={ry} r={7} fill="#fff" stroke={C.accent} strokeWidth={3} />
        <text x={rx + 14} y={ry - 12} style={{ fontWeight: 600, fill: "var(--ink)", fontSize: 13 }}>Recommended: top 35%</text>
        {hover !== null && (
          <g>
            <line x1={x(shares[hover])} x2={x(shares[hover])} y1={T} y2={B} stroke={C.ink} strokeOpacity={0.25} />
            <circle cx={x(shares[hover])} cy={y(profit.uplift[hover])} r={5} fill={C.accent} />
            <circle cx={x(shares[hover])} cy={y(profit.response[hover])} r={5} fill={C.muted} />
          </g>
        )}
      </svg>
      {hover !== null && (
        <Tip x={(x(shares[hover]) / W) * 100} y={(Math.min(y(profit.uplift[hover]), y(profit.response[hover])) / H) * 100}>
          Message top <b>{Math.round(shares[hover] * 100)}%</b><br />
          <span className="hi">Uplift model {fmtRub(profit.uplift[hover])}</span><br />
          Likely-buyer list {fmtRub(profit.response[hover])}
        </Tip>
      )}
    </div>
  );
}

export function DecileChart() {
  const W = 720, H = 280, L = 40, T = 20, B = 244, max = 12, n = 10, gap = 10, bw = (W - L - gap * n) / n;
  const y = (v: number) => B - (v / max) * (B - T);
  const [ref, shown] = useReveal<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  return (
    <div ref={ref} className={`chart grow ${shown ? "in" : ""}`}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Observed uplift by predicted-uplift decile: +10.4 pp in the top 10%, 1 to 4 pp elsewhere.">
        {[0, 4, 8, 12].map((t) => (
          <g key={t}>
            <line x1={L} x2={W} y1={y(t)} y2={y(t)} stroke={t ? C.grid : C.zero} />
            <text x={L - 8} y={y(t) + 4} textAnchor="end">{t} pp</text>
          </g>
        ))}
        {deciles.map((v, i) => {
          const bx = L + gap / 2 + i * (bw + gap), top = i === 0;
          return (
            <g key={i} onPointerEnter={() => setHover(i)} onPointerLeave={() => setHover(null)}>
              <rect className="bar" x={bx} y={y(v)} width={bw} height={B - y(v)} rx={6} fill={top ? C.accent : C.soft} style={{ transitionDelay: `${i * 50}ms` }} />
              <line x1={bx + 6} x2={bx + bw - 6} y1={y(predicted[i])} y2={y(predicted[i])} stroke={C.second} strokeWidth={2.5} strokeLinecap="round" />
              <text x={bx + bw / 2} y={H - 14} textAnchor="middle">{top ? "Top 10%" : `${i * 10 + 10}%`}</text>
              {top && <text x={bx + bw / 2} y={y(v) - 10} textAnchor="middle" style={{ fontWeight: 700, fill: "var(--ink)", fontSize: 14 }}>+{v.toFixed(1)} pp</text>}
              <rect x={bx - gap / 2} y={T} width={bw + gap} height={B - T} fill="transparent" />
            </g>
          );
        })}
      </svg>
      {hover !== null && (
        <Tip x={((L + gap / 2 + hover * (bw + gap) + bw / 2) / W) * 100} y={(y(Math.max(deciles[hover], predicted[hover])) / H) * 100}>
          <b>{hover === 0 ? "Top 10%" : `Group ${hover + 1} of 10`}</b><br />
          Observed lift +{deciles[hover].toFixed(2)} pp<br />
          Model predicted +{predicted[hover].toFixed(2)} pp
        </Tip>
      )}
    </div>
  );
}

export function SegmentChart() {
  const W = 720, rowH = 44, L = 210, R = 70, max = 8, H = segments.length * rowH + 30;
  const x = (v: number) => L + (v / max) * (W - L - R);
  const avg = readout.liftPp;
  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Lift by customer segment with 95% intervals, against the +3.3 pp average.">
        {[0, 2, 4, 6, 8].map((t) => (
          <g key={t}>
            <line x1={x(t)} x2={x(t)} y1={0} y2={H - 24} stroke={t ? C.grid : C.zero} />
            <text x={x(t)} y={H - 6} textAnchor="middle">{t} pp</text>
          </g>
        ))}
        <line x1={x(avg)} x2={x(avg)} y1={0} y2={H - 24} stroke={C.second} strokeDasharray="4 4" />
        <text x={x(avg) + 6} y={12} style={{ fill: "var(--second)", fontSize: 12 }}>average +3.3</text>
        {segments.map((g, i) => {
          const cy = i * rowH + rowH / 2, hot = g.lift > avg;
          return (
            <g key={g.name}>
              <text x={0} y={cy + 5} style={{ fontSize: 14, fill: "var(--ink)" }}>{g.name}</text>
              <line x1={x(g.lo)} x2={x(g.hi)} y1={cy} y2={cy} stroke={hot ? C.soft : C.grid} strokeWidth={8} strokeLinecap="round" />
              <circle cx={x(g.lift)} cy={cy} r={7} fill={hot ? C.accent : C.muted} />
              <text x={W - 4} y={cy + 5} textAnchor="end" style={{ fontWeight: 600, fill: "var(--ink)", fontSize: 14 }}>+{g.lift.toFixed(1)} pp</text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

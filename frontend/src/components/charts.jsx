// Dependency-free SVG charts (no chart library to install).
import { useEffect, useRef, useState } from "react";
import { bandPath, formatNumber, linePath, makeTicks, truncate } from "./chartMath.js";

export const COLORS = {
  indigo: "#4f46e5",
  green: "#059669",
  amber: "#d97706",
  red: "#dc2626",
  slate: "#64748b",
  ink: "#0f172a",
};

function useWidth(initial = 640) {
  const ref = useRef(null);
  const [width, setWidth] = useState(initial);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return undefined;
    const ro = new ResizeObserver((entries) => {
      setWidth(Math.max(300, Math.floor(entries[0].contentRect.width)));
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, width];
}

function Legend({ items }) {
  return (
    <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
      {items.map((it) => (
        <li key={it.label} className="flex items-center gap-1.5">
          <svg width="18" height="10" aria-hidden="true">
            {it.kind === "line" ? (
              <line x1="0" x2="18" y1="5" y2="5" stroke={it.color} strokeWidth="2.5" strokeDasharray={it.dashed ? "5 3" : undefined} />
            ) : it.kind === "band" ? (
              <rect x="0" y="1" width="18" height="8" fill={it.color} opacity="0.2" />
            ) : it.kind === "marker" ? (
              <line x1="0" x2="18" y1="5" y2="5" stroke={it.color} strokeWidth="2.5" />
            ) : (
              <rect x="0" y="1" width="12" height="8" rx="2" fill={it.color} />
            )}
          </svg>
          {it.label}
        </li>
      ))}
    </ul>
  );
}

/**
 * Grouped vertical bars.
 *  series:   [{ key, label, color }]
 *  colorBy:  optional (row) => color, for single-series charts (e.g. colour by status)
 *  markerKey: optional key drawn as a short dark tick on each bar (e.g. minimum stock)
 */
export function BarChart({ data, labelKey, series, colorBy, markerKey, markerLabel, legend, height = 280, empty = "No data to show." }) {
  const [ref, width] = useWidth();
  if (!data.length) return <p className="py-8 text-center text-sm text-slate-500">{empty}</p>;

  const m = { top: 12, right: 12, bottom: 70, left: 44 };
  const innerW = width - m.left - m.right;
  const innerH = height - m.top - m.bottom;
  const values = data.flatMap((d) => [...series.map((s) => d[s.key] ?? 0), markerKey ? d[markerKey] ?? 0 : 0]);
  const { max, ticks } = makeTicks(0, Math.max(...values, 1));
  const y = (v) => m.top + innerH - (v / max) * innerH;
  const band = innerW / data.length;
  const groupW = Math.min(band * 0.78, 44 * series.length);
  const barW = groupW / series.length;
  const labelStep = Math.max(1, Math.ceil(data.length / Math.max(1, Math.floor(innerW / 34))));

  return (
    <div ref={ref} className="w-full">
      <svg width={width} height={height} role="img" aria-label="Bar chart">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={m.left} x2={width - m.right} y1={y(t)} y2={y(t)} stroke="#e2e8f0" />
            <text x={m.left - 6} y={y(t) + 4} textAnchor="end" fontSize="11" fill="#64748b">
              {formatNumber(t)}
            </text>
          </g>
        ))}
        {data.map((d, i) => {
          const cx = m.left + band * i + band / 2;
          const x0 = cx - groupW / 2;
          return (
            <g key={i}>
              {series.map((s, j) => {
                const v = d[s.key] ?? 0;
                const fill = colorBy && series.length === 1 ? colorBy(d) : s.color;
                return (
                  <rect key={s.key} x={x0 + j * barW + 1} y={y(v)} width={Math.max(barW - 2, 1)} height={Math.max(y(0) - y(v), 0)} fill={fill} rx="2">
                    <title>{`${d[labelKey]} - ${s.label}: ${formatNumber(v)}`}</title>
                  </rect>
                );
              })}
              {markerKey && (
                <line x1={x0 - 3} x2={x0 + groupW + 3} y1={y(d[markerKey] ?? 0)} y2={y(d[markerKey] ?? 0)} stroke={COLORS.ink} strokeWidth="2.5">
                  <title>{`${d[labelKey]} - ${markerLabel}: ${formatNumber(d[markerKey] ?? 0)}`}</title>
                </line>
              )}
              {i % labelStep === 0 && (
                <text transform={`translate(${cx},${m.top + innerH + 14}) rotate(-35)`} textAnchor="end" fontSize="11" fill="#475569">
                  {truncate(d[labelKey], 16)}
                </text>
              )}
            </g>
          );
        })}
        <line x1={m.left} x2={width - m.right} y1={y(0)} y2={y(0)} stroke="#94a3b8" />
      </svg>
      <Legend
        items={[
          ...(legend ?? series.map((s) => ({ label: s.label, color: s.color }))),
          ...(markerKey ? [{ label: markerLabel, color: COLORS.ink, kind: "marker" }] : []),
        ]}
      />
    </div>
  );
}

/**
 * Line chart over categorical x values (rows[i].label).
 *  series: [{ key, label, color, dashed }]   null values leave a gap
 *  band:   { lowerKey, upperKey, label }     shaded range
 *  hLines: [{ value, label, color }]         horizontal reference lines (e.g. minimum stock)
 */
export function LineChart({ rows, series, band, hLines = [], height = 260, empty = "No data to show." }) {
  const [ref, width] = useWidth();
  if (!rows.length) return <p className="py-8 text-center text-sm text-slate-500">{empty}</p>;

  const m = { top: 16, right: 30, bottom: 34, left: 48 };
  const innerW = width - m.left - m.right;
  const innerH = height - m.top - m.bottom;
  const vals = [];
  rows.forEach((r) => {
    series.forEach((s) => r[s.key] != null && vals.push(r[s.key]));
    if (band) [band.lowerKey, band.upperKey].forEach((k) => r[k] != null && vals.push(r[k]));
  });
  hLines.forEach((h) => vals.push(h.value));
  const { min, max, ticks } = makeTicks(Math.min(...vals, 0), Math.max(...vals, 1));
  const n = rows.length;
  const xAt = (i) => (n === 1 ? m.left + innerW / 2 : m.left + (i * innerW) / (n - 1));
  const y = (v) => m.top + innerH - ((v - min) / (max - min)) * innerH;
  const labelStep = Math.max(1, Math.ceil(n / Math.max(1, Math.floor(innerW / 62))));

  const bandIdx = band ? rows.map((r, i) => i).filter((i) => rows[i][band.lowerKey] != null && rows[i][band.upperKey] != null) : [];
  const bandD = band ? bandPath(bandIdx, xAt, (i) => y(rows[i][band.upperKey]), (i) => y(rows[i][band.lowerKey])) : "";

  return (
    <div ref={ref} className="w-full">
      <svg width={width} height={height} role="img" aria-label="Line chart">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={m.left} x2={width - m.right} y1={y(t)} y2={y(t)} stroke={t === 0 ? "#94a3b8" : "#e2e8f0"} />
            <text x={m.left - 6} y={y(t) + 4} textAnchor="end" fontSize="11" fill="#64748b">
              {formatNumber(t)}
            </text>
          </g>
        ))}
        {bandD && <path d={bandD} fill={series[series.length - 1].color} opacity="0.15" />}
        {hLines.map((h) => (
          <g key={h.label}>
            <line x1={m.left} x2={width - m.right} y1={y(h.value)} y2={y(h.value)} stroke={h.color} strokeDasharray="5 4" strokeWidth="1.5" />
            <text x={width - m.right} y={y(h.value) - 4} textAnchor="end" fontSize="11" fill={h.color}>
              {h.label}
            </text>
          </g>
        ))}
        {series.map((s) => (
          <g key={s.key}>
            <path
              d={linePath(rows.map((r, i) => (r[s.key] == null ? null : { x: xAt(i), y: y(r[s.key]) })))}
              fill="none"
              stroke={s.color}
              strokeWidth="2.5"
              strokeDasharray={s.dashed ? "6 4" : undefined}
              strokeLinejoin="round"
            />
            {rows.map(
              (r, i) =>
                r[s.key] != null && (
                  <circle key={i} cx={xAt(i)} cy={y(r[s.key])} r="3" fill={s.color}>
                    <title>{`${r.label} - ${s.label}: ${formatNumber(r[s.key])}`}</title>
                  </circle>
                )
            )}
          </g>
        ))}
        {rows.map(
          (r, i) =>
            i % labelStep === 0 && (
              <text key={i} x={xAt(i)} y={height - 12} textAnchor="middle" fontSize="11" fill="#475569">
                {r.label}
              </text>
            )
        )}
      </svg>
      <Legend
        items={[
          ...series.map((s) => ({ label: s.label, color: s.color, kind: "line", dashed: s.dashed })),
          ...(bandD ? [{ label: band.label, color: series[series.length - 1].color, kind: "band" }] : []),
          ...hLines.map((h) => ({ label: h.label, color: h.color, kind: "line", dashed: true })),
        ]}
      />
    </div>
  );
}

/** Donut with the total in the middle and a legend that also shows counts (not colour alone). */
export function DonutChart({ data, centerLabel = "total", size = 190 }) {
  const total = data.reduce((a, d) => a + d.value, 0);
  const r = 70;
  const c = 2 * Math.PI * r;
  let offset = 0;
  return (
    <div className="flex flex-wrap items-center justify-center gap-6">
      <svg width={size} height={size} viewBox="0 0 190 190" role="img" aria-label="Donut chart">
        <circle cx="95" cy="95" r={r} fill="none" stroke="#e2e8f0" strokeWidth="26" />
        {total > 0 &&
          data
            .filter((d) => d.value > 0)
            .map((d) => {
              const len = (d.value / total) * c;
              const el = (
                <circle
                  key={d.label}
                  cx="95"
                  cy="95"
                  r={r}
                  fill="none"
                  stroke={d.color}
                  strokeWidth="26"
                  strokeDasharray={`${len} ${c - len}`}
                  strokeDashoffset={-offset}
                  transform="rotate(-90 95 95)"
                >
                  <title>{`${d.label}: ${d.value}`}</title>
                </circle>
              );
              offset += len;
              return el;
            })}
        <text x="95" y="96" textAnchor="middle" fontSize="30" fontWeight="700" fill={COLORS.ink}>
          {total}
        </text>
        <text x="95" y="116" textAnchor="middle" fontSize="11" fill="#64748b">
          {centerLabel}
        </text>
      </svg>
      <ul className="space-y-1.5 text-sm">
        {data.map((d) => (
          <li key={d.label} className="flex items-center gap-2">
            <span className="inline-block h-3 w-3 rounded-sm" style={{ background: d.color }} />
            <span className="w-24 text-slate-600">{d.label}</span>
            <span className="font-semibold">{d.value}</span>
            <span className="text-xs text-slate-400">{total ? `${Math.round((d.value / total) * 100)}%` : ""}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

// Pure helpers for the SVG charts (no React), so they can be tested on their own.

export function niceStep(raw) {
  if (!(raw > 0)) return 1;
  const exp = Math.pow(10, Math.floor(Math.log10(raw)));
  const f = raw / exp;
  const nice = f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10;
  return nice * exp;
}

// Axis range and tick values that always include zero.
export function makeTicks(minValue, maxValue, target = 4) {
  let lo = Math.min(0, minValue);
  let hi = Math.max(0, maxValue);
  if (hi === lo) hi = lo + 1;
  const step = niceStep((hi - lo) / target);
  lo = Math.floor(lo / step) * step;
  hi = Math.ceil(hi / step) * step;
  const ticks = [];
  for (let v = lo; v <= hi + step / 2; v += step) ticks.push(Math.round(v * 1e6) / 1e6);
  return { min: lo, max: hi, ticks };
}

// SVG path through points; a null point breaks the line (used for gaps).
export function linePath(points) {
  let d = "";
  let pen = false;
  for (const p of points) {
    if (!p) {
      pen = false;
      continue;
    }
    d += `${pen ? "L" : "M"}${p.x.toFixed(1)},${p.y.toFixed(1)}`;
    pen = true;
  }
  return d;
}

// Filled band between an upper and lower series over the indexes where both exist.
export function bandPath(indexes, xAt, yUpper, yLower) {
  if (!indexes.length) return "";
  const top = indexes.map((i) => `${xAt(i).toFixed(1)},${yUpper(i).toFixed(1)}`);
  const bottom = [...indexes].reverse().map((i) => `${xAt(i).toFixed(1)},${yLower(i).toFixed(1)}`);
  return `M${top.join("L")}L${bottom.join("L")}Z`;
}

export function truncate(text, max) {
  const s = String(text ?? "");
  return s.length > max ? `${s.slice(0, max - 1)}…` : s;
}

export function formatNumber(v) {
  if (v == null || Number.isNaN(v)) return "–";
  return Number.isInteger(v) ? String(v) : v.toFixed(1);
}

// "2026-11-03" -> "03 Nov"
export function shortDate(iso) {
  if (!iso) return "";
  const d = new Date(`${String(iso).slice(0, 10)}T00:00:00`);
  return d.toLocaleDateString("en-GB", { day: "2-digit", month: "short" });
}

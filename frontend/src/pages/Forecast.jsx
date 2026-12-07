import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { COLORS, LineChart } from "../components/charts.jsx";
import { shortDate } from "../components/chartMath.js";
import { Card, Message, Table } from "../components/ui.jsx";

const RISK = {
  critical: { label: "Critical", cls: "bg-red-100 text-red-800" },
  high: { label: "High", cls: "bg-orange-100 text-orange-800" },
  medium: { label: "Medium", cls: "bg-amber-100 text-amber-800" },
  low: { label: "Low", cls: "bg-emerald-100 text-emerald-800" },
  unknown: { label: "Unknown", cls: "bg-slate-200 text-slate-700" },
};

function RiskBadge({ level }) {
  const r = RISK[level] ?? RISK.unknown;
  return <span className={`rounded px-2 py-0.5 text-xs font-semibold ${r.cls}`}>{r.label}</span>;
}

const days = (v) => (v == null ? "–" : v === 0 ? "now" : `${v} d`);

function ProductDetail({ productId }) {
  const [data, setData] = useState(null);
  const [aiBriefing, setAiBriefing] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    setData(null);
    setAiBriefing(null);
    setError("");
    api(`/forecast/products/${productId}?horizon=8`)
      .then(setData)
      .catch((e) => setError(e.message));

    api(`/forecast/products/${productId}/ai-briefing`)
      .then(setAiBriefing)
      .catch(() => {});
  }, [productId]);

  if (error) return <Message error={error} />;
  if (!data) return <p className="text-sm text-slate-500">Loading…</p>;

  const f = data.forecast;
  const ok = f.status === "ok";

  // Actual weekly demand (solid) followed by forecast (dashed). The last actual point is repeated
  // in the forecast series so the two lines join up.
  const demandRows = [
    ...data.history.map((h, i) => ({
      label: shortDate(h.week_start),
      actual: h.units,
      forecast: i === data.history.length - 1 ? h.units : null,
    })),
    ...f.periods.map((p) => ({ label: shortDate(p.period_start), forecast: p.units, lower: p.lower, upper: p.upper })),
  ];
  const stockRows = [{ label: "Today", stock: data.on_hand }, ...data.projection.map((p) => ({ label: shortDate(p.date), stock: p.projected_stock }))];
  const lines = [{ value: data.min_stock, label: `Minimum stock (${data.min_stock})`, color: COLORS.amber }].filter((l) => l.value > 0);
  const best = f.metrics.find((m) => m.method === f.method);

  return (
    <div className="space-y-6">
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <h3 className="text-lg font-semibold">
            {data.product.name} <span className="text-sm font-normal text-slate-500">({data.product.sku})</span>
          </h3>
          <RiskBadge level={data.risk.level} />
        </div>
        <ul className="mt-2 list-disc pl-5 text-sm text-slate-700">
          {data.risk.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
        <p className="mt-2 text-sm text-slate-600">
          On hand <strong>{data.on_hand}</strong> · minimum <strong>{data.min_stock}</strong> · target <strong>{data.target_stock}</strong>
          {ok && (
            <>
              {" "}
              · below minimum in <strong>{days(data.days_to_min)}</strong>
              {data.projected_min_date && ` (~${shortDate(data.projected_min_date)})`} · out of stock in{" "}
              <strong>{days(data.days_to_zero)}</strong>
              {data.projected_stockout_date && ` (~${shortDate(data.projected_stockout_date)})`}
            </>
          )}
        </p>
      </div>

      {!ok ? (
        <Message error={f.note} />
      ) : (
        <div className="grid gap-6 xl:grid-cols-2">
          <div>
            <h4 className="mb-1 font-medium">Weekly demand: actual vs forecast (estimate)</h4>
            <p className="mb-2 text-xs text-slate-500">
              Solid = actual deliveries per week ({f.history_weeks} weeks). Dashed = <strong>estimate</strong> for the next {f.horizon_weeks} weeks
              using <strong>{f.method_label}</strong>. Shaded band = ± backtest error.
            </p>
            <LineChart
              rows={demandRows}
              series={[
                { key: "actual", label: "Actual demand", color: COLORS.indigo },
                { key: "forecast", label: "Forecast (estimate)", color: COLORS.indigo, dashed: true },
              ]}
              band={{ lowerKey: "lower", upperKey: "upper", label: "± backtest error" }}
            />
          </div>
          <div>
            <h4 className="mb-1 font-medium">Projected stock (estimate)</h4>
            <p className="mb-2 text-xs text-slate-500">
              On-hand stock minus forecast demand, assuming no incoming purchase receipts. Below zero means demand that could not be met.
            </p>
            <LineChart rows={stockRows} series={[{ key: "stock", label: "Projected stock", color: COLORS.green, dashed: true }]} hLines={lines} />
          </div>
        </div>
      )}

      {ok && (
        <div>
          <h4 className="mb-1 font-medium">How the forecast method was chosen</h4>
          <p className="mb-2 text-xs text-slate-500">
            Each method predicted the last {best?.test_weeks} held-out weeks using only earlier data. Lowest error wins. Last updated{" "}
            {new Date(data.generated_at).toLocaleString()}.
          </p>
          <Table
            rows={f.metrics.map((m) => ({ ...m, id: m.method }))}
            columns={[
              { key: "label", label: "Method" },
              { key: "mae", label: "MAE (units/week)" },
              { key: "wape", label: "WAPE", render: (m) => (m.wape == null ? "–" : `${(m.wape * 100).toFixed(1)}%`) },
              { key: "chosen", label: "", render: (m) => (m.method === f.method ? <strong className="text-emerald-700">Used</strong> : "") },
            ]}
          />
        </div>
      )}

      {/* AI Executive Briefing & Predictive Stock Strategy */}
      <div className="rounded-xl border border-indigo-200 bg-gradient-to-br from-indigo-50/70 via-white to-purple-50/40 p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-indigo-100 pb-3">
          <div className="flex items-center gap-2">
            <span className="text-xl">🤖</span>
            <h4 className="font-bold text-slate-900">AI Executive Briefing &amp; Predictive Sourcing Strategy</h4>
          </div>
          <span className="rounded-full bg-indigo-100 px-3 py-0.5 text-xs font-semibold text-indigo-800">
            ⚡ {aiBriefing?.provider || "SmartERP AI Copilot"}
          </span>
        </div>

        {aiBriefing ? (
          <div className="mt-4 space-y-3.5 text-sm">
            <div className="rounded-lg bg-white p-3.5 border border-indigo-100 shadow-2xs">
              <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">Executive Briefing</span>
              <p className="mt-1 font-semibold text-slate-800 leading-snug">{aiBriefing.headline}</p>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-lg border border-slate-200 bg-white p-3">
                <span className="text-xs font-bold text-slate-700">📊 Demand Dynamics &amp; Trend</span>
                <p className="mt-1 text-xs text-slate-600 leading-relaxed">{aiBriefing.demand_analysis}</p>
              </div>
              <div className="rounded-lg border border-slate-200 bg-white p-3">
                <span className="text-xs font-bold text-slate-700">⏳ Depletion &amp; Lead-Time Timeline</span>
                <p className="mt-1 text-xs text-slate-600 leading-relaxed">{aiBriefing.depletion_timeline}</p>
              </div>
            </div>

            <div className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-3.5 text-xs text-emerald-950">
              <span className="font-bold text-emerald-900">🛒 Recommended Procurement &amp; Sourcing Plan:</span>
              <p className="mt-1 leading-relaxed">{aiBriefing.procurement_advice}</p>
            </div>

            <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs text-slate-500">
              <span className="font-semibold text-slate-600">🛡️ Uncertainty &amp; Guardrails:</span>{" "}
              {aiBriefing.risk_mitigation}
            </div>
          </div>
        ) : (
          <p className="mt-3 text-xs text-slate-400">Loading AI Briefing…</p>
        )}
      </div>

      <div className="rounded-md border border-slate-200 bg-slate-50 p-4 text-sm">
        <h4 className="mb-1 font-medium">Reorder suggestion</h4>
        <p>{data.reorder.explanation}</p>
        <p className="mt-2">
          Suggested quantity: <strong>{data.reorder.recommended ? data.reorder.suggested_quantity : "none needed yet"}</strong>
          {data.reorder.basis === "forecast" && <span className="text-slate-500"> (simple dashboard rule would say {data.reorder.simple_rule_quantity})</span>}
        </p>
        <p className="mt-2 text-xs text-slate-500">
          This is advice only. No RFQ or purchase order is created automatically; the purchase module is not built yet.
        </p>
      </div>

      <details className="text-sm text-slate-600">
        <summary className="cursor-pointer font-medium text-slate-700">Assumptions and limitations</summary>
        <ul className="mt-2 list-disc space-y-1 pl-5">
          {data.assumptions.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>
      </details>
    </div>
  );
}

export default function Forecast() {
  const [risk, setRisk] = useState(null);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/forecast/risk")
      .then((r) => {
        setRisk(r);
        if (r.items.length) setSelected(r.items[0].product_id);
      })
      .catch((e) => setError(e.message));
  }, []);

  return (
    <>
      <h1 className="text-2xl font-bold">Forecast &amp; stockout risk</h1>
      <p className="text-sm text-slate-600">
        Demand forecasts are <strong>estimates</strong> based on past deliveries, not guarantees. Every number below shows how it was calculated.
      </p>
      <Message error={error} />

      {risk && (
        <Card title="Products by risk (most urgent first)">
          <p className="mb-3 text-xs text-slate-500">
            Supplier lead time used: <strong>{risk.lead_time_days} days</strong> (longest among active suppliers
            {risk.suppliers.length ? `: ${risk.suppliers.map((s) => `${s.name} ${s.lead_time_days}d`).join(", ")}` : "; no suppliers yet, default used"}
            ).
          </p>
          <Table
            empty="No products yet."
            rows={risk.items.map((i) => ({ ...i, id: i.product_id }))}
            columns={[
              { key: "name", label: "Product", render: (i) => `${i.name} (${i.sku})` },
              { key: "risk_level", label: "Risk", render: (i) => <RiskBadge level={i.risk_level} /> },
              { key: "on_hand", label: "On hand / min", render: (i) => `${i.on_hand} / ${i.min_stock}` },
              { key: "days_to_min", label: "Below min in", render: (i) => days(i.days_to_min) },
              { key: "days_to_zero", label: "Zero in", render: (i) => days(i.days_to_zero) },
              { key: "forecast_next_4_weeks", label: "Next 4 wks (est.)", render: (i) => i.forecast_next_4_weeks ?? "no forecast" },
              {
                key: "reorder_quantity",
                label: "Suggested order",
                render: (i) => (i.reorder_recommended ? i.reorder_quantity : "–"),
              },
              {
                key: "view",
                label: "",
                render: (i) => (
                  <button
                    onClick={() => setSelected(i.product_id)}
                    className={`text-sm ${selected === i.product_id ? "font-semibold text-slate-900" : "text-indigo-600 hover:underline"}`}
                  >
                    {selected === i.product_id ? "Viewing" : "Details"}
                  </button>
                ),
              },
            ]}
          />
        </Card>
      )}

      {selected && (
        <Card title="Product details">
          <ProductDetail productId={selected} />
        </Card>
      )}
    </>
  );
}

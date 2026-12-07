import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { BarChart, COLORS, DonutChart } from "../components/charts.jsx";
import { shortDate } from "../components/chartMath.js";
import { Card, Field, KpiCard, Message, Table, inputClass } from "../components/ui.jsx";

const STATUS = {
  healthy: { label: "Healthy", color: COLORS.green },
  low: { label: "Low stock", color: COLORS.amber },
  out_of_stock: { label: "Out of stock", color: COLORS.red },
};

export default function Dashboard() {
  const [overview, setOverview] = useState(null);
  const [lowStock, setLowStock] = useState([]);
  const [summary, setSummary] = useState(null);
  const [trend, setTrend] = useState(null);
  const [category, setCategory] = useState("");
  const [days, setDays] = useState(90);
  const [bucket, setBucket] = useState("week");
  const [error, setError] = useState("");

  // Daily buckets are only offered for up to 90 days; longer ranges are always weekly.
  const effectiveBucket = days > 90 ? "week" : bucket;

  useEffect(() => {
    Promise.all([api("/analytics/overview"), api("/inventory/low-stock")])
      .then(([o, l]) => {
        setOverview(o);
        setLowStock(l);
      })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    api(`/analytics/stock-summary${category ? `?category=${encodeURIComponent(category)}` : ""}`)
      .then(setSummary)
      .catch((e) => setError(e.message));
  }, [category]);

  useEffect(() => {
    api(`/analytics/movement-trends?days=${days}&bucket=${effectiveBucket}`)
      .then(setTrend)
      .catch((e) => setError(e.message));
  }, [days, effectiveBucket]);

  const products = summary?.products ?? [];
  const byStock = [...products].sort((a, b) => b.on_hand - a.on_hand).slice(0, 15);
  const flagged = products.filter((p) => p.status !== "healthy");
  const trendRows = (trend?.series ?? []).map((s) => ({ ...s, label: shortDate(s.period) }));
  const counts = summary?.status_counts ?? { healthy: 0, low: 0, out_of_stock: 0 };

  return (
    <>
      <h1 className="text-2xl font-bold">Dashboard</h1>
      <Message error={error} />

      {overview && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <KpiCard label="Customers" value={overview.customers} />
          <KpiCard label="Suppliers" value={overview.suppliers} />
          <KpiCard label="Products" value={overview.products} />
          <KpiCard label="Units in stock" value={overview.total_units_in_stock} tone="green" />
          <KpiCard label="Low-stock products" value={overview.low_stock_count} tone={overview.low_stock_count ? "red" : "slate"} />
          <KpiCard label="Stock movements" value={overview.stock_movements} />
        </div>
      )}

      <div className="flex flex-wrap items-end gap-4 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
        <div className="w-48">
          <Field label="Category (stock charts)">
            <select className={inputClass} value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="">All categories</option>
              {(summary?.categories ?? []).map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <div className="w-40">
          <Field label="Movement range">
            <select className={inputClass} value={days} onChange={(e) => setDays(Number(e.target.value))}>
              <option value={30}>Last 30 days</option>
              <option value={90}>Last 90 days</option>
              <option value={180}>Last 180 days</option>
            </select>
          </Field>
        </div>
        <div className="w-36">
          <Field label="Group by">
            <select className={inputClass} value={effectiveBucket} disabled={days > 90} onChange={(e) => setBucket(e.target.value)}>
              <option value="week">Week</option>
              <option value="day">Day</option>
            </select>
          </Field>
        </div>
        {days > 90 && <p className="pb-2 text-xs text-slate-500">Ranges over 90 days are grouped by week.</p>}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Stock by product">
          <p className="mb-2 text-xs text-slate-500">
            Units on hand, from the stock ledger. Bar colour shows status; the dark tick marks each product&apos;s minimum stock.
            {products.length > 15 && " Showing the 15 products with the most stock."}
          </p>
          <BarChart
            data={byStock}
            labelKey="name"
            series={[{ key: "on_hand", label: "On hand", color: COLORS.indigo }]}
            colorBy={(d) => STATUS[d.status].color}
            markerKey="min_stock"
            markerLabel="Minimum stock"
            legend={Object.values(STATUS).map((s) => ({ label: s.label, color: s.color }))}
            empty="No products yet."
          />
        </Card>

        <Card title="Inventory status">
          <p className="mb-2 text-xs text-slate-500">
            Healthy = at or above minimum. Low = below minimum. Out of stock = zero or less.
          </p>
          <DonutChart
            centerLabel="products"
            data={Object.entries(STATUS).map(([key, s]) => ({ label: s.label, value: counts[key], color: s.color }))}
          />
        </Card>

        <Card title="Products below minimum stock">
          <p className="mb-2 text-xs text-slate-500">On hand compared with minimum and target stock for products that need restocking.</p>
          <BarChart
            data={flagged}
            labelKey="name"
            series={[
              { key: "on_hand", label: "On hand", color: COLORS.red },
              { key: "min_stock", label: "Minimum", color: COLORS.amber },
              { key: "target_stock", label: "Target", color: COLORS.green },
            ]}
            empty="No products are below their minimum stock."
          />
        </Card>

        <Card title="Stock movement trend">
          <p className="mb-2 text-xs text-slate-500">
            Units received and delivered per {effectiveBucket}. Built from the same ledger as the Inventory page.
          </p>
          <BarChart
            data={trendRows}
            labelKey="label"
            series={[
              { key: "receipts", label: "Received", color: COLORS.green },
              { key: "deliveries", label: "Delivered", color: COLORS.indigo },
            ]}
            empty="No stock movements in this range."
          />
          {trend && (
            <p className="mt-2 text-sm text-slate-600">
              {shortDate(trend.from)} – {shortDate(trend.to)}: received <strong>{trend.totals.receipts}</strong>, delivered{" "}
              <strong>{trend.totals.deliveries}</strong>, net adjustments <strong>{trend.totals.adjustments}</strong>.
            </p>
          )}
        </Card>
      </div>

      <Card title="Low-stock alerts">
        <Table
          empty="No products are below their minimum stock."
          rows={lowStock.map((i) => ({ ...i, id: i.product_id }))}
          columns={[
            { key: "sku", label: "SKU" },
            { key: "name", label: "Product" },
            { key: "on_hand", label: "On hand" },
            { key: "min_stock", label: "Minimum" },
            { key: "target_stock", label: "Target" },
            { key: "suggested_quantity", label: "Suggested order qty" },
          ]}
        />
      </Card>
    </>
  );
}

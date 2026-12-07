import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { Button, Card, Field, Message, Table, inputClass } from "../components/ui.jsx";

export default function Inventory() {
  const [products, setProducts] = useState([]);
  const [warehouses, setWarehouses] = useState([]);
  const [movements, setMovements] = useState([]);
  const [form, setForm] = useState({ product_id: "", warehouse_id: "", movement_type: "receipt", quantity: 1, reference: "" });
  const [whName, setWhName] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = () =>
    Promise.all([api("/products"), api("/inventory/warehouses"), api("/inventory/movements")])
      .then(([p, w, m]) => {
        setProducts(p);
        setWarehouses(w);
        setMovements(m);
      })
      .catch((e) => setError(e.message));

  useEffect(() => {
    load();
  }, []);

  async function submit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      await api("/inventory/movements", {
        method: "POST",
        body: {
          product_id: Number(form.product_id),
          warehouse_id: Number(form.warehouse_id),
          movement_type: form.movement_type,
          quantity: Number(form.quantity),
          reference: form.reference || null,
        },
      });
      setSuccess("Stock movement recorded.");
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function addWarehouse(e) {
    e.preventDefault();
    setError("");
    try {
      await api("/inventory/warehouses", { method: "POST", body: { name: whName } });
      setWhName("");
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  const pname = (id) => products.find((p) => p.id === id)?.name ?? `#${id}`;
  const wname = (id) => warehouses.find((w) => w.id === id)?.name ?? `#${id}`;
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  return (
    <>
      <h1 className="text-2xl font-bold">Inventory</h1>
      <Message error={error} success={success} />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <Card title="Record stock movement">
            <form onSubmit={submit} className="grid gap-4 md:grid-cols-2">
              <Field label="Product">
                <select className={inputClass} value={form.product_id} onChange={set("product_id")} required>
                  <option value="">Select…</option>
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.sku} — {p.name} (on hand: {p.on_hand})
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Warehouse">
                <select className={inputClass} value={form.warehouse_id} onChange={set("warehouse_id")} required>
                  <option value="">Select…</option>
                  {warehouses.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Type">
                <select className={inputClass} value={form.movement_type} onChange={set("movement_type")}>
                  <option value="receipt">Receipt (stock in)</option>
                  <option value="delivery">Delivery (stock out)</option>
                  <option value="adjustment">Adjustment (+/−)</option>
                </select>
              </Field>
              <Field label={form.movement_type === "adjustment" ? "Quantity (negative to reduce)" : "Quantity"}>
                <input className={inputClass} type="number" value={form.quantity} onChange={set("quantity")} required />
              </Field>
              <Field label="Reference (optional)">
                <input className={inputClass} value={form.reference} onChange={set("reference")} placeholder="e.g. PO-0001" />
              </Field>
              <div className="flex items-end">
                <Button type="submit">Record movement</Button>
              </div>
            </form>
          </Card>
        </div>
        <Card title="Warehouses">
          <ul className="mb-4 space-y-1 text-sm">
            {warehouses.map((w) => (
              <li key={w.id}>{w.name}</li>
            ))}
            {!warehouses.length && <li className="text-slate-500">Create a warehouse to start.</li>}
          </ul>
          <form onSubmit={addWarehouse} className="flex gap-2">
            <input className={inputClass} placeholder="New warehouse name" value={whName} onChange={(e) => setWhName(e.target.value)} required />
            <Button type="submit" variant="ghost">
              Add
            </Button>
          </form>
        </Card>
      </div>

      <Card title="Recent stock movements">
        <Table
          rows={movements}
          columns={[
            { key: "created_at", label: "When", render: (r) => (r.created_at ? new Date(r.created_at).toLocaleString() : "") },
            { key: "product_id", label: "Product", render: (r) => pname(r.product_id) },
            { key: "warehouse_id", label: "Warehouse", render: (r) => wname(r.warehouse_id) },
            { key: "movement_type", label: "Type" },
            {
              key: "quantity",
              label: "Qty",
              render: (r) => <span className={r.quantity < 0 ? "text-red-600" : "text-emerald-600"}>{r.quantity > 0 ? `+${r.quantity}` : r.quantity}</span>,
            },
            { key: "reference", label: "Reference" },
          ]}
        />
      </Card>
    </>
  );
}

import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { Button, Card, Field, Message, Table, inputClass } from "../components/ui.jsx";

const empty = { sku: "", name: "", category: "", unit: "pcs", cost_price: 0, sale_price: 0, min_stock: 0, target_stock: 0 };

export default function Products() {
  const [rows, setRows] = useState([]);
  const [q, setQ] = useState("");
  const [form, setForm] = useState(empty);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = (search = q) =>
    api(`/products${search ? `?q=${encodeURIComponent(search)}` : ""}`)
      .then(setRows)
      .catch((e) => setError(e.message));

  useEffect(() => {
    load("");
  }, []);

  async function submit(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      await api("/products", {
        method: "POST",
        body: {
          ...form,
          category: form.category || null,
          cost_price: Number(form.cost_price),
          sale_price: Number(form.sale_price),
          min_stock: Number(form.min_stock),
          target_stock: Number(form.target_stock),
        },
      });
      setForm(empty);
      setSuccess("Product saved.");
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function remove(id) {
    if (!confirm("Deactivate this product?")) return;
    try {
      await api(`/products/${id}`, { method: "DELETE" });
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  return (
    <>
      <h1 className="text-2xl font-bold">Products</h1>
      <Message error={error} success={success} />
      <Card title="New product">
        <form onSubmit={submit} className="grid gap-4 md:grid-cols-4">
          <Field label="SKU *">
            <input className={inputClass} value={form.sku} onChange={set("sku")} required />
          </Field>
          <div className="md:col-span-2">
            <Field label="Name *">
              <input className={inputClass} value={form.name} onChange={set("name")} required />
            </Field>
          </div>
          <Field label="Category">
            <input className={inputClass} value={form.category} onChange={set("category")} />
          </Field>
          <Field label="Cost price">
            <input className={inputClass} type="number" min="0" step="0.01" value={form.cost_price} onChange={set("cost_price")} />
          </Field>
          <Field label="Sale price">
            <input className={inputClass} type="number" min="0" step="0.01" value={form.sale_price} onChange={set("sale_price")} />
          </Field>
          <Field label="Minimum stock">
            <input className={inputClass} type="number" min="0" value={form.min_stock} onChange={set("min_stock")} />
          </Field>
          <Field label="Target stock">
            <input className={inputClass} type="number" min="0" value={form.target_stock} onChange={set("target_stock")} />
          </Field>
          <div className="md:col-span-4">
            <Button type="submit">Save product</Button>
          </div>
        </form>
      </Card>
      <Card
        title="All products"
        actions={
          <input
            className={`${inputClass} w-64`}
            placeholder="Search SKU, name, category…"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              load(e.target.value);
            }}
          />
        }
      >
        <Table
          rows={rows}
          columns={[
            { key: "sku", label: "SKU" },
            { key: "name", label: "Name" },
            { key: "category", label: "Category" },
            { key: "sale_price", label: "Sale price" },
            {
              key: "on_hand",
              label: "On hand",
              render: (r) => (
                <span className={r.min_stock > 0 && r.on_hand < r.min_stock ? "font-semibold text-red-600" : ""}>
                  {r.on_hand}
                </span>
              ),
            },
            { key: "min_stock", label: "Min" },
            {
              key: "actions",
              label: "",
              render: (r) => (
                <Button variant="danger" onClick={() => remove(r.id)}>
                  Deactivate
                </Button>
              ),
            },
          ]}
        />
      </Card>
    </>
  );
}

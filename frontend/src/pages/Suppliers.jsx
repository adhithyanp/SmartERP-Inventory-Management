import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { Button, Card, Field, Message, Table, inputClass } from "../components/ui.jsx";

const emptySupplier = { name: "", email: "", phone: "", address: "", lead_time_days: 7 };

export default function Suppliers() {
  const [activeTab, setActiveTab] = useState("fulfillment"); // "fulfillment" | "big_companies" | "directory"

  // Data states
  const [suppliers, setSuppliers] = useState([]);
  const [orders, setOrders] = useState([]);
  const [pos, setPos] = useState([]);
  const [warehouses, setWarehouses] = useState([]);
  const [products, setProducts] = useState([]);

  // Shipment Dialog Modal State
  const [shippingOrder, setShippingOrder] = useState(null);
  const [selectedWarehouseId, setSelectedWarehouseId] = useState("");

  // Big Company B2B Order Form State
  const [b2bSupplierId, setB2bSupplierId] = useState("");
  const [b2bWarehouseId, setB2bWarehouseId] = useState("");
  const [b2bItems, setB2bItems] = useState([{ product_id: "", quantity: 50, unit_cost: "" }]);
  const [b2bDeliveryDate, setB2bDeliveryDate] = useState("");
  const [b2bNotes, setB2bNotes] = useState("");

  // Supplier directory form
  const [form, setForm] = useState(emptySupplier);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadData = () => {
    Promise.all([
      api("/suppliers"),
      api("/orders"),
      api("/procurement/orders"),
      api("/inventory/warehouses"),
      api("/products"),
    ])
      .then(([supps, ords, purchaseOrders, whs, prods]) => {
        setSuppliers(supps);
        setOrders(ords);
        setPos(purchaseOrders);
        setWarehouses(whs);
        setProducts(prods);

        if (whs.length > 0) {
          setSelectedWarehouseId(whs[0].id);
          setB2bWarehouseId(whs[0].id);
        }
        if (supps.length > 0) {
          setB2bSupplierId(supps[0].id);
        }
        if (prods.length > 0 && b2bItems[0].product_id === "") {
          setB2bItems([{ product_id: prods[0].id, quantity: 50, unit_cost: prods[0].cost_price }]);
        }
      })
      .catch((e) => setError(e.message));
  };

  useEffect(() => {
    loadData();
  }, []);

  // --- ACTIONS FOR CUSTOMER ORDERS (FULFILLMENT) ---

  // 1. Check Payment & Confirm Order
  async function handleConfirmPayment(orderId) {
    setError("");
    setSuccess("");
    try {
      await api(`/orders/${orderId}/confirm-payment`, {
        method: "POST",
        body: { payment_status: "PAID", notes: "Payment verified by supplier." },
      });
      setSuccess("Payment confirmed! Warehouse inventory has been notified to ship the products.");
      loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  // 2. Notify Inventory to Ship Products & Reduce Stock
  async function handleShipOrder(e) {
    e.preventDefault();
    if (!shippingOrder) return;
    if (!selectedWarehouseId) {
      setError("Please select a warehouse to dispatch items from.");
      return;
    }

    setError("");
    setSuccess("");
    try {
      await api(`/orders/${shippingOrder.id}/ship`, {
        method: "POST",
        body: { warehouse_id: Number(selectedWarehouseId) },
      });
      setSuccess(
        `Order #${shippingOrder.order_number} has been shipped! Inventory on-hand stock reduced automatically.`
      );
      setShippingOrder(null);
      loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  // --- ACTIONS FOR B2B BIG COMPANY PURCHASING ---

  function addB2bItem() {
    if (products.length === 0) return;
    setB2bItems([
      ...b2bItems,
      { product_id: products[0].id, quantity: 20, unit_cost: products[0].cost_price },
    ]);
  }

  function removeB2bItem(idx) {
    setB2bItems(b2bItems.filter((_, i) => i !== idx));
  }

  function updateB2bItem(idx, field, value) {
    const updated = [...b2bItems];
    updated[idx][field] = value;
    if (field === "product_id") {
      const prod = products.find((p) => String(p.id) === String(value));
      if (prod) updated[idx].unit_cost = prod.cost_price;
    }
    setB2bItems(updated);
  }

  async function handleCreateB2bOrder(e) {
    e.preventDefault();
    if (b2bItems.length === 0) {
      setError("Please add at least one item to order from big company.");
      return;
    }

    setError("");
    setSuccess("");
    try {
      const payload = {
        supplier_id: Number(b2bSupplierId),
        warehouse_id: Number(b2bWarehouseId),
        items: b2bItems.map((i) => ({
          product_id: Number(i.product_id),
          quantity: Number(i.quantity),
          unit_cost: Number(i.unit_cost),
        })),
        expected_delivery_date: b2bDeliveryDate || null,
        notes: b2bNotes,
      };

      const po = await api("/procurement/orders", { method: "POST", body: payload });
      setSuccess(`B2B Order #${po.po_number} placed to big company!`);
      setB2bNotes("");
      loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  // Receive goods into warehouse
  async function handleReceiveB2bOrder(poId) {
    setError("");
    setSuccess("");
    try {
      await api(`/procurement/orders/${poId}/receive`, {
        method: "POST",
        body: {},
      });
      setSuccess("Goods received from big company! Inventory stock successfully increased.");
      loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  // --- SUPPLIER DIRECTORY ACTIONS ---
  async function submitSupplier(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      const body = {
        ...Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v === "" ? null : v])),
        lead_time_days: Number(form.lead_time_days),
      };
      await api("/suppliers", { method: "POST", body });
      setForm(emptySupplier);
      setSuccess("Supplier registered.");
      loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function removeSupplier(id) {
    if (!confirm("Deactivate this supplier?")) return;
    try {
      await api(`/suppliers/${id}`, { method: "DELETE" });
      loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  const setS = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const pendingConfirmation = orders.filter((o) => o.status === "PENDING_PAYMENT");
  const readyToShip = orders.filter((o) => o.status === "PAID_CONFIRMED");

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <h1 className="text-2xl font-bold">Supplier &amp; Procurement Hub</h1>
          <p className="text-sm text-slate-500">
            Verify customer order payments, notify inventory to ship products, and order goods in bulk from big companies.
          </p>
        </div>

        {/* Navigation Tabs */}
        <div className="flex gap-2 rounded-lg bg-slate-100 p-1">
          <button
            onClick={() => setActiveTab("fulfillment")}
            className={`flex items-center gap-2 rounded-md px-4 py-1.5 text-sm font-medium transition ${
              activeTab === "fulfillment" ? "bg-white text-indigo-600 shadow-sm" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <span>📦 Customer Orders &amp; Fulfillment</span>
            {pendingConfirmation.length > 0 && (
              <span className="rounded-full bg-amber-500 px-1.5 py-0.2 text-[11px] font-bold text-white">
                {pendingConfirmation.length}
              </span>
            )}
          </button>
          <button
            onClick={() => setActiveTab("big_companies")}
            className={`rounded-md px-4 py-1.5 text-sm font-medium transition ${
              activeTab === "big_companies" ? "bg-white text-indigo-600 shadow-sm" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            🏢 Order from Big Companies ({pos.length})
          </button>
          <button
            onClick={() => setActiveTab("directory")}
            className={`rounded-md px-4 py-1.5 text-sm font-medium transition ${
              activeTab === "directory" ? "bg-white text-indigo-600 shadow-sm" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            🤝 Suppliers Directory ({suppliers.length})
          </button>
        </div>
      </div>

      <Message error={error} success={success} />

      {/* ---------------- TAB 1: CUSTOMER ORDERS & FULFILLMENT ---------------- */}
      {activeTab === "fulfillment" && (
        <div className="space-y-6">
          {/* Quick KPI Overview */}
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-lg border border-amber-200 bg-amber-50/50 p-4 shadow-sm">
              <span className="text-xs font-semibold uppercase text-amber-700">Needs Payment Verification</span>
              <p className="text-2xl font-bold text-amber-900">{pendingConfirmation.length} order(s)</p>
              <p className="text-xs text-amber-600">Customer placed; check payment to confirm</p>
            </div>
            <div className="rounded-lg border border-blue-200 bg-blue-50/50 p-4 shadow-sm">
              <span className="text-xs font-semibold uppercase text-blue-700">Ready to Ship</span>
              <p className="text-2xl font-bold text-blue-900">{readyToShip.length} order(s)</p>
              <p className="text-xs text-blue-600">Payment confirmed; notify inventory to dispatch</p>
            </div>
            <div className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-4 shadow-sm">
              <span className="text-xs font-semibold uppercase text-emerald-700">Shipped &amp; Stock Deducted</span>
              <p className="text-2xl font-bold text-emerald-900">
                {orders.filter((o) => o.status === "SHIPPED").length} order(s)
              </p>
              <p className="text-xs text-emerald-600">Items safely deducted from inventory ledger</p>
            </div>
          </div>

          <Card title="Incoming Customer Orders &amp; Dispatch Actions">
            <p className="mb-4 text-xs text-slate-500">
              When a customer orders, suppliers receive an automatic notification. The supplier checks whether it is paid, confirms the order, and commands inventory to ship and deduct stock.
            </p>
            <Table
              empty="No customer orders received yet."
              rows={orders}
              columns={[
                {
                  key: "order_number",
                  label: "Order #",
                  render: (r) => <strong className="text-indigo-600">{r.order_number}</strong>,
                },
                {
                  key: "customer_name",
                  label: "Customer & Phone",
                  render: (r) => (
                    <div>
                      <p className="font-semibold">{r.customer_name}</p>
                      {r.customer_phone && <p className="text-xs text-slate-500">{r.customer_phone}</p>}
                    </div>
                  ),
                },
                {
                  key: "items",
                  label: "Items Ordered",
                  render: (r) => (
                    <ul className="text-xs text-slate-600">
                      {r.items?.map((it, idx) => (
                        <li key={idx}>
                          <strong>{it.quantity}x</strong> {it.product_name || `Product #${it.product_id}`}
                        </li>
                      ))}
                    </ul>
                  ),
                },
                {
                  key: "grand_total",
                  label: "Bill Total",
                  render: (r) => (
                    <div>
                      <p className="font-bold text-slate-900">₹{Number(r.grand_total).toLocaleString()}</p>
                      <p className="text-[11px] text-slate-400">GST: ₹{Number(r.tax_amount).toFixed(2)}</p>
                    </div>
                  ),
                },
                {
                  key: "payment_status",
                  label: "Payment Status",
                  render: (r) => (
                    <span
                      className={`rounded px-2.5 py-1 text-xs font-bold ${
                        r.payment_status === "PAID"
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {r.payment_status}
                    </span>
                  ),
                },
                {
                  key: "status",
                  label: "Fulfillment Status",
                  render: (r) => {
                    const colors = {
                      PENDING_PAYMENT: "bg-amber-100 text-amber-800",
                      PAID_CONFIRMED: "bg-blue-100 text-blue-800",
                      SHIPPED: "bg-emerald-100 text-emerald-800",
                      CANCELLED: "bg-red-100 text-red-800",
                    };
                    return (
                      <span className={`rounded px-2 py-0.5 text-xs font-semibold ${colors[r.status] || "bg-slate-100"}`}>
                        {r.status.replace("_", " ")}
                      </span>
                    );
                  },
                },
                {
                  key: "actions",
                  label: "Supplier Action",
                  render: (r) => (
                    <div className="flex flex-col gap-1.5">
                      {/* Step 1: Check Payment & Confirm Order */}
                      {r.status === "PENDING_PAYMENT" && (
                        <Button
                          variant="primary"
                          onClick={() => handleConfirmPayment(r.id)}
                          className="text-xs py-1 px-2"
                        >
                          ✓ Confirm Payment
                        </Button>
                      )}

                      {/* Step 2: Notify Inventory to Ship Product */}
                      {r.status === "PAID_CONFIRMED" && (
                        <Button
                          variant="primary"
                          onClick={() => setShippingOrder(r)}
                          className="bg-emerald-600 hover:bg-emerald-700 text-xs py-1 px-2"
                        >
                          🚀 Ship &amp; Deduct Stock
                        </Button>
                      )}

                      {r.status === "SHIPPED" && (
                        <span className="text-xs font-medium text-emerald-700">✓ Dispatched</span>
                      )}
                    </div>
                  ),
                },
              ]}
            />
          </Card>
        </div>
      )}

      {/* ---------------- TAB 2: ORDER FROM BIG COMPANIES (B2B PROCUREMENT) ---------------- */}
      {activeTab === "big_companies" && (
        <div className="space-y-6">
          <Card title="🏢 Place Bulk Order to Big Companies / Primary Manufacturers">
            <p className="mb-4 text-xs text-slate-500">
              Suppliers can place orders to major manufacturing corporations (e.g. Foxconn, Samsung, Dell) to replenish warehouse inventory.
            </p>
            <form onSubmit={handleCreateB2bOrder} className="space-y-4">
              <div className="grid gap-4 md:grid-cols-3">
                <Field label="Big Company / Supplier *">
                  <select
                    className={inputClass}
                    value={b2bSupplierId}
                    onChange={(e) => setB2bSupplierId(e.target.value)}
                    required
                  >
                    <option value="">Select big company...</option>
                    {suppliers.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name} ({s.lead_time_days} days lead time)
                      </option>
                    ))}
                  </select>
                </Field>

                <Field label="Receiving Warehouse *">
                  <select
                    className={inputClass}
                    value={b2bWarehouseId}
                    onChange={(e) => setB2bWarehouseId(e.target.value)}
                    required
                  >
                    <option value="">Select warehouse...</option>
                    {warehouses.map((w) => (
                      <option key={w.id} value={w.id}>
                        {w.name} ({w.location || "Central"})
                      </option>
                    ))}
                  </select>
                </Field>

                <Field label="Expected Arrival Date">
                  <input
                    type="date"
                    className={inputClass}
                    value={b2bDeliveryDate}
                    onChange={(e) => setB2bDeliveryDate(e.target.value)}
                  />
                </Field>
              </div>

              {/* Items Section */}
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                <div className="mb-3 flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-700">
                    Products to Order in Bulk
                  </span>
                  <button
                    type="button"
                    onClick={addB2bItem}
                    className="text-xs font-semibold text-indigo-600 hover:underline"
                  >
                    + Add Another Product
                  </button>
                </div>

                <div className="space-y-3">
                  {b2bItems.map((item, idx) => (
                    <div key={idx} className="flex flex-wrap items-center gap-3 bg-white p-3 rounded-md border border-slate-200">
                      <div className="flex-1 min-w-[200px]">
                        <label className="text-xs text-slate-500 mb-1 block">Product</label>
                        <select
                          className={inputClass}
                          value={item.product_id}
                          onChange={(e) => updateB2bItem(idx, "product_id", e.target.value)}
                          required
                        >
                          <option value="">Select product...</option>
                          {products.map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.name} ({p.sku}) – On-hand: {p.on_hand ?? 0}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="w-32">
                        <label className="text-xs text-slate-500 mb-1 block">Quantity</label>
                        <input
                          type="number"
                          min="1"
                          className={inputClass}
                          value={item.quantity}
                          onChange={(e) => updateB2bItem(idx, "quantity", e.target.value)}
                          required
                        />
                      </div>

                      <div className="w-36">
                        <label className="text-xs text-slate-500 mb-1 block">Unit Cost (₹)</label>
                        <input
                          type="number"
                          step="0.01"
                          min="0"
                          className={inputClass}
                          value={item.unit_cost}
                          onChange={(e) => updateB2bItem(idx, "unit_cost", e.target.value)}
                          required
                        />
                      </div>

                      <div className="w-32 text-right">
                        <label className="text-xs text-slate-500 mb-1 block">Subtotal</label>
                        <span className="text-sm font-bold text-slate-800">
                          ₹{(Number(item.quantity || 0) * Number(item.unit_cost || 0)).toLocaleString()}
                        </span>
                      </div>

                      {b2bItems.length > 1 && (
                        <button
                          type="button"
                          onClick={() => removeB2bItem(idx)}
                          className="text-xs text-red-500 hover:underline pt-4"
                        >
                          ✕
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <Field label="Order Notes / Delivery Terms">
                <input
                  className={inputClass}
                  placeholder="e.g. Standard sea freight, payment net 30"
                  value={b2bNotes}
                  onChange={(e) => setB2bNotes(e.target.value)}
                />
              </Field>

              <Button type="submit">
                📑 Send Purchase Order to Big Company
              </Button>
            </form>
          </Card>

          {/* Table of B2B Purchase Orders */}
          <Card title="B2B Purchase Orders History &amp; Receiving">
            <p className="mb-4 text-xs text-slate-500">
              When shipments from big companies arrive, click &ldquo;Receive into Warehouse&rdquo; to immediately replenish inventory stock.
            </p>
            <Table
              empty="No B2B purchase orders placed yet."
              rows={pos}
              columns={[
                {
                  key: "po_number",
                  label: "PO #",
                  render: (r) => <strong className="text-indigo-600">{r.po_number}</strong>,
                },
                { key: "supplier_name", label: "Big Company / Vendor" },
                { key: "warehouse_name", label: "Destination Warehouse" },
                {
                  key: "items",
                  label: "Products Ordered",
                  render: (r) => (
                    <ul className="text-xs text-slate-600">
                      {r.items?.map((it, idx) => (
                        <li key={idx}>
                          <strong>{it.quantity}x</strong> {it.product_name} (@ ₹{it.unit_cost})
                        </li>
                      ))}
                    </ul>
                  ),
                },
                {
                  key: "total_amount",
                  label: "Total Value",
                  render: (r) => <strong>₹{Number(r.total_amount).toLocaleString()}</strong>,
                },
                {
                  key: "status",
                  label: "Status",
                  render: (r) => (
                    <span
                      className={`rounded px-2.5 py-0.5 text-xs font-bold ${
                        r.status === "RECEIVED"
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-blue-100 text-blue-800"
                      }`}
                    >
                      {r.status}
                    </span>
                  ),
                },
                {
                  key: "action",
                  label: "Stock Action",
                  render: (r) =>
                    r.status === "ORDERED" ? (
                      <Button
                        variant="primary"
                        onClick={() => handleReceiveB2bOrder(r.id)}
                        className="bg-emerald-600 hover:bg-emerald-700 text-xs py-1 px-2.5"
                      >
                        📥 Receive into Warehouse
                      </Button>
                    ) : (
                      <span className="text-xs text-slate-400">
                        Received on {r.received_at ? new Date(r.received_at).toLocaleDateString() : "–"}
                      </span>
                    ),
                },
              ]}
            />
          </Card>
        </div>
      )}

      {/* ---------------- TAB 3: SUPPLIERS DIRECTORY ---------------- */}
      {activeTab === "directory" && (
        <div className="space-y-6">
          <Card title="Register New Supplier / Manufacturer">
            <form onSubmit={submitSupplier} className="grid gap-4 md:grid-cols-2">
              <Field label="Supplier Name *">
                <input className={inputClass} value={form.name} onChange={setS("name")} required />
              </Field>
              <Field label="Email">
                <input className={inputClass} type="email" value={form.email} onChange={setS("email")} />
              </Field>
              <Field label="Phone">
                <input className={inputClass} value={form.phone} onChange={setS("phone")} />
              </Field>
              <Field label="Standard Lead Time (Days)">
                <input
                  className={inputClass}
                  type="number"
                  min="0"
                  value={form.lead_time_days}
                  onChange={setS("lead_time_days")}
                />
              </Field>
              <div className="md:col-span-2">
                <Button type="submit">Save Supplier</Button>
              </div>
            </form>
          </Card>

          <Card title="All Suppliers &amp; Big Companies">
            <Table
              rows={suppliers}
              columns={[
                { key: "name", label: "Supplier / Manufacturer" },
                { key: "email", label: "Email" },
                { key: "phone", label: "Phone" },
                { key: "lead_time_days", label: "Lead Time (Days)" },
                {
                  key: "actions",
                  label: "",
                  render: (r) => (
                    <Button variant="danger" onClick={() => removeSupplier(r.id)}>
                      Deactivate
                    </Button>
                  ),
                },
              ]}
            />
          </Card>
        </div>
      )}

      {/* ---------------- SHIPMENT NOTIFICATION MODAL ---------------- */}
      {shippingOrder && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-lg rounded-xl bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <h3 className="text-lg font-bold text-slate-800">
                🚀 Notify Inventory to Ship: Order #{shippingOrder.order_number}
              </h3>
              <button
                onClick={() => setShippingOrder(null)}
                className="text-slate-400 hover:text-slate-600 font-bold"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleShipOrder} className="mt-4 space-y-4">
              <div className="rounded-md bg-slate-50 p-3 text-sm">
                <p>
                  <strong>Customer:</strong> {shippingOrder.customer_name}
                </p>
                <p>
                  <strong>Delivery Address:</strong> {shippingOrder.shipping_address || "Standard Address"}
                </p>
                <div className="mt-2 border-t border-slate-200 pt-2">
                  <span className="text-xs font-bold uppercase text-slate-500">Products &amp; Quantities to Ship:</span>
                  <ul className="mt-1 space-y-1 text-xs">
                    {shippingOrder.items?.map((it, idx) => (
                      <li key={idx} className="flex justify-between">
                        <span>{it.product_name || `Product #${it.product_id}`}</span>
                        <strong>{it.quantity} units</strong>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              <Field label="Dispatch from Warehouse *">
                <select
                  className={inputClass}
                  value={selectedWarehouseId}
                  onChange={(e) => setSelectedWarehouseId(e.target.value)}
                  required
                >
                  <option value="">Select warehouse...</option>
                  {warehouses.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name} ({w.location || "Central"})
                    </option>
                  ))}
                </select>
              </Field>

              <div className="rounded-md bg-blue-50 p-3 text-xs text-blue-700">
                ⚡ <strong>Inventory Stock Reduction:</strong> Upon confirming shipment, the system records delivery movements in the append-only stock ledger. Stock for all listed items will be deducted immediately.
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <Button variant="ghost" type="button" onClick={() => setShippingOrder(null)}>
                  Cancel
                </Button>
                <Button type="submit" className="bg-emerald-600 hover:bg-emerald-700">
                  Confirm Dispatch &amp; Reduce Stock
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}

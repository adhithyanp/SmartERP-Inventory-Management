import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { Button, Card, Field, Message, Table, inputClass } from "../components/ui.jsx";

const emptyCustomer = { name: "", email: "", phone: "", address: "", notes: "" };

export default function Customers() {
  const [activeTab, setActiveTab] = useState("store"); // "store" | "orders" | "directory"
  const [customers, setCustomers] = useState([]);
  const [products, setProducts] = useState([]);
  const [orders, setOrders] = useState([]);

  // Store state
  const [selectedCustomerId, setSelectedCustomerId] = useState("");
  const [cart, setCart] = useState([]); // [{ product, quantity }]
  const [paymentMethod, setPaymentMethod] = useState("UPI / Net Banking");
  const [shippingAddress, setShippingAddress] = useState("");
  const [orderNotes, setOrderNotes] = useState("");
  const [deliveryCharge, setDeliveryCharge] = useState(150);
  const [taxRate] = useState(18); // 18% GST standard

  // Active view invoice modal
  const [activeInvoice, setActiveInvoice] = useState(null);

  // Customer directory form state
  const [form, setForm] = useState(emptyCustomer);
  const [searchCustomer, setSearchCustomer] = useState("");
  const [searchProduct, setSearchProduct] = useState("");

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadData = () => {
    Promise.all([
      api("/customers"),
      api("/products"),
      api("/orders"),
    ])
      .then(([custs, prods, ords]) => {
        setCustomers(custs);
        setProducts(prods);
        setOrders(ords);
        if (custs.length > 0 && !selectedCustomerId) {
          setSelectedCustomerId(custs[0].id);
          setShippingAddress(custs[0].address || "");
        }
      })
      .catch((e) => setError(e.message));
  };

  useEffect(() => {
    loadData();
  }, []);

  // Update address when customer changes
  useEffect(() => {
    const cust = customers.find((c) => String(c.id) === String(selectedCustomerId));
    if (cust) {
      setShippingAddress(cust.address || "");
    }
  }, [selectedCustomerId, customers]);

  // Cart calculations
  const subtotal = cart.reduce((sum, item) => sum + Number(item.product.sale_price) * item.quantity, 0);
  const effectiveDelivery = subtotal > 2000 || subtotal === 0 ? 0 : deliveryCharge;
  const taxAmount = (subtotal * taxRate) / 100;
  const cgst = taxAmount / 2;
  const sgst = taxAmount / 2;
  const grandTotal = subtotal + taxAmount + effectiveDelivery;

  // Cart handlers
  function addToCart(product, qty = 1) {
    if (qty <= 0) return;
    setCart((prev) => {
      const existing = prev.find((item) => item.product.id === product.id);
      if (existing) {
        return prev.map((item) =>
          item.product.id === product.id ? { ...item, quantity: item.quantity + qty } : item
        );
      }
      return [...prev, { product, quantity: qty }];
    });
    setSuccess(`Added ${qty} x ${product.name} to order.`);
    setTimeout(() => setSuccess(""), 3000);
  }

  function updateQuantity(productId, newQty) {
    if (newQty <= 0) {
      removeFromCart(productId);
      return;
    }
    setCart((prev) =>
      prev.map((item) => (item.product.id === productId ? { ...item, quantity: newQty } : item))
    );
  }

  function removeFromCart(productId) {
    setCart((prev) => prev.filter((item) => item.product.id !== productId));
  }

  // Submit Customer Order
  async function handlePlaceOrder(e) {
    e.preventDefault();
    if (!selectedCustomerId) {
      setError("Please select a customer to place the order.");
      return;
    }
    if (cart.length === 0) {
      setError("Your cart is empty. Please add at least one product.");
      return;
    }

    setError("");
    setSuccess("");
    try {
      const payload = {
        customer_id: Number(selectedCustomerId),
        items: cart.map((i) => ({ product_id: i.product.id, quantity: i.quantity })),
        payment_method: paymentMethod,
        delivery_charge: effectiveDelivery,
        tax_rate: taxRate,
        shipping_address: shippingAddress,
        notes: orderNotes,
      };

      const placedOrder = await api("/orders", { method: "POST", body: payload });
      setCart([]);
      setOrderNotes("");
      setSuccess(`Order #${placedOrder.order_number} placed successfully! Notification sent to supplier.`);
      setActiveInvoice(placedOrder);
      loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  // Customer Directory Form Handlers
  async function submitCustomer(e) {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      const body = Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v === "" ? null : v]));
      await api("/customers", { method: "POST", body });
      setForm(emptyCustomer);
      setSuccess("Customer saved successfully.");
      loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function removeCustomer(id) {
    if (!confirm("Deactivate this customer?")) return;
    try {
      await api(`/customers/${id}`, { method: "DELETE" });
      loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  const setC = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const filteredProducts = products.filter(
    (p) =>
      p.name.toLowerCase().includes(searchProduct.toLowerCase()) ||
      p.sku.toLowerCase().includes(searchProduct.toLowerCase()) ||
      (p.category && p.category.toLowerCase().includes(searchProduct.toLowerCase()))
  );

  const filteredCustomers = customers.filter(
    (c) =>
      c.name.toLowerCase().includes(searchCustomer.toLowerCase()) ||
      (c.email && c.email.toLowerCase().includes(searchCustomer.toLowerCase())) ||
      (c.phone && c.phone.includes(searchCustomer))
  );

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <h1 className="text-2xl font-bold">Customer Portal &amp; Orders</h1>
          <p className="text-sm text-slate-500">
            Browse available products, view real-time inventory on-hand stock, purchase products and generate tax invoices.
          </p>
        </div>
        {/* Navigation Tabs */}
        <div className="flex gap-2 rounded-lg bg-slate-100 p-1">
          <button
            onClick={() => setActiveTab("store")}
            className={`rounded-md px-4 py-1.5 text-sm font-medium transition ${
              activeTab === "store" ? "bg-white text-indigo-600 shadow-sm" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            🛍️ Store &amp; Purchase
          </button>
          <button
            onClick={() => setActiveTab("orders")}
            className={`rounded-md px-4 py-1.5 text-sm font-medium transition ${
              activeTab === "orders" ? "bg-white text-indigo-600 shadow-sm" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            📋 Orders &amp; Bills ({orders.length})
          </button>
          <button
            onClick={() => setActiveTab("directory")}
            className={`rounded-md px-4 py-1.5 text-sm font-medium transition ${
              activeTab === "directory" ? "bg-white text-indigo-600 shadow-sm" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            👥 Customers Directory ({customers.length})
          </button>
        </div>
      </div>

      <Message error={error} success={success} />

      {/* ---------------- TAB 1: STORE & PURCHASE ---------------- */}
      {activeTab === "store" && (
        <div className="grid gap-6 lg:grid-cols-3">
          {/* Left Column: Product Catalog & Stock */}
          <div className="space-y-4 lg:col-span-2">
            <Card
              title="Available Products in Inventory"
              actions={
                <input
                  className={`${inputClass} w-64`}
                  placeholder="Search products or SKU…"
                  value={searchProduct}
                  onChange={(e) => setSearchProduct(e.target.value)}
                />
              }
            >
              <p className="mb-4 text-xs text-slate-500">
                Customers can view all available products and the exact stock currently held in the inventory warehouse.
              </p>
              <div className="grid gap-4 sm:grid-cols-2">
                {filteredProducts.map((p) => {
                  const onHand = p.on_hand ?? 0;
                  const isOutOfStock = onHand <= 0;
                  const isLowStock = onHand > 0 && p.min_stock > 0 && onHand <= p.min_stock;

                  return (
                    <div
                      key={p.id}
                      className="flex flex-col justify-between rounded-lg border border-slate-200 bg-white p-4 shadow-sm hover:border-indigo-300"
                    >
                      <div>
                        <div className="flex items-start justify-between">
                          <div>
                            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                              {p.category || "General"}
                            </span>
                            <h3 className="text-base font-bold text-slate-800">{p.name}</h3>
                            <p className="text-xs text-slate-500">SKU: {p.sku}</p>
                          </div>
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                              isOutOfStock
                                ? "bg-red-100 text-red-800"
                                : isLowStock
                                ? "bg-amber-100 text-amber-800"
                                : "bg-emerald-100 text-emerald-800"
                            }`}
                          >
                            {isOutOfStock ? "Out of Stock" : isLowStock ? "Low Stock" : "In Stock"}
                          </span>
                        </div>

                        {/* Stock & Price Details */}
                        <div className="mt-3 flex items-baseline justify-between rounded-md bg-slate-50 p-2 text-sm">
                          <div>
                            <span className="text-xs text-slate-500">Inventory Stock:</span>{" "}
                            <strong className={isOutOfStock ? "text-red-600" : "text-slate-800"}>
                              {onHand} {p.unit || "pcs"}
                            </strong>
                          </div>
                          <div>
                            <span className="text-xs text-slate-500">Price:</span>{" "}
                            <strong className="text-base text-indigo-600">₹{Number(p.sale_price).toLocaleString()}</strong>
                          </div>
                        </div>
                      </div>

                      {/* Add to order control */}
                      <div className="mt-4 flex items-center gap-2">
                        <button
                          onClick={() => addToCart(p, 1)}
                          className="w-full rounded-md bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700 active:scale-95 transition"
                        >
                          + Add to Order
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            </Card>
          </div>

          {/* Right Column: Order Cart & Bill Breakdown */}
          <div className="space-y-4">
            <Card title="🛒 Purchasing Cart & Bill Details">
              <form onSubmit={handlePlaceOrder} className="space-y-4">
                <Field label="Customer Placing Order *">
                  <select
                    className={inputClass}
                    value={selectedCustomerId}
                    onChange={(e) => setSelectedCustomerId(e.target.value)}
                    required
                  >
                    <option value="">Select customer...</option>
                    {customers.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} {c.phone ? `(${c.phone})` : ""}
                      </option>
                    ))}
                  </select>
                </Field>

                {/* Items in cart */}
                <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
                  <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Selected Items ({cart.length})
                  </div>
                  {cart.length === 0 ? (
                    <p className="py-4 text-center text-xs text-slate-400">Cart is empty. Select products from the left.</p>
                  ) : (
                    <div className="space-y-2">
                      {cart.map((item) => (
                        <div
                          key={item.product.id}
                          className="flex items-center justify-between border-b border-slate-200 pb-2 text-sm last:border-0"
                        >
                          <div className="flex-1 pr-2">
                            <p className="font-medium text-slate-800">{item.product.name}</p>
                            <p className="text-xs text-slate-500">₹{Number(item.product.sale_price)} each</p>
                          </div>
                          <div className="flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => updateQuantity(item.product.id, item.quantity - 1)}
                              className="h-6 w-6 rounded border border-slate-300 bg-white font-bold text-slate-600 hover:bg-slate-100"
                            >
                              -
                            </button>
                            <span className="w-8 text-center font-semibold">{item.quantity}</span>
                            <button
                              type="button"
                              onClick={() => updateQuantity(item.product.id, item.quantity + 1)}
                              className="h-6 w-6 rounded border border-slate-300 bg-white font-bold text-slate-600 hover:bg-slate-100"
                            >
                              +
                            </button>
                            <button
                              type="button"
                              onClick={() => removeFromCart(item.product.id)}
                              className="ml-2 text-xs text-red-500 hover:underline"
                            >
                              ✕
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Bill Breakdown with GST Details */}
                <div className="space-y-1.5 rounded-md border border-indigo-100 bg-indigo-50/60 p-3 text-sm">
                  <h4 className="border-b border-indigo-100 pb-1 text-xs font-bold uppercase text-indigo-900">
                    Tax &amp; Bill Breakdown (GST)
                  </h4>
                  <div className="flex justify-between text-slate-600">
                    <span>Taxable Subtotal:</span>
                    <span>₹{subtotal.toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-xs text-slate-500">
                    <span>CGST (9.0%):</span>
                    <span>₹{cgst.toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-xs text-slate-500">
                    <span>SGST (9.0%):</span>
                    <span>₹{sgst.toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-slate-600">
                    <span>Total GST (18%):</span>
                    <span>₹{taxAmount.toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-slate-600">
                    <span>
                      Delivery Charge:
                      {subtotal > 2000 && <span className="ml-1 text-xs text-emerald-600">(Free above ₹2000)</span>}
                    </span>
                    <span>₹{effectiveDelivery.toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between border-t border-indigo-200 pt-1.5 text-base font-bold text-slate-900">
                    <span>Grand Total:</span>
                    <span className="text-indigo-700">₹{grandTotal.toFixed(2)}</span>
                  </div>
                </div>

                {/* Payment & Shipping Options */}
                <Field label="Payment Method">
                  <select
                    className={inputClass}
                    value={paymentMethod}
                    onChange={(e) => setPaymentMethod(e.target.value)}
                  >
                    <option value="UPI / Net Banking">UPI / QR Code / Net Banking</option>
                    <option value="Cash on Delivery">Cash on Delivery (COD)</option>
                    <option value="Credit / Debit Card">Credit / Debit Card</option>
                    <option value="Direct Bank Transfer">Direct Bank Transfer (NEFT/RTGS)</option>
                  </select>
                </Field>

                <Field label="Delivery Address">
                  <input
                    className={inputClass}
                    value={shippingAddress}
                    onChange={(e) => setShippingAddress(e.target.value)}
                    placeholder="Enter street address, city, pincode"
                    required
                  />
                </Field>

                <Field label="Order Notes / Delivery Instructions">
                  <input
                    className={inputClass}
                    value={orderNotes}
                    onChange={(e) => setOrderNotes(e.target.value)}
                    placeholder="e.g. Leave with security, call on arrival"
                  />
                </Field>

                <Button type="submit" className="w-full" disabled={cart.length === 0 || !selectedCustomerId}>
                  🧾 Place Order &amp; Generate Bill (₹{grandTotal.toFixed(2)})
                </Button>
                <p className="text-center text-xs text-slate-400">
                  ⚡ Placed orders automatically notify the supplier to verify payment and ship.
                </p>
              </form>
            </Card>
          </div>
        </div>
      )}

      {/* ---------------- TAB 2: CUSTOMER ORDERS & BILLS ---------------- */}
      {activeTab === "orders" && (
        <Card title="Customer Orders &amp; Tax Invoices">
          <p className="mb-4 text-xs text-slate-500">
            List of all placed customer orders, their payment verification status, and printable GST tax bills.
          </p>
          <Table
            empty="No customer orders found."
            rows={orders}
            columns={[
              {
                key: "order_number",
                label: "Order #",
                render: (r) => <strong className="text-indigo-600">{r.order_number}</strong>,
              },
              { key: "customer_name", label: "Customer" },
              {
                key: "created_at",
                label: "Date",
                render: (r) => (r.created_at ? new Date(r.created_at).toLocaleDateString() : "–"),
              },
              {
                key: "items",
                label: "Items",
                render: (r) => `${r.items?.length || 0} item(s)`,
              },
              {
                key: "grand_total",
                label: "Total Amount",
                render: (r) => <strong>₹{Number(r.grand_total).toLocaleString()}</strong>,
              },
              {
                key: "payment_status",
                label: "Payment",
                render: (r) => (
                  <span
                    className={`rounded px-2 py-0.5 text-xs font-semibold ${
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
                key: "action",
                label: "Invoice",
                render: (r) => (
                  <button
                    onClick={() => setActiveInvoice(r)}
                    className="rounded border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
                  >
                    📄 View Bill
                  </button>
                ),
              },
            ]}
          />
        </Card>
      )}

      {/* ---------------- TAB 3: CUSTOMER DIRECTORY ---------------- */}
      {activeTab === "directory" && (
        <div className="space-y-6">
          <Card title="Add New Customer">
            <form onSubmit={submitCustomer} className="grid gap-4 md:grid-cols-2">
              <Field label="Name *">
                <input className={inputClass} value={form.name} onChange={setC("name")} required />
              </Field>
              <Field label="Email">
                <input className={inputClass} type="email" value={form.email} onChange={setC("email")} />
              </Field>
              <Field label="Phone">
                <input className={inputClass} value={form.phone} onChange={setC("phone")} />
              </Field>
              <Field label="Address">
                <input className={inputClass} value={form.address} onChange={setC("address")} />
              </Field>
              <div className="md:col-span-2">
                <Button type="submit">Save Customer</Button>
              </div>
            </form>
          </Card>

          <Card
            title="All Customers"
            actions={
              <input
                className={`${inputClass} w-64`}
                placeholder="Search name, email, phone…"
                value={searchCustomer}
                onChange={(e) => setSearchCustomer(e.target.value)}
              />
            }
          >
            <Table
              rows={filteredCustomers}
              columns={[
                { key: "name", label: "Name" },
                { key: "email", label: "Email" },
                { key: "phone", label: "Phone" },
                { key: "address", label: "Address" },
                {
                  key: "actions",
                  label: "",
                  render: (r) => (
                    <Button variant="danger" onClick={() => removeCustomer(r.id)}>
                      Deactivate
                    </Button>
                  ),
                },
              ]}
            />
          </Card>
        </div>
      )}

      {/* ---------------- INVOICE / BILL MODAL ---------------- */}
      {activeInvoice && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-xl bg-white p-6 shadow-2xl">
            {/* Modal Header */}
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <div className="flex items-center gap-2">
                <span className="text-xl">🧾</span>
                <h3 className="text-lg font-bold text-slate-800">TAX INVOICE / BILL OF SUPPLY</h3>
              </div>
              <button
                onClick={() => setActiveInvoice(null)}
                className="text-slate-400 hover:text-slate-600 font-bold text-lg"
              >
                ✕
              </button>
            </div>

            {/* Printable Invoice Container */}
            <div className="my-4 space-y-4 rounded-lg border border-slate-200 bg-white p-5 text-sm text-slate-700">
              <div className="flex justify-between border-b border-slate-100 pb-3">
                <div>
                  <h2 className="text-xl font-bold text-indigo-700">SmartERP Solutions</h2>
                  <p className="text-xs text-slate-500">GSTIN: 27AABCS1429B1Z</p>
                  <p className="text-xs text-slate-500">Central Logistics Park, Mumbai, MH</p>
                  <p className="text-xs text-slate-500">support@smarterp.demo | +91 98765 43210</p>
                </div>
                <div className="text-right">
                  <p className="text-base font-bold text-slate-900">#{activeInvoice.order_number}</p>
                  <p className="text-xs text-slate-500">
                    Date: {new Date(activeInvoice.created_at || Date.now()).toLocaleDateString()}
                  </p>
                  <div className="mt-1">
                    <span
                      className={`rounded px-2 py-0.5 text-xs font-semibold ${
                        activeInvoice.payment_status === "PAID"
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      Payment: {activeInvoice.payment_status}
                    </span>
                  </div>
                </div>
              </div>

              {/* Billed to */}
              <div className="rounded-md bg-slate-50 p-3">
                <h4 className="text-xs font-bold uppercase text-slate-500">Billed To (Customer):</h4>
                <p className="font-semibold text-slate-800">{activeInvoice.customer_name}</p>
                {activeInvoice.customer_phone && <p className="text-xs text-slate-600">Phone: {activeInvoice.customer_phone}</p>}
                {activeInvoice.customer_email && <p className="text-xs text-slate-600">Email: {activeInvoice.customer_email}</p>}
                <p className="text-xs text-slate-600">Address: {activeInvoice.shipping_address || "Standard Delivery Address"}</p>
              </div>

              {/* Itemized Table */}
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-100 text-slate-600">
                  <tr>
                    <th className="p-2">Item</th>
                    <th className="p-2">SKU</th>
                    <th className="p-2 text-center">Qty</th>
                    <th className="p-2 text-right">Unit Price</th>
                    <th className="p-2 text-right">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {activeInvoice.items?.map((item, idx) => (
                    <tr key={idx}>
                      <td className="p-2 font-medium">{item.product_name || `Product #${item.product_id}`}</td>
                      <td className="p-2 text-slate-500">{item.product_sku || "–"}</td>
                      <td className="p-2 text-center">{item.quantity}</td>
                      <td className="p-2 text-right">₹{Number(item.unit_price).toFixed(2)}</td>
                      <td className="p-2 text-right">₹{Number(item.subtotal).toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              {/* Total Calculation */}
              <div className="space-y-1 border-t border-slate-200 pt-3 text-xs">
                <div className="flex justify-between">
                  <span>Taxable Subtotal:</span>
                  <span>₹{Number(activeInvoice.subtotal).toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-slate-500">
                  <span>CGST ({Number(activeInvoice.tax_rate) / 2}%):</span>
                  <span>₹{Number(activeInvoice.cgst_amount || 0).toFixed(2)}</span>
                </div>
                <div className="flex justify-between text-slate-500">
                  <span>SGST ({Number(activeInvoice.tax_rate) / 2}%):</span>
                  <span>₹{Number(activeInvoice.sgst_amount || 0).toFixed(2)}</span>
                </div>
                <div className="flex justify-between">
                  <span>Delivery / Shipping Fee:</span>
                  <span>₹{Number(activeInvoice.delivery_charge).toFixed(2)}</span>
                </div>
                <div className="flex justify-between border-t border-slate-300 pt-2 text-base font-bold text-slate-900">
                  <span>Invoice Total:</span>
                  <span className="text-indigo-700">₹{Number(activeInvoice.grand_total).toFixed(2)}</span>
                </div>
              </div>

              <div className="rounded border border-slate-100 bg-slate-50 p-2 text-xs text-slate-500">
                <p>
                  <strong>Payment Mode:</strong> {activeInvoice.payment_method}
                </p>
                {activeInvoice.notes && <p><strong>Notes:</strong> {activeInvoice.notes}</p>}
                <p className="mt-1 text-[11px] text-slate-400">
                  Thank you for your business! This is a computer-generated tax invoice issued by SmartERP.
                </p>
              </div>
            </div>

            {/* Modal Actions */}
            <div className="flex justify-end gap-3">
              <Button variant="ghost" onClick={() => window.print()}>
                🖨️ Print Invoice
              </Button>
              <Button onClick={() => setActiveInvoice(null)}>Close</Button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

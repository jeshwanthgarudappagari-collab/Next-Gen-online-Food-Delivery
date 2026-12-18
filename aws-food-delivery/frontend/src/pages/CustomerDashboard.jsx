import {
  Clock,
  MapPin,
  Minus,
  Plus,
  RefreshCw,
  Search,
  ShoppingCart,
  Star,
  Trash2,
} from "lucide-react";
import { useCallback, useMemo, useState } from "react";
import { apiRequest } from "../api/client";
import OrderTimeline from "../components/OrderTimeline";
import StatusBadge from "../components/StatusBadge";
import { useOrderStream } from "../hooks/useOrderStream";

export default function CustomerDashboard({ onNotificationsUpdate }) {
  const [tab, setTab] = useState("browse");
  const [restaurants, setRestaurants] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [search, setSearch] = useState("");
  const [cart, setCart] = useState([]);
  const [deliveryAddress, setDeliveryAddress] = useState(
    "221B Residency Road, Apt 4A"
  );
  const [notes, setNotes] = useState("");
  const [orders, setOrders] = useState([]);
  const [statusMessage, setStatusMessage] = useState("");
  const [error, setError] = useState("");
  const [placing, setPlacing] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const [restData, ordData, notifData] = await Promise.all([
        apiRequest("/restaurants"),
        apiRequest("/orders"),
        apiRequest("/orders/notifications"),
      ]);
      setRestaurants(restData.restaurants || []);
      if (!selectedId && restData.restaurants?.length > 0) {
        setSelectedId(restData.restaurants[0].restaurant_id);
      }
      setOrders(ordData.orders || []);
      if (onNotificationsUpdate) {
        onNotificationsUpdate(notifData.notifications || []);
      }
    } catch (err) {
      setError(err.message);
    }
  }, [selectedId, onNotificationsUpdate]);

  useOrderStream(loadData);

  const filteredRestaurants = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return restaurants;
    return restaurants.filter(
      (r) =>
        r.name.toLowerCase().includes(q) ||
        r.cuisine.toLowerCase().includes(q)
    );
  }, [restaurants, search]);

  const activeRestaurant = useMemo(
    () => restaurants.find((r) => r.restaurant_id === selectedId) || restaurants[0],
    [restaurants, selectedId]
  );

  function addToCart(item, restaurantId) {
    setError("");
    setStatusMessage("");
    setCart((prev) => {
      if (prev.length > 0 && prev[0].restaurant_id !== restaurantId) {
        return [{ ...item, restaurant_id: restaurantId, quantity: 1 }];
      }
      const existing = prev.find((c) => c.item_id === item.item_id);
      if (existing) {
        return prev.map((c) =>
          c.item_id === item.item_id ? { ...c, quantity: c.quantity + 1 } : c
        );
      }
      return [...prev, { ...item, restaurant_id: restaurantId, quantity: 1 }];
    });
  }

  function updateCartQty(itemId, delta) {
    setCart((prev) =>
      prev
        .map((item) =>
          item.item_id === itemId
            ? { ...item, quantity: item.quantity + delta }
            : item
        )
        .filter((item) => item.quantity > 0)
    );
  }

  const cartTotal = cart.reduce(
    (sum, item) => sum + item.price * item.quantity,
    0
  );

  async function handleCheckout(e) {
    e.preventDefault();
    if (cart.length === 0) return;
    setError("");
    setStatusMessage("");
    setPlacing(true);
    try {
      const restaurantId = cart[0].restaurant_id;
      await apiRequest("/orders", {
        method: "POST",
        body: JSON.stringify({
          restaurant_id: restaurantId,
          delivery_address: deliveryAddress,
          notes,
          items: cart.map((c) => ({
            item_id: c.item_id,
            quantity: c.quantity,
          })),
        }),
      });
      setCart([]);
      setNotes("");
      setStatusMessage("Order placed! Switching to Live Orders.");
      await loadData();
      setTab("orders");
    } catch (err) {
      setError(err.message);
    } finally {
      setPlacing(false);
    }
  }

  async function handleCancelOrder(orderId) {
    setError("");
    try {
      await apiRequest(`/orders/${orderId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status: "CANCELLED" }),
      });
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Order Fresh Meals
          </h1>
          <p className="text-sm text-slate-500">
            Browse curated kitchens, customize your cart, and track deliveries
            in real time.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex rounded-xl border border-slate-200 bg-white p-1">
            <button
              type="button"
              onClick={() => setTab("browse")}
              className={`rounded-lg px-4 py-1.5 text-xs font-semibold transition ${
                tab === "browse"
                  ? "bg-brand-500 text-white"
                  : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              Restaurants & Menu
            </button>
            <button
              type="button"
              onClick={() => setTab("orders")}
              className={`rounded-lg px-4 py-1.5 text-xs font-semibold transition ${
                tab === "orders"
                  ? "bg-brand-500 text-white"
                  : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              My Orders ({orders.length})
            </button>
          </div>
          <button
            type="button"
            onClick={loadData}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}
      {statusMessage && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-700">
          {statusMessage}
        </div>
      )}

      {tab === "browse" ? (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-5 lg:col-span-2">
            <div className="relative">
              <Search className="absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search restaurants or cuisines..."
                className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-4 text-sm shadow-sm focus:border-brand-500 focus:outline-none"
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              {filteredRestaurants.map((rest) => {
                const selected =
                  activeRestaurant?.restaurant_id === rest.restaurant_id;
                return (
                  <button
                    key={rest.restaurant_id}
                    type="button"
                    onClick={() => setSelectedId(rest.restaurant_id)}
                    className={`rounded-2xl border p-4 text-left transition ${
                      selected
                        ? "border-brand-500 bg-orange-50/50 shadow-sm"
                        : "border-slate-200 bg-white hover:border-slate-300"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="font-bold text-slate-900">{rest.name}</h3>
                      <span className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-1.5 py-0.5 text-xs font-semibold text-emerald-700">
                        <Star className="h-3 w-3 fill-emerald-500 text-emerald-500" />
                        {rest.rating}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      {rest.cuisine}
                    </p>
                    <div className="mt-3 flex items-center gap-3 text-[11px] text-slate-500">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3 w-3" />
                        {rest.eta_minutes} mins
                      </span>
                      <span className="inline-flex items-center gap-1 truncate">
                        <MapPin className="h-3 w-3 shrink-0" />
                        {rest.address}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>

            {activeRestaurant && (
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="mb-4 flex items-center justify-between border-b border-slate-100 pb-3">
                  <div>
                    <h2 className="text-lg font-bold text-slate-900">
                      {activeRestaurant.name} Menu
                    </h2>
                    <p className="text-xs text-slate-500">
                      {activeRestaurant.cuisine} · {activeRestaurant.address}
                    </p>
                  </div>
                  <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-600">
                    {activeRestaurant.menu.length} items
                  </span>
                </div>

                {activeRestaurant.menu.length === 0 ? (
                  <p className="py-6 text-center text-sm text-slate-400">
                    No menu items published yet.
                  </p>
                ) : (
                  <div className="divide-y divide-slate-100">
                    {activeRestaurant.menu.map((item) => (
                      <div
                        key={item.item_id}
                        className="flex items-center justify-between gap-4 py-3.5"
                      >
                        <div>
                          <div className="flex items-center gap-2">
                            <h4 className="font-semibold text-slate-900">
                              {item.name}
                            </h4>
                            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                              {item.category}
                            </span>
                            {!item.is_available && (
                              <span className="rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-semibold text-rose-700">
                                Sold out
                              </span>
                            )}
                          </div>
                          {item.description && (
                            <p className="mt-0.5 text-xs text-slate-500">
                              {item.description}
                            </p>
                          )}
                          <p className="mt-1 text-sm font-bold text-slate-900">
                            ₹{item.price.toFixed(2)}
                          </p>
                        </div>
                        <button
                          type="button"
                          disabled={!item.is_available}
                          onClick={() =>
                            addToCart(item, activeRestaurant.restaurant_id)
                          }
                          className="shrink-0 rounded-xl bg-brand-500 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-brand-600 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-400"
                        >
                          + Add
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="lg:col-span-1">
            <div className="sticky top-24 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
                  <ShoppingCart className="h-4 w-4 text-brand-500" />
                  Your Cart
                </h2>
                {cart.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setCart([])}
                    className="inline-flex items-center gap-1 text-xs text-rose-600 hover:underline"
                  >
                    <Trash2 className="h-3 w-3" />
                    Clear
                  </button>
                )}
              </div>

              {cart.length === 0 ? (
                <p className="py-8 text-center text-xs text-slate-400">
                  Add dishes from a restaurant menu to start an order.
                </p>
              ) : (
                <form onSubmit={handleCheckout} className="space-y-4">
                  <div className="space-y-2.5">
                    {cart.map((item) => (
                      <div
                        key={item.item_id}
                        className="flex items-center justify-between rounded-xl bg-slate-50 p-2.5 text-xs"
                      >
                        <div className="min-w-0 pr-2">
                          <p className="truncate font-semibold text-slate-800">
                            {item.name}
                          </p>
                          <p className="text-slate-500">
                            ₹{(item.price * item.quantity).toFixed(2)}
                          </p>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => updateCartQty(item.item_id, -1)}
                            className="rounded-md border border-slate-200 bg-white p-1 hover:bg-slate-100"
                          >
                            <Minus className="h-3 w-3" />
                          </button>
                          <span className="w-5 text-center font-semibold">
                            {item.quantity}
                          </span>
                          <button
                            type="button"
                            onClick={() => updateCartQty(item.item_id, 1)}
                            className="rounded-md border border-slate-200 bg-white p-1 hover:bg-slate-100"
                          >
                            <Plus className="h-3 w-3" />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      Delivery Address
                    </label>
                    <input
                      type="text"
                      required
                      value={deliveryAddress}
                      onChange={(e) => setDeliveryAddress(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-brand-500 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      Cooking / Delivery Notes
                    </label>
                    <input
                      type="text"
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                      placeholder="e.g. Ring doorbell once"
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-brand-500 focus:outline-none"
                    />
                  </div>

                  <div className="flex items-center justify-between border-t border-slate-100 pt-3 text-sm font-bold text-slate-900">
                    <span>Total</span>
                    <span>₹{cartTotal.toFixed(2)}</span>
                  </div>

                  <button
                    type="submit"
                    disabled={placing}
                    className="w-full rounded-xl bg-brand-500 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-600 disabled:opacity-60"
                  >
                    {placing ? "Placing Order..." : "Place Order"}
                  </button>
                </form>
              )}
            </div>
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          {orders.length === 0 ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
              You have not placed any orders yet.
            </div>
          ) : (
            orders.map((order) => (
              <div
                key={order.order_id}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2.5">
                      <h3 className="font-bold text-slate-900">
                        {order.restaurant_name}
                      </h3>
                      <StatusBadge status={order.status} />
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      Order #{order.order_id} · Deliver to:{" "}
                      {order.delivery_address}
                    </p>
                    {order.delivery_partner_name && (
                      <p className="mt-0.5 text-xs font-medium text-indigo-600">
                        Rider: {order.delivery_partner_name}
                      </p>
                    )}
                  </div>
                  <div className="text-right">
                    <p className="text-base font-bold text-slate-900">
                      ₹{order.total_amount.toFixed(2)}
                    </p>
                    {(order.status === "PLACED" ||
                      order.status === "CONFIRMED") && (
                      <button
                        type="button"
                        onClick={() => handleCancelOrder(order.order_id)}
                        className="mt-1 text-xs font-semibold text-rose-600 hover:underline"
                      >
                        Cancel Order
                      </button>
                    )}
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap gap-2">
                  {order.items.map((item) => (
                    <span
                      key={item.item_id}
                      className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs text-slate-700"
                    >
                      {item.quantity}× {item.name}
                    </span>
                  ))}
                </div>

                <p className="mt-3 text-xs font-medium text-slate-600">
                  Live update: {order.tracking_note}
                </p>

                <OrderTimeline status={order.status} />
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

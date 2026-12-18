import { ChefHat, Plus, RefreshCw, Trash2 } from "lucide-react";
import { useCallback, useState } from "react";
import { apiRequest } from "../api/client";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { useOrderStream } from "../hooks/useOrderStream";

const NEXT_ACTION = {
  PLACED: { next: "CONFIRMED", label: "Confirm Order" },
  CONFIRMED: { next: "PREPARING", label: "Start Preparing" },
  PREPARING: { next: "READY_FOR_PICKUP", label: "Mark Ready for Pickup" },
};

export default function RestaurantDashboard({ onNotificationsUpdate }) {
  const { user } = useAuth();
  const [tab, setTab] = useState("orders");
  const [restaurant, setRestaurant] = useState(null);
  const [orders, setOrders] = useState([]);
  const [error, setError] = useState("");

  // Menu form state
  const [itemName, setItemName] = useState("");
  const [itemDesc, setItemDesc] = useState("");
  const [itemPrice, setItemPrice] = useState("");
  const [itemCategory, setItemCategory] = useState("Mains");

  const loadData = useCallback(async () => {
    if (!user?.restaurant_id) return;
    try {
      const [restData, ordData, notifData] = await Promise.all([
        apiRequest(`/restaurants/${user.restaurant_id}`),
        apiRequest("/orders"),
        apiRequest("/orders/notifications"),
      ]);
      setRestaurant(restData.restaurant);
      setOrders(ordData.orders || []);
      if (onNotificationsUpdate) {
        onNotificationsUpdate(notifData.notifications || []);
      }
    } catch (err) {
      setError(err.message);
    }
  }, [user?.restaurant_id, onNotificationsUpdate]);

  useOrderStream(loadData);

  async function handleStatusUpdate(orderId, nextStatus) {
    setError("");
    try {
      await apiRequest(`/orders/${orderId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      });
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAddMenuItem(e) {
    e.preventDefault();
    setError("");
    try {
      await apiRequest(`/restaurants/${user.restaurant_id}/menu`, {
        method: "POST",
        body: JSON.stringify({
          name: itemName,
          description: itemDesc,
          price: Number(itemPrice),
          category: itemCategory,
        }),
      });
      setItemName("");
      setItemDesc("");
      setItemPrice("");
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleToggleAvailability(item) {
    setError("");
    try {
      await apiRequest(
        `/restaurants/${user.restaurant_id}/menu/${item.item_id}`,
        {
          method: "PATCH",
          body: JSON.stringify({ is_available: !item.is_available }),
        }
      );
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteItem(itemId) {
    setError("");
    try {
      await apiRequest(
        `/restaurants/${user.restaurant_id}/menu/${itemId}`,
        { method: "DELETE" }
      );
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <ChefHat className="h-6 w-6 text-brand-500" />
            <h1 className="text-2xl font-bold text-slate-900">
              {restaurant?.name || "Kitchen Dashboard"}
            </h1>
          </div>
          <p className="text-sm text-slate-500">
            Manage incoming customer orders and publish live menu updates.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex rounded-xl border border-slate-200 bg-white p-1">
            <button
              type="button"
              onClick={() => setTab("orders")}
              className={`rounded-lg px-4 py-1.5 text-xs font-semibold transition ${
                tab === "orders"
                  ? "bg-brand-500 text-white"
                  : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              Order Queue ({orders.length})
            </button>
            <button
              type="button"
              onClick={() => setTab("menu")}
              className={`rounded-lg px-4 py-1.5 text-xs font-semibold transition ${
                tab === "menu"
                  ? "bg-brand-500 text-white"
                  : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              Menu Manager ({restaurant?.menu?.length || 0})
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

      {tab === "orders" ? (
        <div className="grid gap-4 md:grid-cols-2">
          {orders.length === 0 ? (
            <div className="col-span-2 rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
              No incoming orders right now.
            </div>
          ) : (
            orders.map((order) => {
              const action = NEXT_ACTION[order.status];
              return (
                <div
                  key={order.order_id}
                  className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-xs font-semibold text-slate-400">
                          #{order.order_id}
                        </p>
                        <h3 className="font-bold text-slate-900">
                          {order.customer_name}
                        </h3>
                      </div>
                      <StatusBadge status={order.status} />
                    </div>

                    <p className="mt-1 text-xs text-slate-500">
                      Address: {order.delivery_address}
                    </p>
                    {order.notes && (
                      <p className="mt-1 rounded-lg bg-amber-50 px-2.5 py-1 text-xs text-amber-800">
                        Note: {order.notes}
                      </p>
                    )}

                    <ul className="mt-3 space-y-1 border-t border-slate-100 pt-3 text-xs text-slate-700">
                      {order.items.map((item) => (
                        <li
                          key={item.item_id}
                          className="flex justify-between"
                        >
                          <span>
                            {item.quantity}× {item.name}
                          </span>
                          <span className="font-semibold">
                            ₹{(item.unit_price * item.quantity).toFixed(2)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                    <span className="text-sm font-bold text-slate-900">
                      Total: ₹{order.total_amount.toFixed(2)}
                    </span>
                    <div className="flex items-center gap-2">
                      {(order.status === "PLACED" ||
                        order.status === "CONFIRMED") && (
                        <button
                          type="button"
                          onClick={() =>
                            handleStatusUpdate(order.order_id, "CANCELLED")
                          }
                          className="rounded-lg border border-rose-200 px-3 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-50"
                        >
                          Reject
                        </button>
                      )}
                      {action && (
                        <button
                          type="button"
                          onClick={() =>
                            handleStatusUpdate(order.order_id, action.next)
                          }
                          className="rounded-lg bg-brand-500 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-brand-600"
                        >
                          {action.label}
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <form
            onSubmit={handleAddMenuItem}
            className="h-fit space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <Plus className="h-4 w-4 text-brand-500" />
              Add Menu Item
            </h2>
            <input
              type="text"
              required
              value={itemName}
              onChange={(e) => setItemName(e.target.value)}
              placeholder="Dish name"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
            />
            <textarea
              rows={2}
              value={itemDesc}
              onChange={(e) => setItemDesc(e.target.value)}
              placeholder="Short description"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                type="number"
                required
                min={1}
                step="0.01"
                value={itemPrice}
                onChange={(e) => setItemPrice(e.target.value)}
                placeholder="Price (₹)"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
              />
              <input
                type="text"
                value={itemCategory}
                onChange={(e) => setItemCategory(e.target.value)}
                placeholder="Category"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              className="w-full rounded-xl bg-brand-500 py-2.5 text-sm font-semibold text-white hover:bg-brand-600"
            >
              Add to Menu
            </button>
          </form>

          <div className="space-y-3 lg:col-span-2">
            {(restaurant?.menu || []).map((item) => (
              <div
                key={item.item_id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="font-bold text-slate-900">{item.name}</h3>
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                      {item.category}
                    </span>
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

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleToggleAvailability(item)}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                      item.is_available
                        ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                        : "border-slate-200 bg-slate-100 text-slate-600"
                    }`}
                  >
                    {item.is_available ? "Available" : "Sold Out"}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteItem(item.item_id)}
                    className="rounded-lg border border-rose-200 p-2 text-rose-600 hover:bg-rose-50"
                    title="Delete item"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

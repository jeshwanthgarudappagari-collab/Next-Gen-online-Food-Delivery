import { Bike, CheckCircle2, MapPin, Navigation, RefreshCw } from "lucide-react";
import { useCallback, useState } from "react";
import { apiRequest } from "../api/client";
import StatusBadge from "../components/StatusBadge";
import { useOrderStream } from "../hooks/useOrderStream";

const DELIVERY_NEXT = {
  READY_FOR_PICKUP: { next: "PICKED_UP", label: "Confirm Pickup" },
  PICKED_UP: { next: "OUT_FOR_DELIVERY", label: "Start Delivery" },
  OUT_FOR_DELIVERY: { next: "DELIVERED", label: "Mark Delivered" },
};

export default function DeliveryDashboard({ onNotificationsUpdate }) {
  const [available, setAvailable] = useState([]);
  const [myDeliveries, setMyDeliveries] = useState([]);
  const [noteInputs, setNoteInputs] = useState({});
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    try {
      const [availData, myData, notifData] = await Promise.all([
        apiRequest("/delivery/available"),
        apiRequest("/orders"),
        apiRequest("/orders/notifications"),
      ]);
      setAvailable(availData.orders || []);
      setMyDeliveries(myData.orders || []);
      if (onNotificationsUpdate) {
        onNotificationsUpdate(notifData.notifications || []);
      }
    } catch (err) {
      setError(err.message);
    }
  }, [onNotificationsUpdate]);

  useOrderStream(loadData);

  async function handleClaim(orderId) {
    setError("");
    try {
      await apiRequest(`/delivery/${orderId}/claim`, { method: "POST" });
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAdvance(orderId, nextStatus) {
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

  async function handleSendNote(orderId) {
    const note = (noteInputs[orderId] || "").trim();
    if (!note) return;
    setError("");
    try {
      await apiRequest(`/delivery/${orderId}/location`, {
        method: "PATCH",
        body: JSON.stringify({ tracking_note: note }),
      });
      setNoteInputs((prev) => ({ ...prev, [orderId]: "" }));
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
            <Bike className="h-6 w-6 text-brand-500" />
            <h1 className="text-2xl font-bold text-slate-900">
              Delivery Partner Console
            </h1>
          </div>
          <p className="text-sm text-slate-500">
            Claim ready orders from partner restaurants and broadcast live
            delivery progress.
          </p>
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

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="space-y-3">
          <h2 className="text-base font-bold text-slate-900">
            Available Pickups ({available.length})
          </h2>
          {available.length === 0 ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-400">
              No orders waiting for pickup right now.
            </div>
          ) : (
            available.map((order) => (
              <div
                key={order.order_id}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-bold text-slate-900">
                      {order.restaurant_name}
                    </h3>
                    <p className="text-xs text-slate-500">
                      Order #{order.order_id} · Customer: {order.customer_name}
                    </p>
                  </div>
                  <StatusBadge status={order.status} />
                </div>

                <p className="mt-2 flex items-center gap-1.5 text-xs text-slate-600">
                  <MapPin className="h-3.5 w-3.5 text-brand-500" />
                  Drop-off: {order.delivery_address}
                </p>

                <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                  <span className="text-sm font-bold text-slate-900">
                    Order Value: ₹{order.total_amount.toFixed(2)}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleClaim(order.order_id)}
                    className="rounded-xl bg-brand-500 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-600"
                  >
                    Claim Delivery
                  </button>
                </div>
              </div>
            ))
          )}
        </section>

        <section className="space-y-3">
          <h2 className="text-base font-bold text-slate-900">
            My Active & Completed Deliveries ({myDeliveries.length})
          </h2>
          {myDeliveries.length === 0 ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-400">
              Claim an available pickup to start delivering.
            </div>
          ) : (
            myDeliveries.map((order) => {
              const nextStep = DELIVERY_NEXT[order.status];
              return (
                <div
                  key={order.order_id}
                  className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-bold text-slate-900">
                        {order.restaurant_name} → {order.customer_name}
                      </h3>
                      <p className="text-xs text-slate-500">
                        #{order.order_id} · {order.delivery_address}
                      </p>
                    </div>
                    <StatusBadge status={order.status} />
                  </div>

                  <p className="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-700">
                    Current update: {order.tracking_note}
                  </p>

                  {order.status !== "DELIVERED" &&
                    order.status !== "CANCELLED" && (
                      <div className="mt-3 flex gap-2">
                        <input
                          type="text"
                          value={noteInputs[order.order_id] || ""}
                          onChange={(e) =>
                            setNoteInputs((prev) => ({
                              ...prev,
                              [order.order_id]: e.target.value,
                            }))
                          }
                          placeholder="Live ETA / location note (e.g. 5 mins away)"
                          className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs focus:border-brand-500 focus:outline-none"
                        />
                        <button
                          type="button"
                          onClick={() => handleSendNote(order.order_id)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                        >
                          <Navigation className="h-3 w-3" />
                          Update
                        </button>
                      </div>
                    )}

                  <div className="mt-4 flex items-center justify-end border-t border-slate-100 pt-3">
                    {nextStep ? (
                      <button
                        type="button"
                        onClick={() =>
                          handleAdvance(order.order_id, nextStep.next)
                        }
                        className="rounded-xl bg-brand-500 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-600"
                      >
                        {nextStep.label}
                      </button>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-600">
                        <CheckCircle2 className="h-4 w-4" />
                        Completed
                      </span>
                    )}
                  </div>
                </div>
              );
            })
          )}
        </section>
      </div>
    </div>
  );
}

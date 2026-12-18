from flask import Blueprint, current_app, g, request

from ..auth import require_auth

delivery_bp = Blueprint("delivery", __name__, url_prefix="/api/delivery")


@delivery_bp.get("/available")
@require_auth(roles={"delivery"})
def list_available_deliveries():
    """List orders ready for pickup that have not been claimed yet."""
    store = current_app.extensions["store"]
    orders = store.list_available_deliveries()
    return {"orders": orders}, 200


@delivery_bp.post("/<order_id>/claim")
@require_auth(roles={"delivery"})
def claim_delivery(order_id: str):
    """Assign an available READY_FOR_PICKUP order to the authenticated delivery partner."""
    store = current_app.extensions["store"]
    updated, error_code = store.claim_order(
        order_id,
        rider_id=g.current_user["user_id"],
        rider_name=g.current_user["name"],
    )
    if error_code == "NOT_FOUND":
        return {"error": "Order not found"}, 404
    if error_code == "INVALID_STATUS":
        return {"error": "Only READY_FOR_PICKUP orders can be claimed"}, 409
    if error_code == "ALREADY_CLAIMED":
        return {"error": "Order has already been claimed by another rider"}, 409

    notifier = current_app.extensions["notifier"]
    notif = notifier.notify_order_event(
        order=updated,
        event_type="DELIVERY_ASSIGNED",
        recipient_role="customer",
        message=f"Delivery partner {g.current_user['name']} assigned to order {order_id}.",
    )
    current_app.extensions["event_bus"].publish("DELIVERY_ASSIGNED", updated, notif)

    return {"order": updated}, 200


@delivery_bp.patch("/<order_id>/location")
@require_auth(roles={"delivery"})
def update_delivery_note(order_id: str):
    """Update live tracking note / ETA message for an active delivery."""
    payload = request.get_json(silent=True) or {}
    tracking_note = (payload.get("tracking_note") or "").strip()
    if not tracking_note:
        return {"error": "tracking_note is required"}, 400

    store = current_app.extensions["store"]
    order = store.get_order(order_id)
    if not order:
        return {"error": "Order not found"}, 404
    if order.get("delivery_partner_id") != g.current_user["user_id"]:
        return {"error": "You can only update tracking on your assigned orders"}, 403

    updated = store.update_order(order_id, {"tracking_note": tracking_note})
    current_app.extensions["event_bus"].publish("DELIVERY_NOTE_UPDATED", updated)
    return {"order": updated}, 200

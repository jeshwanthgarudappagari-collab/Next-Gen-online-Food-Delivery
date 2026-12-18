import json
import queue

from flask import Blueprint, Response, current_app, g, request, stream_with_context

from ..auth import require_auth

orders_bp = Blueprint("orders", __name__, url_prefix="/api/orders")

RESTAURANT_TRANSITIONS = {
    "PLACED": {"CONFIRMED", "CANCELLED"},
    "CONFIRMED": {"PREPARING", "CANCELLED"},
    "PREPARING": {"READY_FOR_PICKUP"},
}

DELIVERY_TRANSITIONS = {
    "READY_FOR_PICKUP": {"PICKED_UP"},
    "PICKED_UP": {"OUT_FOR_DELIVERY"},
    "OUT_FOR_DELIVERY": {"DELIVERED"},
}

CUSTOMER_TRANSITIONS = {
    "PLACED": {"CANCELLED"},
    "CONFIRMED": {"CANCELLED"},
}

ROLE_ALLOWED_TARGETS = {
    "customer": {"CANCELLED"},
    "restaurant": {"CONFIRMED", "PREPARING", "READY_FOR_PICKUP", "CANCELLED"},
    "delivery": {"PICKED_UP", "OUT_FOR_DELIVERY", "DELIVERED"},
}

STATUS_DEFAULT_NOTES = {
    "CONFIRMED": "Restaurant accepted your order",
    "PREPARING": "Kitchen is preparing your meal",
    "READY_FOR_PICKUP": "Order packed and waiting for delivery partner",
    "PICKED_UP": "Delivery partner picked up your order",
    "OUT_FOR_DELIVERY": "Rider is on the way to your address",
    "DELIVERED": "Order delivered. Enjoy your meal!",
    "CANCELLED": "Order was cancelled",
}


def can_user_view_order(user: dict, order: dict) -> bool:
    role = user["role"]
    if role == "customer":
        return order["customer_id"] == user["user_id"]
    if role == "restaurant":
        return order["restaurant_id"] == user.get("restaurant_id")
    if role == "delivery":
        return (
            order.get("delivery_partner_id") == user["user_id"]
            or (
                order["status"] == "READY_FOR_PICKUP"
                and not order.get("delivery_partner_id")
            )
        )
    return False


@orders_bp.get("")
@require_auth()
def list_orders():
    """List orders scoped to the authenticated user's role."""
    store = current_app.extensions["store"]
    orders = store.list_orders_for_user(g.current_user)
    return {"orders": orders}, 200


@orders_bp.get("/notifications")
@require_auth()
def list_notifications():
    """List recent order event notifications."""
    store = current_app.extensions["store"]
    notifications = store.list_notifications(limit=25)
    return {"notifications": notifications}, 200


@orders_bp.get("/stream")
@require_auth(allow_query_token=True)
def stream_order_events():
    """Server-Sent Events stream for real-time role-scoped order synchronization."""
    user = dict(g.current_user)
    event_bus = current_app.extensions["event_bus"]

    def generate():
        sub_id, sub_queue = event_bus.subscribe()
        try:
            yield f"event: connected\ndata: {json.dumps({'status': 'connected', 'role': user['role']})}\n\n"
            while True:
                try:
                    event = sub_queue.get(timeout=15)
                except queue.Empty:
                    yield ": keepalive\n\n"
                    continue

                order = event["order"]
                event_type = event["event_type"]
                if can_user_view_order(user, order):
                    yield f"event: order_event\ndata: {json.dumps(event)}\n\n"
                elif user["role"] == "delivery" and event_type == "DELIVERY_ASSIGNED":
                    # Notify other riders to drop the newly claimed pickup from available list
                    sync_notice = {
                        "event_type": "DELIVERY_POOL_UPDATED",
                        "order_id": order["order_id"],
                    }
                    yield f"event: order_event\ndata: {json.dumps(sync_notice)}\n\n"
        finally:
            event_bus.unsubscribe(sub_id)

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@orders_bp.get("/<order_id>")
@require_auth()
def get_order(order_id: str):
    """Fetch a single order if authorized."""
    store = current_app.extensions["store"]
    order = store.get_order(order_id)
    if not order:
        return {"error": "Order not found"}, 404
    if not can_user_view_order(g.current_user, order):
        return {"error": "You do not have access to this order"}, 403
    return {"order": order}, 200


@orders_bp.post("")
@require_auth(roles={"customer"})
def create_order():
    """Place a new food order as a customer."""
    payload = request.get_json(silent=True) or {}
    restaurant_id = (payload.get("restaurant_id") or "").strip()
    delivery_address = (payload.get("delivery_address") or "").strip()
    requested_items = payload.get("items") or []
    notes = (payload.get("notes") or "").strip()

    if not restaurant_id or not delivery_address or not requested_items:
        return {
            "error": "restaurant_id, delivery_address, and at least one item are required"
        }, 400

    store = current_app.extensions["store"]
    restaurant = store.get_restaurant(restaurant_id)
    if not restaurant:
        return {"error": "Restaurant not found"}, 404

    menu_by_id = {item["item_id"]: item for item in restaurant["menu"]}
    order_items = []
    total_amount = 0.0

    for entry in requested_items:
        item_id = entry.get("item_id")
        try:
            quantity = int(entry.get("quantity", 1))
        except (TypeError, ValueError):
            return {"error": "Item quantity must be an integer"}, 400

        if quantity <= 0:
            return {"error": "Item quantity must be at least 1"}, 400

        menu_item = menu_by_id.get(item_id)
        if not menu_item or not menu_item.get("is_available", True):
            return {"error": f"Menu item '{item_id}' is unavailable"}, 400

        line_total = menu_item["price"] * quantity
        total_amount += line_total
        order_items.append(
            {
                "item_id": menu_item["item_id"],
                "name": menu_item["name"],
                "quantity": quantity,
                "unit_price": menu_item["price"],
            }
        )

    order = store.create_order(
        {
            "customer_id": g.current_user["user_id"],
            "customer_name": g.current_user["name"],
            "restaurant_id": restaurant["restaurant_id"],
            "restaurant_name": restaurant["name"],
            "delivery_partner_id": None,
            "delivery_partner_name": None,
            "delivery_address": delivery_address,
            "notes": notes,
            "items": order_items,
            "total_amount": round(total_amount, 2),
            "status": "PLACED",
            "tracking_note": "Order placed, waiting for restaurant confirmation",
        }
    )

    notifier = current_app.extensions["notifier"]
    notif = notifier.notify_order_event(
        order=order,
        event_type="ORDER_PLACED",
        recipient_role="restaurant",
        message=f"New order {order['order_id']} received from {order['customer_name']} ({restaurant['name']}).",
    )
    current_app.extensions["event_bus"].publish("ORDER_PLACED", order, notif)

    return {"order": order}, 201


@orders_bp.patch("/<order_id>/status")
@require_auth()
def update_order_status(order_id: str):
    """Advance or cancel an order status according to role permissions."""
    payload = request.get_json(silent=True) or {}
    new_status = (payload.get("status") or "").strip().upper()
    custom_note = (payload.get("tracking_note") or "").strip()

    if not new_status:
        return {"error": "Target status is required"}, 400

    store = current_app.extensions["store"]
    order = store.get_order(order_id)
    if not order:
        return {"error": "Order not found"}, 404

    user = g.current_user
    role = user["role"]
    current_status = order["status"]

    if role == "restaurant":
        if order["restaurant_id"] != user.get("restaurant_id"):
            return {"error": "You can only update orders for your restaurant"}, 403
        allowed = RESTAURANT_TRANSITIONS.get(current_status, set())
    elif role == "delivery":
        if order.get("delivery_partner_id") != user["user_id"]:
            return {"error": "Claim this order before updating delivery status"}, 403
        allowed = DELIVERY_TRANSITIONS.get(current_status, set())
    elif role == "customer":
        if order["customer_id"] != user["user_id"]:
            return {"error": "You can only cancel your own orders"}, 403
        allowed = CUSTOMER_TRANSITIONS.get(current_status, set())
    else:
        allowed = set()

    if new_status not in ROLE_ALLOWED_TARGETS.get(role, set()):
        return {
            "error": f"Role '{role}' is not permitted to set status '{new_status}'"
        }, 403

    if new_status not in allowed:
        return {
            "error": f"Invalid transition from '{current_status}' to '{new_status}' for role '{role}'"
        }, 409

    tracking_note = custom_note or STATUS_DEFAULT_NOTES.get(new_status, new_status)
    updated = store.update_order(
        order_id, {"status": new_status, "tracking_note": tracking_note}
    )

    notifier = current_app.extensions["notifier"]
    recipient = "delivery" if new_status == "READY_FOR_PICKUP" else "customer"
    event_type = f"ORDER_{new_status}"
    notif = notifier.notify_order_event(
        order=updated,
        event_type=event_type,
        recipient_role=recipient,
        message=f"Order {order_id} is now {new_status.replace('_', ' ').title()}: {tracking_note}",
    )
    current_app.extensions["event_bus"].publish(event_type, updated, notif)

    return {"order": updated}, 200

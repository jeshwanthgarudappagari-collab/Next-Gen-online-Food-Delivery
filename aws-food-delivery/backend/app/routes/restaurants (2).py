from flask import Blueprint, current_app, g, request

from ..auth import require_auth

restaurants_bp = Blueprint("restaurants", __name__, url_prefix="/api/restaurants")


@restaurants_bp.get("")
def list_restaurants():
    """List all restaurants with summary details."""
    store = current_app.extensions["store"]
    restaurants = store.list_restaurants()
    return {"restaurants": restaurants}, 200


@restaurants_bp.get("/<restaurant_id>")
def get_restaurant(restaurant_id: str):
    """Fetch a single restaurant and its menu."""
    store = current_app.extensions["store"]
    restaurant = store.get_restaurant(restaurant_id)
    if not restaurant:
        return {"error": "Restaurant not found"}, 404
    return {"restaurant": restaurant}, 200


@restaurants_bp.post("/<restaurant_id>/menu")
@require_auth(roles={"restaurant"})
def add_menu_item(restaurant_id: str):
    """Add a new menu item to the authenticated restaurant owner's menu."""
    if g.current_user.get("restaurant_id") != restaurant_id:
        return {"error": "You can only manage your own restaurant menu"}, 403

    payload = request.get_json(silent=True) or {}
    name = (payload.get("name") or "").strip()
    price = payload.get("price")

    if not name or price is None:
        return {"error": "Item name and price are required"}, 400
    try:
        numeric_price = float(price)
        if numeric_price <= 0:
            raise ValueError("Price must be positive")
    except (TypeError, ValueError):
        return {"error": "Price must be a positive number"}, 400

    store = current_app.extensions["store"]
    item = store.add_menu_item(restaurant_id, payload)
    if not item:
        return {"error": "Restaurant not found"}, 404
    return {"item": item}, 201


@restaurants_bp.patch("/<restaurant_id>/menu/<item_id>")
@require_auth(roles={"restaurant"})
def update_menu_item(restaurant_id: str, item_id: str):
    """Update an existing menu item's fields or availability."""
    if g.current_user.get("restaurant_id") != restaurant_id:
        return {"error": "You can only manage your own restaurant menu"}, 403

    payload = request.get_json(silent=True) or {}
    if "price" in payload:
        try:
            if float(payload["price"]) <= 0:
                raise ValueError("Price must be positive")
        except (TypeError, ValueError):
            return {"error": "Price must be a positive number"}, 400

    store = current_app.extensions["store"]
    item = store.update_menu_item(restaurant_id, item_id, payload)
    if not item:
        return {"error": "Menu item not found"}, 404
    return {"item": item}, 200


@restaurants_bp.delete("/<restaurant_id>/menu/<item_id>")
@require_auth(roles={"restaurant"})
def delete_menu_item(restaurant_id: str, item_id: str):
    """Delete a menu item from the restaurant's menu."""
    if g.current_user.get("restaurant_id") != restaurant_id:
        return {"error": "You can only manage your own restaurant menu"}, 403

    store = current_app.extensions["store"]
    deleted = store.delete_menu_item(restaurant_id, item_id)
    if not deleted:
        return {"error": "Menu item not found"}, 404
    return {"deleted": True, "item_id": item_id}, 200

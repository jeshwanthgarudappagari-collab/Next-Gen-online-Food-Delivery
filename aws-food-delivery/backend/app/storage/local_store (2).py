from __future__ import annotations

import copy
import json
import threading
import uuid
from pathlib import Path

from ..auth import hash_password
from .seed_data import build_seed_data, utc_now_iso


class LocalStore:
    """Thread-safe local JSON/in-memory repository mimicking DynamoDB entity tables."""

    def __init__(self, db_path: str | None = None):
        self._lock = threading.RLock()
        self._db_path = Path(db_path) if db_path else None
        self._data = self._load_or_seed()

    def _load_or_seed(self) -> dict:
        if self._db_path and self._db_path.exists():
            with self._db_path.open("r", encoding="utf-8") as fh:
                return json.load(fh)
        data = self._build_seed_data()
        self._persist(data)
        return data

    def _persist(self, data: dict | None = None) -> None:
        if not self._db_path:
            return
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        payload = data if data is not None else self._data
        with self._db_path.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)

    def _build_seed_data(self) -> dict:
        return build_seed_data()

    # --- Users ---
    def get_user_by_email(self, email: str) -> dict | None:
        normalized = email.strip().lower()
        with self._lock:
            for user in self._data["users"].values():
                if user["email"].lower() == normalized:
                    return copy.deepcopy(user)
        return None

    def get_user_by_id(self, user_id: str) -> dict | None:
        with self._lock:
            user = self._data["users"].get(user_id)
            return copy.deepcopy(user) if user else None

    def create_user(
        self,
        *,
        name: str,
        email: str,
        password: str,
        role: str,
        phone: str = "",
        restaurant_name: str | None = None,
        restaurant_cuisine: str | None = None,
        restaurant_address: str | None = None,
    ) -> dict:
        with self._lock:
            if self.get_user_by_email(email):
                raise ValueError("An account with this email already exists")

            user_id = f"usr-{uuid.uuid4().hex[:8]}"
            now = utc_now_iso()
            restaurant_id = None

            if role == "restaurant":
                restaurant_id = f"rest-{uuid.uuid4().hex[:8]}"
                self._data["restaurants"][restaurant_id] = {
                    "restaurant_id": restaurant_id,
                    "owner_id": user_id,
                    "name": (restaurant_name or f"{name}'s Kitchen").strip(),
                    "cuisine": (restaurant_cuisine or "Multi-Cuisine").strip(),
                    "rating": 4.5,
                    "eta_minutes": 30,
                    "address": (restaurant_address or "Main Street").strip(),
                    "is_open": True,
                    "menu": [],
                }

            user = {
                "user_id": user_id,
                "name": name.strip(),
                "email": email.strip().lower(),
                "phone": phone.strip(),
                "role": role,
                "restaurant_id": restaurant_id,
                "password_hash": hash_password(password),
                "created_at": now,
            }
            self._data["users"][user_id] = user
            self._persist()
            return copy.deepcopy(user)

    # --- Restaurants & Menus ---
    def list_restaurants(self) -> list[dict]:
        with self._lock:
            return copy.deepcopy(list(self._data["restaurants"].values()))

    def get_restaurant(self, restaurant_id: str) -> dict | None:
        with self._lock:
            restaurant = self._data["restaurants"].get(restaurant_id)
            return copy.deepcopy(restaurant) if restaurant else None

    def add_menu_item(self, restaurant_id: str, item_data: dict) -> dict | None:
        with self._lock:
            restaurant = self._data["restaurants"].get(restaurant_id)
            if not restaurant:
                return None
            new_item = {
                "item_id": f"item-{uuid.uuid4().hex[:8]}",
                "name": item_data["name"].strip(),
                "description": item_data.get("description", "").strip(),
                "price": round(float(item_data["price"]), 2),
                "category": item_data.get("category", "Mains").strip() or "Mains",
                "is_available": bool(item_data.get("is_available", True)),
            }
            restaurant["menu"].append(new_item)
            self._persist()
            return copy.deepcopy(new_item)

    def update_menu_item(
        self, restaurant_id: str, item_id: str, updates: dict
    ) -> dict | None:
        with self._lock:
            restaurant = self._data["restaurants"].get(restaurant_id)
            if not restaurant:
                return None
            for item in restaurant["menu"]:
                if item["item_id"] == item_id:
                    if "name" in updates:
                        item["name"] = str(updates["name"]).strip()
                    if "description" in updates:
                        item["description"] = str(updates["description"]).strip()
                    if "price" in updates:
                        item["price"] = round(float(updates["price"]), 2)
                    if "category" in updates:
                        item["category"] = str(updates["category"]).strip()
                    if "is_available" in updates:
                        item["is_available"] = bool(updates["is_available"])
                    self._persist()
                    return copy.deepcopy(item)
            return None

    def delete_menu_item(self, restaurant_id: str, item_id: str) -> bool:
        with self._lock:
            restaurant = self._data["restaurants"].get(restaurant_id)
            if not restaurant:
                return False
            original_len = len(restaurant["menu"])
            restaurant["menu"] = [
                item for item in restaurant["menu"] if item["item_id"] != item_id
            ]
            if len(restaurant["menu"]) == original_len:
                return False
            self._persist()
            return True

    # --- Orders ---
    def create_order(self, order_data: dict) -> dict:
        with self._lock:
            order_id = f"ord-{uuid.uuid4().hex[:8]}"
            now = utc_now_iso()
            order = {
                **order_data,
                "order_id": order_id,
                "created_at": now,
                "updated_at": now,
            }
            self._data["orders"][order_id] = order
            self._persist()
            return copy.deepcopy(order)

    def get_order(self, order_id: str) -> dict | None:
        with self._lock:
            order = self._data["orders"].get(order_id)
            return copy.deepcopy(order) if order else None

    def list_orders_for_user(self, user: dict) -> list[dict]:
        role = user["role"]
        with self._lock:
            orders = list(self._data["orders"].values())
            if role == "customer":
                filtered = [o for o in orders if o["customer_id"] == user["user_id"]]
            elif role == "restaurant":
                filtered = [
                    o for o in orders if o["restaurant_id"] == user.get("restaurant_id")
                ]
            elif role == "delivery":
                filtered = [
                    o
                    for o in orders
                    if o.get("delivery_partner_id") == user["user_id"]
                ]
            else:
                filtered = []
            filtered.sort(key=lambda o: o["created_at"], reverse=True)
            return copy.deepcopy(filtered)

    def list_available_deliveries(self) -> list[dict]:
        with self._lock:
            available = [
                o
                for o in self._data["orders"].values()
                if o["status"] == "READY_FOR_PICKUP"
                and not o.get("delivery_partner_id")
            ]
            available.sort(key=lambda o: o["created_at"], reverse=True)
            return copy.deepcopy(available)

    def claim_order(
        self, order_id: str, rider_id: str, rider_name: str
    ) -> tuple[dict | None, str | None]:
        """Atomically assign an unclaimed READY_FOR_PICKUP order to a rider."""
        with self._lock:
            order = self._data["orders"].get(order_id)
            if not order:
                return None, "NOT_FOUND"
            if order["status"] != "READY_FOR_PICKUP":
                return None, "INVALID_STATUS"
            if order.get("delivery_partner_id"):
                return None, "ALREADY_CLAIMED"
            order["delivery_partner_id"] = rider_id
            order["delivery_partner_name"] = rider_name
            order["tracking_note"] = (
                f"Rider {rider_name} assigned and heading to restaurant"
            )
            order["updated_at"] = utc_now_iso()
            self._persist()
            return copy.deepcopy(order), None

    def update_order(self, order_id: str, updates: dict) -> dict | None:
        with self._lock:
            order = self._data["orders"].get(order_id)
            if not order:
                return None
            order.update(updates)
            order["updated_at"] = utc_now_iso()
            self._persist()
            return copy.deepcopy(order)

    # --- Notifications ---
    def add_notification(self, notification: dict) -> dict:
        with self._lock:
            entry = {
                "notification_id": f"notif-{uuid.uuid4().hex[:8]}",
                "created_at": utc_now_iso(),
                **notification,
            }
            self._data["notifications"].insert(0, entry)
            self._data["notifications"] = self._data["notifications"][:100]
            self._persist()
            return copy.deepcopy(entry)

    def list_notifications(self, limit: int = 20) -> list[dict]:
        with self._lock:
            return copy.deepcopy(self._data["notifications"][:limit])

from __future__ import annotations

from datetime import datetime, timezone

from ..auth import hash_password


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def build_seed_data() -> dict:
    """Build initial demo users, restaurants, orders, and notifications."""
    now = utc_now_iso()
    users = {
        "usr-cust-1": {
            "user_id": "usr-cust-1",
            "name": "Aarav Sharma",
            "email": "customer@example.com",
            "phone": "+91-9876543210",
            "role": "customer",
            "restaurant_id": None,
            "password_hash": hash_password("Demo@123"),
            "created_at": now,
        },
        "usr-rest-1": {
            "user_id": "usr-rest-1",
            "name": "Meera Nair",
            "email": "restaurant@example.com",
            "phone": "+91-9876501122",
            "role": "restaurant",
            "restaurant_id": "rest-1",
            "password_hash": hash_password("Demo@123"),
            "created_at": now,
        },
        "usr-deliv-1": {
            "user_id": "usr-deliv-1",
            "name": "Rohan Verma",
            "email": "rider@example.com",
            "phone": "+91-9876599887",
            "role": "delivery",
            "restaurant_id": None,
            "password_hash": hash_password("Demo@123"),
            "created_at": now,
        },
    }

    restaurants = {
        "rest-1": {
            "restaurant_id": "rest-1",
            "owner_id": "usr-rest-1",
            "name": "Spice Garden Kitchen",
            "cuisine": "North Indian & Tandoor",
            "rating": 4.7,
            "eta_minutes": 28,
            "address": "12 MG Road, Indiranagar",
            "is_open": True,
            "menu": [
                {
                    "item_id": "item-101",
                    "name": "Paneer Tikka Bowl",
                    "description": "Char-grilled cottage cheese over saffron jeera rice with mint chutney.",
                    "price": 249.0,
                    "category": "Mains",
                    "is_available": True,
                },
                {
                    "item_id": "item-102",
                    "name": "Butter Chicken & Garlic Naan",
                    "description": "Slow-simmered tomato makhani gravy served with two flaky garlic naans.",
                    "price": 329.0,
                    "category": "Mains",
                    "is_available": True,
                },
                {
                    "item_id": "item-103",
                    "name": "Masala Chaas",
                    "description": "Chilled spiced buttermilk with roasted cumin and fresh coriander.",
                    "price": 79.0,
                    "category": "Beverages",
                    "is_available": True,
                },
            ],
        },
        "rest-2": {
            "restaurant_id": "rest-2",
            "owner_id": None,
            "name": "Urban Crust Pizzeria",
            "cuisine": "Wood-Fired Italian",
            "rating": 4.6,
            "eta_minutes": 32,
            "address": "44 Church Street",
            "is_open": True,
            "menu": [
                {
                    "item_id": "item-201",
                    "name": "Margherita Classica",
                    "description": "San Marzano tomatoes, fresh mozzarella di bufala, and sweet basil.",
                    "price": 349.0,
                    "category": "Pizza",
                    "is_available": True,
                },
                {
                    "item_id": "item-202",
                    "name": "Truffle Mushroom Flatbread",
                    "description": "Roasted cremini mushrooms, caramelized onions, and truffle oil.",
                    "price": 399.0,
                    "category": "Pizza",
                    "is_available": True,
                },
                {
                    "item_id": "item-203",
                    "name": "Tiramisu Cup",
                    "description": "Espresso-soaked savoiardi layered with whipped mascarpone.",
                    "price": 189.0,
                    "category": "Desserts",
                    "is_available": True,
                },
            ],
        },
        "rest-3": {
            "restaurant_id": "rest-3",
            "owner_id": None,
            "name": "Tokyo Bowl Express",
            "cuisine": "Japanese Ramen & Sushi",
            "rating": 4.8,
            "eta_minutes": 25,
            "address": "88 Koramangala 4th Block",
            "is_open": True,
            "menu": [
                {
                    "item_id": "item-301",
                    "name": "Spicy Miso Ramen",
                    "description": "Rich miso broth, ajitama egg, bamboo shoots, and scallions.",
                    "price": 379.0,
                    "category": "Ramen",
                    "is_available": True,
                },
                {
                    "item_id": "item-302",
                    "name": "Crispy Avocado Maki (8 pcs)",
                    "description": "Tempura crunch, ripe avocado, cucumber, and yuzu mayo.",
                    "price": 299.0,
                    "category": "Sushi",
                    "is_available": True,
                },
            ],
        },
    }

    orders = {
        "ord-demo-1": {
            "order_id": "ord-demo-1",
            "customer_id": "usr-cust-1",
            "customer_name": "Aarav Sharma",
            "restaurant_id": "rest-1",
            "restaurant_name": "Spice Garden Kitchen",
            "delivery_partner_id": None,
            "delivery_partner_name": None,
            "delivery_address": "221B Residency Road, Apt 4A",
            "notes": "Ring doorbell once",
            "items": [
                {
                    "item_id": "item-101",
                    "name": "Paneer Tikka Bowl",
                    "quantity": 1,
                    "unit_price": 249.0,
                },
                {
                    "item_id": "item-103",
                    "name": "Masala Chaas",
                    "quantity": 1,
                    "unit_price": 79.0,
                },
            ],
            "total_amount": 328.0,
            "status": "READY_FOR_PICKUP",
            "tracking_note": "Packed and waiting at pickup counter",
            "created_at": now,
            "updated_at": now,
        },
        "ord-demo-2": {
            "order_id": "ord-demo-2",
            "customer_id": "usr-cust-1",
            "customer_name": "Aarav Sharma",
            "restaurant_id": "rest-1",
            "restaurant_name": "Spice Garden Kitchen",
            "delivery_partner_id": None,
            "delivery_partner_name": None,
            "delivery_address": "221B Residency Road, Apt 4A",
            "notes": "Extra mint chutney",
            "items": [
                {
                    "item_id": "item-102",
                    "name": "Butter Chicken & Garlic Naan",
                    "quantity": 1,
                    "unit_price": 329.0,
                }
            ],
            "total_amount": 329.0,
            "status": "PLACED",
            "tracking_note": "Order received, awaiting restaurant confirmation",
            "created_at": now,
            "updated_at": now,
        },
    }

    notifications = [
        {
            "notification_id": "notif-demo-1",
            "order_id": "ord-demo-1",
            "event_type": "ORDER_READY_FOR_PICKUP",
            "recipient_role": "delivery",
            "message": "Order ord-demo-1 from Spice Garden Kitchen is ready for pickup.",
            "channel": "local-log",
            "created_at": now,
        }
    ]

    return {
        "users": users,
        "restaurants": restaurants,
        "orders": orders,
        "notifications": notifications,
    }

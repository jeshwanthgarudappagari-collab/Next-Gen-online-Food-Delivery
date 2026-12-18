from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import ClientError

from .seed_data import build_seed_data, utc_now_iso


def _to_dynamodb(value: Any) -> Any:
    """Recursively convert Python floats into DynamoDB-compatible Decimals."""
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, list):
        return [_to_dynamodb(v) for v in value]
    if isinstance(value, dict):
        return {k: _to_dynamodb(v) for k, v in value.items()}
    return value


def _from_dynamodb(value: Any) -> Any:
    """Recursively convert DynamoDB Decimals back into Python int/float."""
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    if isinstance(value, list):
        return [_from_dynamodb(v) for v in value]
    if isinstance(value, dict):
        return {k: _from_dynamodb(v) for k, v in value.items()}
    return value


def _strip_empty_gsi_keys(item: dict, gsi_keys: tuple[str, ...]) -> dict:
    """Remove None or empty string values for attributes indexed by GSIs."""
    cleaned = dict(item)
    for key in gsi_keys:
        if cleaned.get(key) in (None, ""):
            cleaned.pop(key, None)
    return cleaned


def _normalize_user(item: dict | None) -> dict | None:
    if not item:
        return None
    user = _from_dynamodb(item)
    user.setdefault("restaurant_id", None)
    user.setdefault("phone", "")
    return user


def _normalize_order(item: dict | None) -> dict | None:
    if not item:
        return None
    order = _from_dynamodb(item)
    order.setdefault("delivery_partner_id", None)
    order.setdefault("delivery_partner_name", None)
    order.setdefault("notes", "")
    order["total_amount"] = float(order.get("total_amount", 0.0))
    for entry in order.get("items", []):
        entry["unit_price"] = float(entry.get("unit_price", 0.0))
        entry["quantity"] = int(entry.get("quantity", 1))
    return order


def _normalize_restaurant(item: dict | None) -> dict | None:
    if not item:
        return None
    rest = _from_dynamodb(item)
    rest.setdefault("owner_id", None)
    rest.setdefault("menu", [])
    rest["rating"] = float(rest.get("rating", 4.5))
    for menu_item in rest["menu"]:
        menu_item["price"] = float(menu_item.get("price", 0.0))
    return rest


def _normalize_notification(item: dict | None) -> dict | None:
    if not item:
        return None
    notif = _from_dynamodb(item)
    notif.pop("feed_pk", None)
    return notif


class DynamoDBStore:
    """AWS DynamoDB repository implementing the CloudBite data store contract."""

    def __init__(
        self,
        *,
        region_name: str = "us-east-1",
        endpoint_url: str | None = None,
        table_prefix: str = "cloudbite",
        users_table: str | None = None,
        restaurants_table: str | None = None,
        orders_table: str | None = None,
        notifications_table: str | None = None,
        auto_create: bool = False,
        seed_on_empty: bool = False,
    ):
        self.region_name = region_name
        self.endpoint_url = endpoint_url
        self.table_prefix = table_prefix

        self.users_table_name = users_table or f"{table_prefix}-users"
        self.restaurants_table_name = restaurants_table or f"{table_prefix}-restaurants"
        self.orders_table_name = orders_table or f"{table_prefix}-orders"
        self.notifications_table_name = (
            notifications_table or f"{table_prefix}-notifications"
        )

        resource_kwargs: dict[str, Any] = {"region_name": region_name}
        if endpoint_url:
            resource_kwargs["endpoint_url"] = endpoint_url

        # Uses boto3 default credential chain (IAM Instance Profile on EC2, env, etc.)
        self._dynamodb = boto3.resource("dynamodb", **resource_kwargs)
        self._client = self._dynamodb.meta.client

        if auto_create:
            self.ensure_tables_exist()

        self._users = self._dynamodb.Table(self.users_table_name)
        self._restaurants = self._dynamodb.Table(self.restaurants_table_name)
        self._orders = self._dynamodb.Table(self.orders_table_name)
        self._notifications = self._dynamodb.Table(self.notifications_table_name)

        if seed_on_empty:
            self.seed_demo_data()

    def table_schemas(self) -> list[dict]:
        """Return DynamoDB CreateTable definitions using PAY_PER_REQUEST billing."""
        return [
            {
                "TableName": self.users_table_name,
                "AttributeDefinitions": [
                    {"AttributeName": "user_id", "AttributeType": "S"},
                    {"AttributeName": "email", "AttributeType": "S"},
                ],
                "KeySchema": [{"AttributeName": "user_id", "KeyType": "HASH"}],
                "GlobalSecondaryIndexes": [
                    {
                        "IndexName": "email-index",
                        "KeySchema": [{"AttributeName": "email", "KeyType": "HASH"}],
                        "Projection": {"ProjectionType": "ALL"},
                    }
                ],
                "BillingMode": "PAY_PER_REQUEST",
            },
            {
                "TableName": self.restaurants_table_name,
                "AttributeDefinitions": [
                    {"AttributeName": "restaurant_id", "AttributeType": "S"},
                ],
                "KeySchema": [{"AttributeName": "restaurant_id", "KeyType": "HASH"}],
                "BillingMode": "PAY_PER_REQUEST",
            },
            {
                "TableName": self.orders_table_name,
                "AttributeDefinitions": [
                    {"AttributeName": "order_id", "AttributeType": "S"},
                    {"AttributeName": "customer_id", "AttributeType": "S"},
                    {"AttributeName": "restaurant_id", "AttributeType": "S"},
                    {"AttributeName": "delivery_partner_id", "AttributeType": "S"},
                    {"AttributeName": "status", "AttributeType": "S"},
                    {"AttributeName": "created_at", "AttributeType": "S"},
                ],
                "KeySchema": [{"AttributeName": "order_id", "KeyType": "HASH"}],
                "GlobalSecondaryIndexes": [
                    {
                        "IndexName": "customer-orders-index",
                        "KeySchema": [
                            {"AttributeName": "customer_id", "KeyType": "HASH"},
                            {"AttributeName": "created_at", "KeyType": "RANGE"},
                        ],
                        "Projection": {"ProjectionType": "ALL"},
                    },
                    {
                        "IndexName": "restaurant-orders-index",
                        "KeySchema": [
                            {"AttributeName": "restaurant_id", "KeyType": "HASH"},
                            {"AttributeName": "created_at", "KeyType": "RANGE"},
                        ],
                        "Projection": {"ProjectionType": "ALL"},
                    },
                    {
                        "IndexName": "delivery-orders-index",
                        "KeySchema": [
                            {"AttributeName": "delivery_partner_id", "KeyType": "HASH"},
                            {"AttributeName": "created_at", "KeyType": "RANGE"},
                        ],
                        "Projection": {"ProjectionType": "ALL"},
                    },
                    {
                        "IndexName": "status-orders-index",
                        "KeySchema": [
                            {"AttributeName": "status", "KeyType": "HASH"},
                            {"AttributeName": "created_at", "KeyType": "RANGE"},
                        ],
                        "Projection": {"ProjectionType": "ALL"},
                    },
                ],
                "BillingMode": "PAY_PER_REQUEST",
            },
            {
                "TableName": self.notifications_table_name,
                "AttributeDefinitions": [
                    {"AttributeName": "notification_id", "AttributeType": "S"},
                    {"AttributeName": "feed_pk", "AttributeType": "S"},
                    {"AttributeName": "created_at", "AttributeType": "S"},
                ],
                "KeySchema": [{"AttributeName": "notification_id", "KeyType": "HASH"}],
                "GlobalSecondaryIndexes": [
                    {
                        "IndexName": "feed-created-index",
                        "KeySchema": [
                            {"AttributeName": "feed_pk", "KeyType": "HASH"},
                            {"AttributeName": "created_at", "KeyType": "RANGE"},
                        ],
                        "Projection": {"ProjectionType": "ALL"},
                    }
                ],
                "BillingMode": "PAY_PER_REQUEST",
            },
        ]

    def ensure_tables_exist(self) -> list[str]:
        """Idempotently create missing DynamoDB tables and wait until active."""
        existing = set(self._client.list_tables().get("TableNames", []))
        created: list[str] = []

        for schema in self.table_schemas():
            table_name = schema["TableName"]
            if table_name not in existing:
                self._client.create_table(**schema)
                created.append(table_name)

        for table_name in created:
            waiter = self._client.get_waiter("table_exists")
            waiter.wait(TableName=table_name)

        return created

    def seed_demo_data(self) -> dict[str, int]:
        """Populate demo records only if the users and restaurants tables are empty."""
        users_scan = self._users.scan(Limit=1)
        rest_scan = self._restaurants.scan(Limit=1)
        if users_scan.get("Items") or rest_scan.get("Items"):
            return {"users": 0, "restaurants": 0, "orders": 0, "notifications": 0}

        seed = build_seed_data()
        with self._users.batch_writer() as batch:
            for user in seed["users"].values():
                batch.put_item(Item=_to_dynamodb(user))

        with self._restaurants.batch_writer() as batch:
            for rest in seed["restaurants"].values():
                batch.put_item(Item=_to_dynamodb(rest))

        with self._orders.batch_writer() as batch:
            for order in seed["orders"].values():
                cleaned = _strip_empty_gsi_keys(order, ("delivery_partner_id",))
                batch.put_item(Item=_to_dynamodb(cleaned))

        with self._notifications.batch_writer() as batch:
            for notif in seed["notifications"]:
                item = {**notif, "feed_pk": "GLOBAL"}
                batch.put_item(Item=_to_dynamodb(item))

        return {
            "users": len(seed["users"]),
            "restaurants": len(seed["restaurants"]),
            "orders": len(seed["orders"]),
            "notifications": len(seed["notifications"]),
        }

    # --- Users ---
    def get_user_by_email(self, email: str) -> dict | None:
        normalized = email.strip().lower()
        res = self._users.query(
            IndexName="email-index",
            KeyConditionExpression=Key("email").eq(normalized),
            Limit=1,
        )
        items = res.get("Items", [])
        return _normalize_user(items[0]) if items else None

    def get_user_by_id(self, user_id: str) -> dict | None:
        res = self._users.get_item(Key={"user_id": user_id})
        return _normalize_user(res.get("Item"))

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
        from ..auth import hash_password

        normalized_email = email.strip().lower()
        if self.get_user_by_email(normalized_email):
            raise ValueError("An account with this email already exists")

        user_id = f"usr-{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        restaurant_id = None

        if role == "restaurant":
            restaurant_id = f"rest-{uuid.uuid4().hex[:8]}"
            restaurant_item = {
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
            self._restaurants.put_item(Item=_to_dynamodb(restaurant_item))

        user = {
            "user_id": user_id,
            "name": name.strip(),
            "email": normalized_email,
            "phone": phone.strip(),
            "role": role,
            "restaurant_id": restaurant_id,
            "password_hash": hash_password(password),
            "created_at": now,
        }
        self._users.put_item(
            Item=_to_dynamodb(user),
            ConditionExpression="attribute_not_exists(user_id)",
        )
        return _normalize_user(user)  # type: ignore[return-value]

    # --- Restaurants & Menus ---
    def list_restaurants(self) -> list[dict]:
        items: list[dict] = []
        res = self._restaurants.scan()
        items.extend(res.get("Items", []))
        while "LastEvaluatedKey" in res:
            res = self._restaurants.scan(ExclusiveStartKey=res["LastEvaluatedKey"])
            items.extend(res.get("Items", []))
        return [_normalize_restaurant(item) for item in items if item]  # type: ignore[misc]

    def get_restaurant(self, restaurant_id: str) -> dict | None:
        res = self._restaurants.get_item(Key={"restaurant_id": restaurant_id})
        return _normalize_restaurant(res.get("Item"))

    def add_menu_item(self, restaurant_id: str, item_data: dict) -> dict | None:
        restaurant = self.get_restaurant(restaurant_id)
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
        menu = restaurant.get("menu", [])
        menu.append(new_item)
        self._restaurants.update_item(
            Key={"restaurant_id": restaurant_id},
            UpdateExpression="SET #menu = :menu",
            ExpressionAttributeNames={"#menu": "menu"},
            ExpressionAttributeValues={":menu": _to_dynamodb(menu)},
        )
        return new_item

    def update_menu_item(
        self, restaurant_id: str, item_id: str, updates: dict
    ) -> dict | None:
        restaurant = self.get_restaurant(restaurant_id)
        if not restaurant:
            return None

        updated_item = None
        menu = restaurant.get("menu", [])
        for item in menu:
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
                updated_item = item
                break

        if not updated_item:
            return None

        self._restaurants.update_item(
            Key={"restaurant_id": restaurant_id},
            UpdateExpression="SET #menu = :menu",
            ExpressionAttributeNames={"#menu": "menu"},
            ExpressionAttributeValues={":menu": _to_dynamodb(menu)},
        )
        return updated_item

    def delete_menu_item(self, restaurant_id: str, item_id: str) -> bool:
        restaurant = self.get_restaurant(restaurant_id)
        if not restaurant:
            return False

        menu = restaurant.get("menu", [])
        filtered = [item for item in menu if item["item_id"] != item_id]
        if len(filtered) == len(menu):
            return False

        self._restaurants.update_item(
            Key={"restaurant_id": restaurant_id},
            UpdateExpression="SET #menu = :menu",
            ExpressionAttributeNames={"#menu": "menu"},
            ExpressionAttributeValues={":menu": _to_dynamodb(filtered)},
        )
        return True

    # --- Orders ---
    def create_order(self, order_data: dict) -> dict:
        order_id = f"ord-{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        order = {
            **order_data,
            "order_id": order_id,
            "created_at": now,
            "updated_at": now,
        }
        cleaned = _strip_empty_gsi_keys(order, ("delivery_partner_id",))
        self._orders.put_item(
            Item=_to_dynamodb(cleaned),
            ConditionExpression="attribute_not_exists(order_id)",
        )
        return _normalize_order(order)  # type: ignore[return-value]

    def get_order(self, order_id: str) -> dict | None:
        res = self._orders.get_item(Key={"order_id": order_id})
        return _normalize_order(res.get("Item"))

    def list_orders_for_user(self, user: dict) -> list[dict]:
        role = user["role"]
        if role == "customer":
            res = self._orders.query(
                IndexName="customer-orders-index",
                KeyConditionExpression=Key("customer_id").eq(user["user_id"]),
                ScanIndexForward=False,
            )
            items = res.get("Items", [])
        elif role == "restaurant":
            rest_id = user.get("restaurant_id")
            if not rest_id:
                return []
            res = self._orders.query(
                IndexName="restaurant-orders-index",
                KeyConditionExpression=Key("restaurant_id").eq(rest_id),
                ScanIndexForward=False,
            )
            items = res.get("Items", [])
        elif role == "delivery":
            res = self._orders.query(
                IndexName="delivery-orders-index",
                KeyConditionExpression=Key("delivery_partner_id").eq(user["user_id"]),
                ScanIndexForward=False,
            )
            items = res.get("Items", [])
        else:
            items = []

        return [_normalize_order(item) for item in items if item]  # type: ignore[misc]

    def list_available_deliveries(self) -> list[dict]:
        res = self._orders.query(
            IndexName="status-orders-index",
            KeyConditionExpression=Key("status").eq("READY_FOR_PICKUP"),
            FilterExpression=Attr("delivery_partner_id").not_exists(),
            ScanIndexForward=False,
        )
        items = res.get("Items", [])
        return [_normalize_order(item) for item in items if item]  # type: ignore[misc]

    def claim_order(
        self, order_id: str, rider_id: str, rider_name: str
    ) -> tuple[dict | None, str | None]:
        """Atomically claim a READY_FOR_PICKUP order using DynamoDB conditional write."""
        now = utc_now_iso()
        note = f"Rider {rider_name} assigned and heading to restaurant"
        try:
            res = self._orders.update_item(
                Key={"order_id": order_id},
                UpdateExpression=(
                    "SET delivery_partner_id = :rid, "
                    "delivery_partner_name = :rname, "
                    "tracking_note = :note, "
                    "updated_at = :now"
                ),
                ConditionExpression=(
                    "attribute_exists(order_id) AND #st = :ready "
                    "AND attribute_not_exists(delivery_partner_id)"
                ),
                ExpressionAttributeNames={"#st": "status"},
                ExpressionAttributeValues={
                    ":rid": rider_id,
                    ":rname": rider_name,
                    ":note": note,
                    ":now": now,
                    ":ready": "READY_FOR_PICKUP",
                },
                ReturnValues="ALL_NEW",
            )
            return _normalize_order(res.get("Attributes")), None
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code")
            if code != "ConditionalCheckFailedException":
                raise
            existing = self.get_order(order_id)
            if not existing:
                return None, "NOT_FOUND"
            if existing["status"] != "READY_FOR_PICKUP":
                return None, "INVALID_STATUS"
            return None, "ALREADY_CLAIMED"

    def update_order(self, order_id: str, updates: dict) -> dict | None:
        payload = {**updates, "updated_at": utc_now_iso()}
        set_parts: list[str] = []
        remove_parts: list[str] = []
        attr_names: dict[str, str] = {}
        attr_values: dict[str, Any] = {}

        for idx, (key, value) in enumerate(payload.items()):
            name_token = f"#k{idx}"
            attr_names[name_token] = key
            if key == "delivery_partner_id" and value in (None, ""):
                remove_parts.append(name_token)
            else:
                val_token = f":v{idx}"
                set_parts.append(f"{name_token} = {val_token}")
                attr_values[val_token] = _to_dynamodb(value)

        expr_clauses: list[str] = []
        if set_parts:
            expr_clauses.append("SET " + ", ".join(set_parts))
        if remove_parts:
            expr_clauses.append("REMOVE " + ", ".join(remove_parts))

        try:
            res = self._orders.update_item(
                Key={"order_id": order_id},
                UpdateExpression=" ".join(expr_clauses),
                ConditionExpression="attribute_exists(order_id)",
                ExpressionAttributeNames=attr_names,
                ExpressionAttributeValues=attr_values,
                ReturnValues="ALL_NEW",
            )
        except ClientError as exc:
            if (
                exc.response.get("Error", {}).get("Code")
                == "ConditionalCheckFailedException"
            ):
                return None
            raise

        return _normalize_order(res.get("Attributes"))

    # --- Notifications ---
    def add_notification(self, notification: dict) -> dict:
        entry = {
            "notification_id": f"notif-{uuid.uuid4().hex[:8]}",
            "created_at": utc_now_iso(),
            "feed_pk": "GLOBAL",
            **notification,
        }
        self._notifications.put_item(Item=_to_dynamodb(entry))
        return _normalize_notification(entry)  # type: ignore[return-value]

    def list_notifications(self, limit: int = 20) -> list[dict]:
        res = self._notifications.query(
            IndexName="feed-created-index",
            KeyConditionExpression=Key("feed_pk").eq("GLOBAL"),
            ScanIndexForward=False,
            Limit=limit,
        )
        items = res.get("Items", [])
        return [_normalize_notification(item) for item in items if item]  # type: ignore[misc]

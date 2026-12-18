from flask import Blueprint, current_app, g, request

from ..auth import (
    VALID_ROLES,
    create_access_token,
    require_auth,
    verify_password,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _serialize_user(user: dict) -> dict:
    return {
        "user_id": user["user_id"],
        "name": user["name"],
        "email": user["email"],
        "phone": user.get("phone", ""),
        "role": user["role"],
        "restaurant_id": user.get("restaurant_id"),
        "created_at": user["created_at"],
    }


@auth_bp.post("/register")
def register():
    """Register a new customer, restaurant owner, or delivery partner."""
    payload = request.get_json(silent=True) or {}
    name = (payload.get("name") or "").strip()
    email = (payload.get("email") or "").strip()
    password = payload.get("password") or ""
    role = (payload.get("role") or "customer").strip().lower()
    phone = (payload.get("phone") or "").strip()

    if not name or not email or len(password) < 6:
        return {
            "error": "Name, valid email, and password (min 6 chars) are required"
        }, 400
    if role not in VALID_ROLES:
        return {"error": f"Role must be one of: {', '.join(sorted(VALID_ROLES))}"}, 400

    store = current_app.extensions["store"]
    try:
        user = store.create_user(
            name=name,
            email=email,
            password=password,
            role=role,
            phone=phone,
            restaurant_name=payload.get("restaurant_name"),
            restaurant_cuisine=payload.get("restaurant_cuisine"),
            restaurant_address=payload.get("restaurant_address"),
        )
    except ValueError as exc:
        return {"error": str(exc)}, 409

    token = create_access_token(user)
    return {"token": token, "user": _serialize_user(user)}, 201


@auth_bp.post("/login")
def login():
    """Authenticate an existing user and issue a JWT."""
    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip()
    password = payload.get("password") or ""

    if not email or not password:
        return {"error": "Email and password are required"}, 400

    store = current_app.extensions["store"]
    user = store.get_user_by_email(email)
    if not user or not verify_password(password, user["password_hash"]):
        return {"error": "Invalid email or password"}, 401

    token = create_access_token(user)
    return {"token": token, "user": _serialize_user(user)}, 200


@auth_bp.get("/me")
@require_auth()
def me():
    """Return the currently authenticated user's profile."""
    return {"user": _serialize_user(g.current_user)}, 200

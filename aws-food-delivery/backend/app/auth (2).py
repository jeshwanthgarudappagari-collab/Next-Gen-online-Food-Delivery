from datetime import datetime, timedelta, timezone
from functools import wraps
from typing import Callable

import jwt
from flask import current_app, g, request
from werkzeug.security import check_password_hash, generate_password_hash

VALID_ROLES = {"customer", "restaurant", "delivery"}


def hash_password(password: str) -> str:
    """Hash a plaintext password using Werkzeug PBKDF2."""
    return generate_password_hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored hash."""
    return check_password_hash(password_hash, password)


def create_access_token(user: dict) -> str:
    """Issue a signed JWT containing user identity and role."""
    now = datetime.now(timezone.utc)
    exp_hours = current_app.config.get("JWT_EXPIRATION_HOURS", 24)
    payload = {
        "sub": user["user_id"],
        "email": user["email"],
        "name": user["name"],
        "role": user["role"],
        "restaurant_id": user.get("restaurant_id"),
        "iat": now,
        "exp": now + timedelta(hours=exp_hours),
    }
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def decode_access_token(token: str) -> dict:
    """Decode and validate a signed JWT."""
    return jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=["HS256"])


def require_auth(
    roles: set[str] | None = None, *, allow_query_token: bool = False
) -> Callable:
    """Protect a route with Bearer JWT authentication and optional role enforcement."""

    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get("Authorization", "")
            token = ""
            if auth_header.startswith("Bearer "):
                token = auth_header.split(" ", 1)[1].strip()
            elif allow_query_token:
                token = (request.args.get("token") or "").strip()

            if not token:
                return {"error": "Missing or invalid Authorization header"}, 401
            try:
                claims = decode_access_token(token)
            except jwt.ExpiredSignatureError:
                return {"error": "Authentication token has expired"}, 401
            except jwt.InvalidTokenError:
                return {"error": "Invalid authentication token"}, 401

            store = current_app.extensions["store"]
            user = store.get_user_by_id(claims["sub"])
            if not user:
                return {"error": "User account no longer exists"}, 401

            if roles and user["role"] not in roles:
                return {
                    "error": f"Access forbidden for role '{user['role']}'"
                }, 403

            g.current_user = user
            return fn(*args, **kwargs)

        return wrapper

    return decorator

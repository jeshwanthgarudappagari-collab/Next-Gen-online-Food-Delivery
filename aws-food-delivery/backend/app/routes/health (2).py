from flask import Blueprint, current_app

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health_check():
    """Return service health and active backend modes."""
    return {
        "status": "ok",
        "service": "aws-food-delivery-api",
        "storage_backend": current_app.config.get("STORAGE_BACKEND", "local"),
        "notifier_backend": current_app.config.get("NOTIFIER_BACKEND", "local"),
        "aws_region": current_app.config.get("AWS_REGION", "us-east-1"),
        "realtime_sync": "sse",
    }, 200

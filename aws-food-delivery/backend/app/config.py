import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_DEV_SECRETS = {
    "dev-secret-key-change-in-production",
    "dev-change-this-secret-key-in-production",
}


class BaseConfig:
    """Base application configuration shared across environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
    ALLOW_INSECURE_SECRET = os.environ.get(
        "ALLOW_INSECURE_SECRET", "false"
    ).lower() in {"1", "true", "yes"}
    SSM_SECRET_KEY_PARAM = os.environ.get("SSM_SECRET_KEY_PARAM", "")

    STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local")
    NOTIFIER_BACKEND = os.environ.get("NOTIFIER_BACKEND", "local")
    LOCAL_DB_PATH = os.environ.get(
        "LOCAL_DB_PATH", str(BASE_DIR / "instance" / "local_db.json")
    )

    AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
    DYNAMODB_ENDPOINT_URL = os.environ.get("DYNAMODB_ENDPOINT_URL") or None
    DYNAMODB_TABLE_PREFIX = os.environ.get("DYNAMODB_TABLE_PREFIX", "cloudbite")
    DYNAMODB_USERS_TABLE = os.environ.get("DYNAMODB_USERS_TABLE") or None
    DYNAMODB_RESTAURANTS_TABLE = os.environ.get("DYNAMODB_RESTAURANTS_TABLE") or None
    DYNAMODB_ORDERS_TABLE = os.environ.get("DYNAMODB_ORDERS_TABLE") or None
    DYNAMODB_NOTIFICATIONS_TABLE = (
        os.environ.get("DYNAMODB_NOTIFICATIONS_TABLE") or None
    )
    DYNAMODB_AUTO_CREATE = os.environ.get(
        "DYNAMODB_AUTO_CREATE", "false"
    ).lower() in {"1", "true", "yes"}
    DYNAMODB_SEED_ON_EMPTY = os.environ.get(
        "DYNAMODB_SEED_ON_EMPTY", "false"
    ).lower() in {"1", "true", "yes"}

    SNS_ENDPOINT_URL = os.environ.get("SNS_ENDPOINT_URL") or None
    SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "")
    SNS_CUSTOMER_TOPIC_ARN = os.environ.get("SNS_CUSTOMER_TOPIC_ARN", "")
    SNS_RESTAURANT_TOPIC_ARN = os.environ.get("SNS_RESTAURANT_TOPIC_ARN", "")
    SNS_DELIVERY_TOPIC_ARN = os.environ.get("SNS_DELIVERY_TOPIC_ARN", "")

    CORS_ORIGINS = [
        origin.strip()
        for origin in os.environ.get(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]
    JWT_EXPIRATION_HOURS = int(os.environ.get("JWT_EXPIRATION_HOURS", "24"))
    TESTING = False


class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    DEBUG = True


class TestingConfig(BaseConfig):
    """Automated test configuration using an isolated in-memory store."""

    TESTING = True
    LOCAL_DB_PATH = None
    SECRET_KEY = "test-secret-key"


class ProductionConfig(BaseConfig):
    """Production configuration for EC2 deployment."""

    DEBUG = False


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}

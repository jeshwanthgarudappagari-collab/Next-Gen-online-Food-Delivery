from .dynamodb_store import DynamoDBStore
from .local_store import LocalStore


def create_store(app):
    """Instantiate the configured data store backend."""
    backend = app.config.get("STORAGE_BACKEND", "local").lower()
    if backend == "local":
        return LocalStore(db_path=app.config.get("LOCAL_DB_PATH"))
    if backend == "dynamodb":
        return DynamoDBStore(
            region_name=app.config.get("AWS_REGION", "us-east-1"),
            endpoint_url=app.config.get("DYNAMODB_ENDPOINT_URL"),
            table_prefix=app.config.get("DYNAMODB_TABLE_PREFIX", "cloudbite"),
            users_table=app.config.get("DYNAMODB_USERS_TABLE"),
            restaurants_table=app.config.get("DYNAMODB_RESTAURANTS_TABLE"),
            orders_table=app.config.get("DYNAMODB_ORDERS_TABLE"),
            notifications_table=app.config.get("DYNAMODB_NOTIFICATIONS_TABLE"),
            auto_create=app.config.get("DYNAMODB_AUTO_CREATE", False),
            seed_on_empty=app.config.get("DYNAMODB_SEED_ON_EMPTY", False),
        )
    raise ValueError(
        f"Unsupported STORAGE_BACKEND '{backend}'. Expected 'local' or 'dynamodb'."
    )

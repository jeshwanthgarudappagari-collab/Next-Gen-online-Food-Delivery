from .local_notifier import LocalNotifier
from .sns_notifier import SNSNotifier


def create_notifier(app, store):
    """Instantiate the configured notification dispatcher."""
    backend = app.config.get("NOTIFIER_BACKEND", "local").lower()
    if backend == "local":
        return LocalNotifier(store=store)
    if backend == "sns":
        return SNSNotifier(
            store=store,
            region_name=app.config.get("AWS_REGION", "us-east-1"),
            endpoint_url=app.config.get("SNS_ENDPOINT_URL"),
            topic_arn=app.config.get("SNS_TOPIC_ARN", ""),
            role_topic_arns={
                "customer": app.config.get("SNS_CUSTOMER_TOPIC_ARN", ""),
                "restaurant": app.config.get("SNS_RESTAURANT_TOPIC_ARN", ""),
                "delivery": app.config.get("SNS_DELIVERY_TOPIC_ARN", ""),
            },
        )
    raise ValueError(
        f"Unsupported NOTIFIER_BACKEND '{backend}'. Expected 'local' or 'sns'."
    )

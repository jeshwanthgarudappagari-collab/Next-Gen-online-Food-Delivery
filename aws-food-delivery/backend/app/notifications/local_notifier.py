class LocalNotifier:
    """Local notification sink that logs order events into the store for UI inspection."""

    def __init__(self, store):
        self._store = store

    def notify_order_event(
        self, order: dict, event_type: str, recipient_role: str, message: str
    ) -> dict:
        return self._store.add_notification(
            {
                "order_id": order["order_id"],
                "event_type": event_type,
                "recipient_role": recipient_role,
                "message": message,
                "channel": "local-log",
            }
        )

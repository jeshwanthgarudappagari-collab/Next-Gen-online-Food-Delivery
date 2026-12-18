from __future__ import annotations

import queue
import threading
import uuid


class OrderEventBus:
    """Thread-safe in-process pub/sub bus powering real-time SSE order sync."""

    def __init__(self):
        self._lock = threading.Lock()
        self._subscribers: dict[str, queue.Queue] = {}

    def subscribe(self) -> tuple[str, queue.Queue]:
        sub_id = uuid.uuid4().hex
        q: queue.Queue = queue.Queue(maxsize=100)
        with self._lock:
            self._subscribers[sub_id] = q
        return sub_id, q

    def unsubscribe(self, sub_id: str) -> None:
        with self._lock:
            self._subscribers.pop(sub_id, None)

    def publish(
        self, event_type: str, order: dict, notification: dict | None = None
    ) -> None:
        payload = {
            "event_type": event_type,
            "order": order,
            "notification": notification,
        }
        with self._lock:
            queues = list(self._subscribers.values())
        for q in queues:
            try:
                q.put_nowait(payload)
            except queue.Full:
                try:
                    q.get_nowait()
                    q.put_nowait(payload)
                except queue.Empty:
                    pass

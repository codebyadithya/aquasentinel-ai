from __future__ import annotations

import asyncio
import threading
from dataclasses import dataclass
from typing import Any


@dataclass(eq=False)
class Subscriber:
    loop: asyncio.AbstractEventLoop
    queue: asyncio.Queue[dict[str, Any]]
    dropped_events: int = 0


class TelemetryHub:
    """In-process, bounded fan-out; replaceable with a broker-backed implementation."""

    def __init__(self, queue_size: int = 32) -> None:
        self.queue_size = queue_size
        self._subscribers: set[Subscriber] = set()
        self._lock = threading.Lock()

    def subscribe(self) -> Subscriber:
        subscriber = Subscriber(asyncio.get_running_loop(), asyncio.Queue(maxsize=self.queue_size))
        with self._lock:
            self._subscribers.add(subscriber)
        return subscriber

    def unsubscribe(self, subscriber: Subscriber) -> None:
        with self._lock:
            self._subscribers.discard(subscriber)

    def publish(self, event: dict[str, Any]) -> None:
        with self._lock:
            subscribers = tuple(self._subscribers)
        for subscriber in subscribers:
            subscriber.loop.call_soon_threadsafe(self._offer, subscriber, event)

    @staticmethod
    def _offer(subscriber: Subscriber, event: dict[str, Any]) -> None:
        if subscriber.queue.full():
            try:
                subscriber.queue.get_nowait()
                subscriber.dropped_events += 1
            except asyncio.QueueEmpty:
                pass
        try:
            subscriber.queue.put_nowait(event)
        except asyncio.QueueFull:
            subscriber.dropped_events += 1

    @property
    def subscriber_count(self) -> int:
        with self._lock:
            return len(self._subscribers)


telemetry_hub = TelemetryHub(queue_size=32)

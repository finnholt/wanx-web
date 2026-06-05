import asyncio
import json
from typing import AsyncIterator

_subscribers: set[asyncio.Queue[str]] = set()


def subscribe() -> asyncio.Queue[str]:
    q: asyncio.Queue[str] = asyncio.Queue(maxsize=100)
    _subscribers.add(q)
    return q


def unsubscribe(q: asyncio.Queue[str]) -> None:
    _subscribers.discard(q)


def publish(event: dict) -> None:
    payload = json.dumps(event, ensure_ascii=False)
    for q in list(_subscribers):
        try:
            q.put_nowait(payload)
        except asyncio.QueueFull:
            pass


async def stream(q: asyncio.Queue[str]) -> AsyncIterator[str]:
    try:
        while True:
            payload = await q.get()
            yield payload
    finally:
        unsubscribe(q)

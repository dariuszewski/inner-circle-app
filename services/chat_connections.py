"""Open chat sockets, kept in memory: this only works with one server process."""

import asyncio
from collections import defaultdict
from typing import Any

from fastapi import WebSocket

SEND_TIMEOUT_SECONDS = 5


class ChatConnections:
    def __init__(self) -> None:
        self._sockets: defaultdict[int, set[WebSocket]] = defaultdict(set)

    def add(self, user_id: int, websocket: WebSocket) -> None:
        self._sockets[user_id].add(websocket)

    def remove(self, user_id: int, websocket: WebSocket) -> None:
        self._sockets[user_id].discard(websocket)
        if not self._sockets[user_id]:
            del self._sockets[user_id]

    async def send(self, user_id: int, payload: dict[str, Any]) -> None:
        await asyncio.gather(
            *(
                self._send_one(user_id, websocket, payload)
                for websocket in list(self._sockets.get(user_id, ()))
            )
        )

    async def _send_one(
        self, user_id: int, websocket: WebSocket, payload: dict[str, Any]
    ) -> None:
        try:
            await asyncio.wait_for(websocket.send_json(payload), SEND_TIMEOUT_SECONDS)
        except Exception:  # a dead or stuck socket must not affect the others
            self.remove(user_id, websocket)


connections = ChatConnections()

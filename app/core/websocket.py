"""WebSocket 实时通知管理。"""
from typing import Dict, Set
from fastapi import WebSocket, WebSocketDisconnect

# Connection manager: maps user_id -> set of websockets
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[int, Set[WebSocket]] = {}

    async def connect(self, user_id: int, websocket: WebSocket):
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = set()
        self.active_connections[user_id].add(websocket)

    def disconnect(self, user_id: int, websocket: WebSocket):
        if user_id in self.active_connections:
            self.active_connections[user_id].discard(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]

    async def send_to_user(self, user_id: int, message: dict):
        """Send message to a specific user, cleaning up dead connections."""
        if user_id in self.active_connections:
            dead = set()
            for ws in list(self.active_connections[user_id]):
                try:
                    await ws.send_json(message)
                except Exception:
                    dead.add(ws)
            # Clean up dead connections
            for ws in dead:
                self.active_connections[user_id].discard(ws)
            # Remove user entry if all connections are dead
            if not self.active_connections.get(user_id):
                del self.active_connections[user_id]

    async def send_to_all(self, message: dict):
        """Broadcast to all connected users."""
        for user_id in list(self.active_connections.keys()):
            await self.send_to_user(user_id, message)


manager = ConnectionManager()


async def websocket_endpoint(websocket: WebSocket, token: str):
    """WebSocket endpoint for real-time notifications.

    Usage: ws://host/ws?token=<jwt_token>
    """
    from .security import decode_access_token
    payload = decode_access_token(token)
    if not payload:
        await websocket.close(code=4001, reason="Invalid token")
        return

    user_id = int(payload["sub"])
    await manager.connect(user_id, websocket)
    try:
        while True:
            # Keep connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(user_id, websocket)

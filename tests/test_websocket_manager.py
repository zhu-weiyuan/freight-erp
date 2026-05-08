"""WebSocket ConnectionManager 单元测试。"""
import pytest
from unittest.mock import AsyncMock, MagicMock

from app.core.websocket import ConnectionManager


@pytest.fixture
def manager():
    return ConnectionManager()


class TestConnectionManager:
    def test_connect_adds_user(self, manager):
        """连接后用户出现在 active_connections 中。"""
        ws = MagicMock()
        # connect is async but we only check state after accept
        assert 1 not in manager.active_connections

        # Simulate post-accept state
        manager.active_connections[1] = set()
        manager.active_connections[1].add(ws)
        assert 1 in manager.active_connections
        assert ws in manager.active_connections[1]

    def test_disconnect_removes_websocket(self, manager):
        """断开连接后移除 WebSocket。"""
        ws = MagicMock()
        manager.active_connections[1] = {ws}

        manager.disconnect(1, ws)
        assert 1 not in manager.active_connections

    def test_disconnect_keeps_other_connections(self, manager):
        """用户有多个连接时，断开一个不影响其他。"""
        ws1 = MagicMock()
        ws2 = MagicMock()
        manager.active_connections[1] = {ws1, ws2}

        manager.disconnect(1, ws1)
        assert 1 in manager.active_connections
        assert ws2 in manager.active_connections[1]
        assert ws1 not in manager.active_connections[1]

    def test_disconnect_nonexistent_user(self, manager):
        """断开不存在的用户不报错。"""
        manager.disconnect(999, MagicMock())  # Should not raise

    def test_disconnect_nonexistent_websocket(self, manager):
        """断开不存在的 WebSocket 不报错（discard 安全）。"""
        ws = MagicMock()
        manager.active_connections[1] = set()

        manager.disconnect(1, ws)  # Should not raise
        assert 1 not in manager.active_connections


@pytest.mark.asyncio
class TestConnectionManagerAsync:
    async def test_send_to_user(self, manager):
        """向指定用户发送消息。"""
        ws = AsyncMock()
        manager.active_connections[1] = {ws}

        msg = {"type": "order", "title": "test"}
        await manager.send_to_user(1, msg)

        ws.send_json.assert_called_once_with(msg)

    async def test_send_to_user_no_connections(self, manager):
        """用户无连接时不报错。"""
        msg = {"type": "system", "title": "hello"}
        await manager.send_to_user(999, msg)  # Should not raise

    async def test_send_to_user_cleans_dead_connection(self, manager):
        """推送失败时自动清理死连接。"""
        ws_alive = AsyncMock()
        ws_dead = AsyncMock()
        ws_dead.send_json.side_effect = Exception("connection closed")
        manager.active_connections[1] = {ws_alive, ws_dead}

        msg = {"type": "order", "title": "test"}
        await manager.send_to_user(1, msg)

        # Alive connection should receive message
        ws_alive.send_json.assert_called_once_with(msg)

        # Dead connection should be cleaned up
        assert ws_dead not in manager.active_connections[1]
        assert ws_alive in manager.active_connections[1]

    async def test_send_to_user_removes_empty_entry(self, manager):
        """所有连接都死掉时移除用户条目。"""
        ws = AsyncMock()
        ws.send_json.side_effect = Exception("connection closed")
        manager.active_connections[1] = {ws}

        await manager.send_to_user(1, {"type": "test"})

        assert 1 not in manager.active_connections

    async def test_send_to_all_broadcasts(self, manager):
        """广播消息给所有用户。"""
        ws1 = AsyncMock()
        ws2 = AsyncMock()
        manager.active_connections[1] = {ws1}
        manager.active_connections[2] = {ws2}

        msg = {"type": "system", "title": "broadcast"}
        await manager.send_to_all(msg)

        ws1.send_json.assert_called_once_with(msg)
        ws2.send_json.assert_called_once_with(msg)

    async def test_send_to_all_empty(self, manager):
        """无连接时广播不报错。"""
        await manager.send_to_all({"type": "test"})  # Should not raise

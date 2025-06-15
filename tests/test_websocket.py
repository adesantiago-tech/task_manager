import pytest
import asyncio
import json
from fastapi import status
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch


class TestWebSocketConnection:
    """Test WebSocket connection functionality."""

    def test_websocket_connection_success(self, client, test_user, auth_headers):
        """Test successful WebSocket connection."""
        token = auth_headers["Authorization"].split(" ")[1]

        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as websocket:
            data = websocket.receive_json()
            assert data["type"] == "connection_established"
            assert data["data"]["user_id"] == test_user.id
            assert "timestamp" in data

    def test_websocket_connection_invalid_token(self, client, test_user):
        """Test WebSocket connection with invalid token."""
        with pytest.raises(Exception):
            with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token=invalid_token"):
                pass

    def test_websocket_connection_wrong_user_id(self, client, test_user, test_user2, auth_headers):
        """Test WebSocket connection with wrong user ID."""
        token = auth_headers["Authorization"].split(" ")[1]

        with pytest.raises(Exception):
            with client.websocket_connect(f"/api/ws/notifications/{test_user2.id}?token={token}"):
                pass

    def test_websocket_connection_no_token(self, client, test_user):
        """Test WebSocket connection without token."""
        with pytest.raises(Exception):
            with client.websocket_connect(f"/api/ws/notifications/{test_user.id}"):
                pass

    def test_websocket_connection_inactive_user(self, client, test_user, auth_headers, db_session):
        """Test WebSocket connection with inactive user."""
        token = auth_headers["Authorization"].split(" ")[1]

        test_user.is_active = False
        db_session.commit()

        with pytest.raises(Exception):
            with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}"):
                pass


class TestWebSocketMessaging:
    """Test WebSocket messaging functionality."""

    def test_ping_pong(self, client, test_user, auth_headers):
        """Test ping-pong message exchange."""
        token = auth_headers["Authorization"].split(" ")[1]

        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as websocket:
            websocket.receive_json()  # welcome
            websocket.send_json({"type": "ping", "data": {}})
            pong_data = websocket.receive_json()
            assert pong_data["type"] == "pong"
            assert pong_data["data"]["message"] == "Connection alive"
            assert "timestamp" in pong_data

    def test_request_stats(self, client, test_user, auth_headers):
        """Test requesting connection stats."""
        token = auth_headers["Authorization"].split(" ")[1]

        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as websocket:
            websocket.receive_json()  # welcome
            websocket.send_json({"type": "request_stats", "data": {}})
            stats_data = websocket.receive_json()
            assert stats_data["type"] == "connection_stats"
            assert "total_connections" in stats_data["data"]
            assert "unique_users" in stats_data["data"]
            assert "online_users" in stats_data["data"]

    def test_mark_notification_read(self, client, test_user, auth_headers):
        """Test marking notification as read."""
        token = auth_headers["Authorization"].split(" ")[1]

        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as websocket:
            websocket.receive_json()  # welcome
            websocket.send_json({
                "type": "mark_notification_read",
                "data": {"notification_id": 123}
            })
            resp = websocket.receive_json()
            assert resp["type"] == "notification_read"
            assert resp["data"]["notification_id"] == 123
            assert resp["data"]["success"] is True

    def test_typing_indicator(self, client, test_user, auth_headers):
        """Test typing indicator message."""
        token = auth_headers["Authorization"].split(" ")[1]

        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as websocket:
            websocket.receive_json()  # welcome
            websocket.send_json({"type": "typing", "data": {"task_id": 123, "is_typing": True}})
            # no response expected

    def test_unknown_message_type(self, client, test_user, auth_headers):
        """Test sending unknown message type."""
        token = auth_headers["Authorization"].split(" ")[1]

        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as websocket:
            websocket.receive_json()  # welcome
            websocket.send_json({"type": "unknown_type", "data": {}})
            error_data = websocket.receive_json()
            assert error_data["type"] == "error"
            assert "unknown_type" in error_data["data"]["message"].lower()

    def test_invalid_json_message(self, client, test_user, auth_headers):
        """Test sending invalid JSON message."""
        token = auth_headers["Authorization"].split(" ")[1]

        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as websocket:
            websocket.receive_json()  # welcome
            websocket.send_text("invalid json {")
            error_data = websocket.receive_json()
            assert error_data["type"] == "error"
            assert "invalid json" in error_data["data"]["message"].lower()


class TestWebSocketStats:
    """Test WebSocket statistics endpoints."""

    def test_get_websocket_stats(self, client, auth_headers):
        resp = client.get("/api/ws/stats", headers=auth_headers)
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert "total_connections" in data
        assert "unique_users" in data
        assert "online_users" in data
        assert isinstance(data["total_connections"], int)
        assert isinstance(data["unique_users"], int)
        assert isinstance(data["online_users"], list)

    def test_get_online_users(self, client, auth_headers):
        resp = client.get("/api/ws/online-users", headers=auth_headers)
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert "online_users" in data
        assert "count" in data
        assert isinstance(data["online_users"], list)
        assert isinstance(data["count"], int)
        assert data["count"] == len(data["online_users"])

    def test_get_stats_no_auth(self, client):
        resp = client.get("/api/ws/stats")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_get_online_users_no_auth(self, client):
        resp = client.get("/api/ws/online-users")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED


class TestWebSocketNotifications:
    """Test WebSocket notification functionality."""

    def test_send_test_notification(self, client, auth_headers, test_user):
        """Test sending test notification to single connection."""
        token = auth_headers["Authorization"].split(" ")[1]
        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as websocket:
            websocket.receive_json()  # welcome
            resp = client.post(
                f"/api/ws/test-notification/{test_user.id}",
                headers=auth_headers,
                params={"message": "Single test"}
            )
            assert resp.status_code == status.HTTP_200_OK
            notification = websocket.receive_json()
            assert notification["type"] == "notification"
            assert notification["data"]["content"] == "Single test"

    def test_send_test_notification_multi_connection(self, client, auth_headers, test_user):
        """Test sending test notification to multiple connections."""
        token = auth_headers["Authorization"].split(" ")[1]
        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as ws1, \
                client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as ws2:
            ws1.receive_json()
            ws2.receive_json()
            resp = client.post(
                f"/api/ws/test-notification/{test_user.id}",
                headers=auth_headers,
                params={"message": "Multi-connection test"}
            )
            assert resp.status_code == status.HTTP_200_OK
            notification1 = ws1.receive_json()
            notification2 = ws2.receive_json()
            assert notification1["type"] == "notification"
            assert notification2["type"] == "notification"
            assert notification1["data"]["content"] == "Multi-connection test"
            assert notification2["data"]["content"] == "Multi-connection test"

    def test_connection_cleanup_on_disconnect(self, client, test_user, auth_headers):
        token = auth_headers["Authorization"].split(" ")[1]
        stats_resp = client.get("/api/ws/stats", headers=auth_headers)
        initial_count = stats_resp.json()["total_connections"]
        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as websocket:
            websocket.receive_json()
            stats_resp = client.get("/api/ws/stats", headers=auth_headers)
            assert stats_resp.json()["total_connections"] == initial_count + 1
        import time; time.sleep(0.1)
        stats_resp = client.get("/api/ws/stats", headers=auth_headers)
        assert stats_resp.json()["total_connections"] == initial_count


class TestWebSocketSecurity:
    """Test WebSocket security features."""

    def test_websocket_auth_token_validation(self, client, test_user):
        invalid_tokens = ["invalid_token", "eyJ...invalid.signature", "", "Bearer invalid_token"]
        for t in invalid_tokens:
            with pytest.raises(Exception):
                with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={t}"):
                    pass

    def test_websocket_user_id_validation(self, client, auth_headers):
        token = auth_headers["Authorization"].split(" ")[1]
        invalid_ids = [99999, -1, 0, "invalid"]
        for uid in invalid_ids:
            with pytest.raises(Exception):
                with client.websocket_connect(f"/api/ws/notifications/{uid}?token={token}"):
                    pass

    def test_websocket_message_size_limit(self, client, test_user, auth_headers):
        token = auth_headers["Authorization"].split(" ")[1]
        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as websocket:
            websocket.receive_json()
            large_data = "x" * 10000
            try:
                websocket.send_json({"type": "ping", "data": {"large_field": large_data}})
            except Exception:
                pass


class TestWebSocketIntegration:
    """Test WebSocket integration with other API features."""

    @pytest.mark.asyncio
    async def test_websocket_with_real_notifications(self, client, auth_headers, test_user, test_team, test_project):
        token = auth_headers["Authorization"].split(" ")[1]
        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as websocket:
            websocket.receive_json()
            task_data = {
                "title": "WebSocket Integration Task",
                "description": "Task created to test WebSocket integration",
                "project_id": test_project.id,
                "assignee_id": test_user.id
            }
            resp = client.post("/api/tasks/", headers=auth_headers, json=task_data)
            assert resp.status_code == status.HTTP_201_CREATED
            task_id = resp.json()["id"]
            update_resp = client.put(f"/api/tasks/{task_id}", headers=auth_headers, json={"status": "in_progress"})
            assert update_resp.status_code == status.HTTP_200_OK

    def test_websocket_stats_reflect_connections(self, client, test_user, test_user2, auth_headers):
        token = auth_headers["Authorization"].split(" ")[1]
        stats_resp = client.get("/api/ws/stats", headers=auth_headers)
        initial = stats_resp.json()
        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as websocket:
            websocket.receive_json()
            stats = client.get("/api/ws/stats", headers=auth_headers).json()
            assert stats["total_connections"] == initial["total_connections"] + 1
            assert stats["unique_users"] == initial["unique_users"] + 1
            assert test_user.id in stats["online_users"]

    def test_websocket_user_appears_online(self, client, test_user, auth_headers):
        token = auth_headers["Authorization"].split(" ")[1]
        with client.websocket_connect(f"/api/ws/notifications/{test_user.id}?token={token}") as websocket:
            websocket.receive_json()
            online = client.get("/api/ws/online-users", headers=auth_headers).json()
            assert test_user.id in online["online_users"]

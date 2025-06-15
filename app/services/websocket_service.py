# app/services/websocket_service.py
from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict, List, Optional
import json
import asyncio
from datetime import datetime

class ConnectionManager:
    def __init__(self):
        # Diccionario: user_id -> List[WebSocket connections]
        self.active_connections: Dict[int, List[WebSocket]] = {}
        # Para debugging
        self.connection_count = 0

    async def connect(self, websocket: WebSocket, user_id: int):
        """
        Aceptar nueva conexión WebSocket
        """
        print(f"🔄 Accepting WebSocket for user {user_id}...")
        await websocket.accept()
        print(f"✅ WebSocket accepted for user {user_id}")

        if user_id not in self.active_connections:
            self.active_connections[user_id] = []

        self.active_connections[user_id].append(websocket)
        self.connection_count += 1

        print(f"✅ User {user_id} connected. Total connections: {self.connection_count}")

        # Enviar mensaje de bienvenida CON FECHAS (como string)
        welcome_message = {
            "type": "connection_established",
            "data": {
                "message": "Connected to notifications",
                "user_id": user_id
            },
            "timestamp": datetime.utcnow().isoformat()  # ✅ Como string
        }
        print(f"📤 Sending welcome message to user {user_id}: {welcome_message}")
        success = await self.send_personal_message(welcome_message, user_id)
        print(f"📬 Welcome message sent successfully: {success}")

    def disconnect(self, websocket: WebSocket, user_id: int):
        """
        Remover conexión WebSocket
        """
        if user_id in self.active_connections:
            if websocket in self.active_connections[user_id]:
                self.active_connections[user_id].remove(websocket)
                self.connection_count -= 1

                # Si no quedan conexiones del usuario, remover la entrada
                if not self.active_connections[user_id]:
                    del self.active_connections[user_id]

        print(f"❌ User {user_id} disconnected. Total connections: {self.connection_count}")

    async def send_personal_message(self, message: dict, user_id: int):
        """
        Enviar mensaje a un usuario específico
        """
        print(f"📤 Attempting to send message to user {user_id}: {message}")

        if user_id not in self.active_connections:
            print(f"❌ User {user_id} not in active connections")
            return False

        # Enviar a todas las conexiones del usuario (múltiples tabs/devices)
        disconnected_connections = []
        sent_count = 0

        for i, connection in enumerate(self.active_connections[user_id]):
            try:
                print(f"📡 Sending to connection {i} for user {user_id}")
                await connection.send_text(json.dumps(message))
                sent_count += 1
                print(f"✅ Message sent successfully to connection {i}")
            except Exception as e:
                print(f"❌ Error sending message to user {user_id}, connection {i}: {e}")
                disconnected_connections.append(connection)

        # Limpiar conexiones muertas
        for dead_connection in disconnected_connections:
            print(f"🧹 Cleaning up dead connection for user {user_id}")
            self.disconnect(dead_connection, user_id)

        success = len(self.active_connections.get(user_id, [])) > 0
        print(f"📬 Total sent: {sent_count}, Active connections remaining: {len(self.active_connections.get(user_id, []))}")
        return success

    async def send_notification(self, notification_data: dict, user_id: int):
        """
        Enviar notificación específica a usuario
        """
        message = {
            "type": "notification",
            "data": notification_data,
            "timestamp": datetime.utcnow().isoformat()  # ✅ Como string
        }

        return await self.send_personal_message(message, user_id)

    async def send_task_update(self, task_data: dict, user_ids: List[int]):
        """
        Enviar actualización de tarea a múltiples usuarios
        """
        message = {
            "type": "task_update",
            "data": task_data
        }

        sent_count = 0
        for user_id in user_ids:
            if await self.send_personal_message(message, user_id):
                sent_count += 1

        return sent_count

    async def send_comment_notification(self, comment_data: dict, user_ids: List[int]):
        """
        Enviar notificación de comentario a usuarios
        """
        message = {
            "type": "comment_added",
            "data": comment_data
        }

        for user_id in user_ids:
            await self.send_personal_message(message, user_id)

    async def send_user_typing(self, typing_data: dict, user_ids: List[int]):
        """
        Enviar estado "escribiendo" a usuarios
        """
        message = {
            "type": "user_typing",
            "data": typing_data
        }

        for user_id in user_ids:
            await self.send_personal_message(message, user_id)

    async def broadcast_to_team(self, message: dict, team_member_ids: List[int]):
        """
        Enviar mensaje a todos los miembros de un equipo
        """
        ws_message = {
            "type": "team_broadcast",
            "data": message
        }

        sent_count = 0
        for user_id in team_member_ids:
            if await self.send_personal_message(ws_message, user_id):
                sent_count += 1

        return sent_count

    def get_online_users(self) -> List[int]:
        """
        Obtener lista de usuarios conectados
        """
        return list(self.active_connections.keys())

    def is_user_online(self, user_id: int) -> bool:
        """
        Verificar si un usuario está conectado
        """
        return user_id in self.active_connections and len(self.active_connections[user_id]) > 0

    def get_connection_stats(self) -> dict:
        """
        Obtener estadísticas de conexiones
        """
        return {
            "total_connections": self.connection_count,
            "unique_users": len(self.active_connections),
            "online_users": self.get_online_users()
        }

# Instancia global del connection manager
manager = ConnectionManager()
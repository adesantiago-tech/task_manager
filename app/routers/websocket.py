# app/routers/websocket.py
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
import json
import asyncio
from typing import Optional
from datetime import datetime

from app.database import get_db
from app.models import User
from app.core.security import verify_token
from app.services.websocket_service import manager
from app.dependencies.auth import get_current_user

router = APIRouter(prefix="/api/ws", tags=["WebSocket"])

async def get_user_from_websocket_token(websocket: WebSocket, token: str) -> Optional[User]:
    """
    Verificar token JWT desde WebSocket
    """
    try:
        user_id = verify_token(token)
        if not user_id:
            return None

        # Obtener una sesión de BD para verificar el usuario
        from app.database import SessionLocal
        db = SessionLocal()
        user = db.query(User).filter(User.id == user_id).first()
        db.close()

        return user
    except Exception as e:
        print(f"WebSocket auth error: {e}")
        return None

@router.websocket("/notifications/{user_id}")
async def websocket_notifications_endpoint(
        websocket: WebSocket,
        user_id: int,
        token: str = Query(..., description="JWT token for authentication")
):
    """
    WebSocket endpoint para notificaciones en tiempo real
    URL: ws://localhost:8000/api/ws/notifications/123?token=your_jwt_token
    """
    print(f"🔐 WebSocket connection attempt for user {user_id}")

    # Verificar autenticación
    user = await get_user_from_websocket_token(websocket, token)
    if not user or user.id != user_id:
        print(f"❌ Authentication failed for user {user_id}")
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    print(f"✅ Authentication successful for user {user_id}")

    # Conectar usuario
    print(f"🔗 Connecting user {user_id} to WebSocket manager...")
    await manager.connect(websocket, user_id)
    print(f"🔗 User {user_id} connected to manager")

    # Pequeña pausa para asegurar conexión
    print(f"⏳ Waiting 0.5 seconds for connection to stabilize...")
    await asyncio.sleep(0.5)
    print(f"✅ Connection stabilized for user {user_id}")

    try:
        print(f"👂 Starting message loop for user {user_id}")
        while True:
            # Escuchar mensajes del cliente
            print(f"👂 Waiting for message from user {user_id}...")
            data = await websocket.receive_text()
            print(f"📨 Received raw message from user {user_id}: {data}")

            try:
                message = json.loads(data)
                print(f"📨 Parsed message from user {user_id}: {message}")
                await handle_websocket_message(message, user_id, websocket)
            except json.JSONDecodeError as e:
                print(f"❌ JSON decode error from user {user_id}: {e}")
                # Enviar error por mensaje mal formado SIN FECHAS
                error_message = {
                    "type": "error",
                    "data": {"message": "Invalid JSON format"}
                }
                await websocket.send_text(json.dumps(error_message))

    except WebSocketDisconnect:
        print(f"🔌 WebSocket disconnect for user {user_id}")
        manager.disconnect(websocket, user_id)
    except Exception as e:
        print(f"❌ WebSocket error for user {user_id}: {e}")
        manager.disconnect(websocket, user_id)

async def handle_websocket_message(message: dict, user_id: int, websocket: WebSocket):
    """
    Manejar mensajes recibidos del cliente WebSocket
    """
    message_type = message.get("type")
    data = message.get("data", {})

    print(f"🔄 Handling message type '{message_type}' from user {user_id}")

    if message_type == "ping":
        print(f"🏓 Handling ping from user {user_id}")
        # Responder a ping con pong CON FECHAS
        pong_message = {
            "type": "pong",
            "data": {"message": "Connection alive"},
            "timestamp": datetime.utcnow().isoformat()  # ✅ Como string
        }
        print(f"🏓 Sending pong to user {user_id}: {pong_message}")
        await websocket.send_text(json.dumps(pong_message))
        print(f"✅ Pong sent successfully to user {user_id}")

    elif message_type == "mark_notification_read":
        print(f"📖 Handling mark_notification_read from user {user_id}")
        # Marcar notificación como leída
        notification_id = data.get("notification_id")
        if notification_id:
            success_message = {
                "type": "notification_read",
                "data": {"notification_id": notification_id, "success": True}
            }
            await websocket.send_text(json.dumps(success_message))
            print(f"✅ Notification read response sent to user {user_id}")

    elif message_type == "typing":
        print(f"⌨️ Handling typing from user {user_id}")
        # Manejar estado "escribiendo" en comentarios
        task_id = data.get("task_id")
        is_typing = data.get("is_typing", False)

        if task_id:
            typing_message = {
                "user_id": user_id,
                "task_id": task_id,
                "is_typing": is_typing
            }
            print(f"⌨️ Typing message processed for user {user_id}")
            # TODO: Obtener miembros del equipo y enviar mensaje

    elif message_type == "request_stats":
        print(f"📊 Handling request_stats from user {user_id}")
        # Enviar estadísticas de conexión
        stats = manager.get_connection_stats()
        stats_message = {
            "type": "connection_stats",
            "data": stats
        }
        await websocket.send_text(json.dumps(stats_message))
        print(f"📊 Stats sent to user {user_id}: {stats}")

    else:
        print(f"❓ Unknown message type '{message_type}' from user {user_id}")
        # Tipo de mensaje no reconocido
        error_message = {
            "type": "error",
            "data": {"message": f"Unknown message type: {message_type}"}
        }
        await websocket.send_text(json.dumps(error_message))
        print(f"❌ Error message sent to user {user_id}")

# =====================
# ENDPOINTS REST PARA WEBSOCKET INFO
# =====================

@router.get("/stats")
async def get_websocket_stats():
    """
    Obtener estadísticas de conexiones WebSocket
    """
    return manager.get_connection_stats()

@router.get("/online-users")
async def get_online_users():
    """
    Obtener lista de usuarios conectados
    """
    return {
        "online_users": manager.get_online_users(),
        "count": len(manager.get_online_users())
    }

@router.post("/test-notification/{user_id}")
async def send_test_notification(
        user_id: int,
        message: str = "Test notification",
        current_user: User = Depends(get_current_user)
):
    """
    Enviar notificación de prueba (solo para testing)
    """
    test_notification = {
        "id": 999,
        "type": "test",
        "title": "Test Notification",
        "content": message,
        "from_user": current_user.name,
        "timestamp": datetime.utcnow().isoformat()  # ✅ Como string
    }

    success = await manager.send_notification(test_notification, user_id)

    return {
        "success": success,
        "message": f"Test notification sent to user {user_id}",
        "user_online": manager.is_user_online(user_id)
    }
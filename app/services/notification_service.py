# app/services/notification_service.py

from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
import asyncio

from app.models import User, Task, Notification, NotificationType
from app.services.websocket_service import manager  # Importar el manager aquí


class NotificationService:
    def __init__(self, db: Session):
        self.db = db

    def create_notification(
            self,
            user_id: int,
            notification_type: NotificationType,
            title: str,
            content: str,
            related_task_id: Optional[int] = None,
            send_websocket: bool = True
    ) -> Notification:
        """
        Crear nueva notificación en BD y enviarla por WebSocket si corresponde.
        """
        notification = Notification(
            user_id=user_id,
            type=notification_type,
            title=title,
            content=content,
            related_task_id=related_task_id
        )

        self.db.add(notification)
        self.db.commit()
        self.db.refresh(notification)

        if send_websocket:
            self._send_websocket_notification(notification)

        return notification

    def _send_websocket_notification(self, notification: Notification):
        """
        Enviar notificación por WebSocket de forma asíncrona (no bloqueante).
        """
        try:
            notification_data = {
                "id": notification.id,
                "type": notification.type.value,
                "title": notification.title,
                "content": notification.content,
                "related_task_id": notification.related_task_id,
                "read": notification.read,
                "created_at": notification.created_at.isoformat()
            }
            # Creamos una tarea asyncio para enviar la notificación sin bloquear
            asyncio.create_task(
                manager.send_notification(notification_data, notification.user_id)
            )
        except Exception as e:
            print(f"Error sending WebSocket notification: {e}")
            # No hacemos rollback, la notificación ya está guardada en BD

    def notify_task_assigned(self, task: Task, assigned_by_user: User):
        """
        Notificar cuando se asigna una tarea.
        """
        if not task.assignee_id or task.assignee_id == assigned_by_user.id:
            return

        title = "Nueva tarea asignada"
        content = f"{assigned_by_user.name} te asignó la tarea: {task.title}"

        self.create_notification(
            user_id=task.assignee_id,
            notification_type=NotificationType.TASK_ASSIGNED,
            title=title,
            content=content,
            related_task_id=task.id
        )

    def notify_task_status_changed(
            self,
            task: Task,
            changed_by_user: User,
            old_status: str,
            new_status: str
    ):
        """
        Notificar cuando cambia el estado de una tarea.
        """
        # Notificar al creador si no fue quien cambió
        if task.creator_id != changed_by_user.id:
            title = "Estado de tarea actualizado"
            content = (
                f"{changed_by_user.name} cambió el estado de "
                f"'{task.title}' de {old_status} a {new_status}"
            )
            self.create_notification(
                user_id=task.creator_id,
                notification_type=NotificationType.STATUS_CHANGED,
                title=title,
                content=content,
                related_task_id=task.id
            )

        # Notificar al asignado si no fue quien cambió ni el creador
        if (
                task.assignee_id
                and task.assignee_id != changed_by_user.id
                and task.assignee_id != task.creator_id
        ):
            title = "Estado de tarea actualizado"
            content = (
                f"{changed_by_user.name} cambió el estado de "
                f"'{task.title}' de {old_status} a {new_status}"
            )
            self.create_notification(
                user_id=task.assignee_id,
                notification_type=NotificationType.STATUS_CHANGED,
                title=title,
                content=content,
                related_task_id=task.id
            )

    def notify_comment_added(
            self,
            task: Task,
            comment_author: User,
            comment_content: str
    ):
        """
        Notificar cuando se agrega un comentario.
        """
        users_to_notify = set()

        # Creador de la tarea
        if task.creator_id != comment_author.id:
            users_to_notify.add(task.creator_id)
        # Asignado de la tarea
        if task.assignee_id and task.assignee_id != comment_author.id:
            users_to_notify.add(task.assignee_id)

        for user_id in users_to_notify:
            title = "Nuevo comentario"
            snippet = comment_content[:50] + ("..." if len(comment_content) > 50 else "")
            content = f"{comment_author.name} comentó en la tarea '{task.title}': {snippet}"

            self.create_notification(
                user_id=user_id,
                notification_type=NotificationType.COMMENT_ADDED,
                title=title,
                content=content,
                related_task_id=task.id
            )

    def notify_mentioned_users(
            self,
            task: Task,
            mentions: List[int],
            mention_author: User,
            comment_content: str
    ):
        """
        Notificar usuarios mencionados en un comentario.
        """
        for user_id in mentions:
            if user_id == mention_author.id:
                continue
            snippet = comment_content[:50] + ("..." if len(comment_content) > 50 else "")
            title = "Te mencionaron"
            content = f"{mention_author.name} te mencionó en la tarea '{task.title}': {snippet}"
            self.create_notification(
                user_id=user_id,
                notification_type=NotificationType.MENTION,
                title=title,
                content=content,
                related_task_id=task.id
            )

    def notify_due_date_reminders(self):
        """
        Crear recordatorios para tareas próximas a vencer.
        Se ejecuta como tarea programada.
        """
        tomorrow = datetime.utcnow() + timedelta(hours=24)
        now = datetime.utcnow()

        upcoming = (
            self.db.query(Task)
            .filter(
                Task.due_date.between(now, tomorrow),
                Task.status != "done",
                Task.assignee_id.isnot(None)
            )
            .all()
        )

        for task in upcoming:
            # Evitar duplicados del mismo día
            existing = (
                self.db.query(Notification)
                .filter(
                    Notification.user_id == task.assignee_id,
                    Notification.type == NotificationType.DUE_DATE_REMINDER,
                    Notification.related_task_id == task.id,
                    Notification.created_at >= datetime.utcnow().date()
                )
                .first()
            )
            if existing:
                continue

            time_left = task.due_date - now
            hours_left = int(time_left.total_seconds() / 3600)
            if hours_left <= 1:
                content = f"La tarea '{task.title}' vence en menos de 1 hora"
            else:
                content = f"La tarea '{task.title}' vence en {hours_left} horas"

            self.create_notification(
                user_id=task.assignee_id,
                notification_type=NotificationType.DUE_DATE_REMINDER,
                title="Tarea próxima a vencer",
                content=content,
                related_task_id=task.id
            )

    def get_user_notifications(
            self,
            user_id: int,
            read: Optional[bool] = None,
            limit: int = 20,
            offset: int = 0
    ) -> List[Notification]:
        """
        Obtener notificaciones de un usuario.
        """
        query = self.db.query(Notification).filter(Notification.user_id == user_id)
        if read is not None:
            query = query.filter(Notification.read == read)
        return (
            query.order_by(Notification.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    def mark_notification_as_read(self, notification_id: int, user_id: int) -> bool:
        """
        Marcar una notificación como leída.
        """
        notification = (
            self.db.query(Notification)
            .filter(Notification.id == notification_id, Notification.user_id == user_id)
            .first()
        )
        if not notification:
            return False
        notification.read = True
        self.db.commit()
        return True

    def mark_all_as_read(self, user_id: int) -> int:
        """
        Marcar todas las notificaciones como leídas.
        """
        updated = (
            self.db.query(Notification)
            .filter(Notification.user_id == user_id, Notification.read == False)
            .update({"read": True})
        )
        self.db.commit()
        return updated

    def get_unread_count(self, user_id: int) -> int:
        """
        Contar notificaciones no leídas.
        """
        return (
            self.db.query(Notification)
            .filter(Notification.user_id == user_id, Notification.read == False)
            .count()
        )

    def delete_old_notifications(self, days_old: int = 30) -> int:
        """
        Eliminar notificaciones más antiguas que `days_old` días.
        """
        cutoff = datetime.utcnow() - timedelta(days=days_old)
        deleted = (
            self.db.query(Notification)
            .filter(Notification.created_at < cutoff)
            .delete()
        )
        self.db.commit()
        return deleted

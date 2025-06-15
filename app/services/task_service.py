# app/services/task_service.py
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc
from typing import List, Optional
from datetime import datetime

from app.models import User, Task, Project, Team, TeamMember, ActivityLog
from app.schemas import TaskCreate, TaskUpdate, TaskStatus, TaskPriority

class TaskService:
    def __init__(self, db: Session):
        self.db = db

    def verify_team_access(self, user_id: int, project_id: int) -> bool:
        """
        Verificar que el usuario tiene acceso al proyecto (es miembro del equipo)
        """
        project = self.db.query(Project).filter(Project.id == project_id).first()
        if not project:
            return False

        membership = self.db.query(TeamMember).filter(
            and_(TeamMember.team_id == project.team_id, TeamMember.user_id == user_id)
        ).first()

        return membership is not None

    def get_task_with_access_check(self, user_id: int, task_id: int) -> Optional[Task]:
        """
        Obtener tarea verificando que el usuario tenga acceso
        """
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return None

        if not self.verify_team_access(user_id, task.project_id):
            return None

        return task

    def create_task(self, task_data: TaskCreate, creator_id: int) -> Task:
        """
        Crear nueva tarea con validaciones
        """
        # Verificar acceso al proyecto
        if not self.verify_team_access(creator_id, task_data.project_id):
            raise ValueError("No access to project")

        # Verificar que el assignee tenga acceso si se especifica
        if task_data.assignee_id:
            if not self.verify_team_access(task_data.assignee_id, task_data.project_id):
                raise ValueError("Assignee doesn't have access to project")

        # Crear tarea
        new_task = Task(
            project_id=task_data.project_id,
            title=task_data.title,
            description=task_data.description,
            priority=task_data.priority,
            assignee_id=task_data.assignee_id,
            creator_id=creator_id,
            due_date=task_data.due_date,
            estimated_hours=task_data.estimated_hours,
            tags=task_data.tags
        )

        self.db.add(new_task)
        self.db.commit()
        self.db.refresh(new_task)

        # Registrar actividad
        self.log_activity(new_task.id, creator_id, "created")

        return new_task

    def update_task(self, task_id: int, task_update: TaskUpdate, user_id: int) -> Task:
        """
        Actualizar tarea con logging de cambios
        """
        task = self.get_task_with_access_check(user_id, task_id)
        if not task:
            raise ValueError("Task not found or no access")

        # Guardar valores anteriores para el log
        old_values = {}
        update_data = task_update.dict(exclude_unset=True)

        for field, new_value in update_data.items():
            if field == "assignee_id" and new_value == 0:
                new_value = None

            old_value = getattr(task, field)
            if old_value != new_value:
                old_values[field] = str(old_value) if old_value is not None else None
                setattr(task, field, new_value)

        self.db.commit()
        self.db.refresh(task)

        # Registrar cambios en activity log
        for field, old_value in old_values.items():
            new_value = getattr(task, field)
            self.log_activity(
                task.id, user_id, "updated",
                field, old_value, str(new_value) if new_value is not None else None
            )

        return task

    def delete_task(self, task_id: int, user_id: int) -> bool:
        """
        Eliminar tarea (solo el creador)
        """
        task = self.get_task_with_access_check(user_id, task_id)
        if not task:
            return False

        if task.creator_id != user_id:
            raise ValueError("Only creator can delete task")

        # Log antes de eliminar
        self.log_activity(task.id, user_id, "deleted")

        self.db.delete(task)
        self.db.commit()

        return True

    def assign_task(self, task_id: int, assignee_id: Optional[int], user_id: int) -> Task:
        """
        Asignar tarea a usuario
        """
        task = self.get_task_with_access_check(user_id, task_id)
        if not task:
            raise ValueError("Task not found or no access")

        # Verificar que el assignee tenga acceso si no es None
        if assignee_id and not self.verify_team_access(assignee_id, task.project_id):
            raise ValueError("Assignee doesn't have access to project")

        old_assignee_id = task.assignee_id
        task.assignee_id = assignee_id

        self.db.commit()
        self.db.refresh(task)

        # Log de cambio de asignación
        self.log_activity(
            task.id, user_id, "assigned",
            "assignee_id",
            str(old_assignee_id) if old_assignee_id else None,
            str(assignee_id) if assignee_id else None
        )

        return task

    def change_task_status(self, task_id: int, new_status: TaskStatus, user_id: int) -> Task:
        """
        Cambiar estado de tarea
        """
        task = self.get_task_with_access_check(user_id, task_id)
        if not task:
            raise ValueError("Task not found or no access")

        old_status = task.status
        task.status = new_status

        self.db.commit()
        self.db.refresh(task)

        # Log de cambio de estado
        self.log_activity(
            task.id, user_id, "status_changed",
            "status", old_status.value, new_status.value
        )

        return task

    def get_user_tasks(self, user_id: int, status: Optional[TaskStatus] = None) -> List[Task]:
        """
        Obtener tareas asignadas al usuario
        """
        query = self.db.query(Task).filter(Task.assignee_id == user_id)

        if status:
            query = query.filter(Task.status == status)

        return query.order_by(desc(Task.created_at)).all()

    def get_overdue_tasks(self, user_id: int) -> List[Task]:
        """
        Obtener tareas vencidas del usuario
        """
        now = datetime.utcnow()

        # Tareas del usuario o de equipos donde es miembro
        tasks = self.db.query(Task).join(Project).join(Team).join(TeamMember).filter(
            and_(
                or_(
                    Task.assignee_id == user_id,
                    TeamMember.user_id == user_id
                ),
                Task.due_date < now,
                Task.status != TaskStatus.DONE
            )
        ).order_by(Task.due_date).all()

        return tasks

    def bulk_update_tasks(self, task_ids: List[int], updates: TaskUpdate, user_id: int) -> int:
        """
        Actualizar múltiples tareas
        """
        updated_count = 0

        for task_id in task_ids:
            try:
                self.update_task(task_id, updates, user_id)
                updated_count += 1
            except ValueError:
                # Skip tasks without access
                continue

        return updated_count

    def clone_task(self, task_id: int, user_id: int) -> Task:
        """
        Clonar tarea existente
        """
        original_task = self.get_task_with_access_check(user_id, task_id)
        if not original_task:
            raise ValueError("Task not found or no access")

        # Crear copia
        cloned_task = Task(
            project_id=original_task.project_id,
            title=f"{original_task.title} (Copy)",
            description=original_task.description,
            priority=original_task.priority,
            creator_id=user_id,
            estimated_hours=original_task.estimated_hours,
            tags=original_task.tags.copy() if original_task.tags else []
        )

        self.db.add(cloned_task)
        self.db.commit()
        self.db.refresh(cloned_task)

        # Log de clonado
        self.log_activity(cloned_task.id, user_id, "cloned", "original_task_id", None, str(task_id))

        return cloned_task

    def log_activity(self, task_id: int, user_id: int, action: str,
                     field_name: Optional[str] = None,
                     old_value: Optional[str] = None,
                     new_value: Optional[str] = None):
        """
        Registrar actividad en el log
        """
        activity = ActivityLog(
            task_id=task_id,
            user_id=user_id,
            action=action,
            field_name=field_name,
            old_value=old_value,
            new_value=new_value
        )

        self.db.add(activity)
        self.db.commit()
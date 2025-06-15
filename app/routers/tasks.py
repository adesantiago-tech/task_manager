# app/routers/tasks.py
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc
from typing import List, Optional
from datetime import datetime
from app.database import get_db
from app.models import User, Task, Project, Team, TeamMember
from app.schemas import (
    TaskCreate, TaskUpdate, TaskResponse, TaskSummary, TaskBulkUpdate,
    TaskFilters, PaginatedResponse, TaskStatus, TaskPriority
)
from app.dependencies.auth import get_current_user

router = APIRouter(prefix="/api/tasks", tags=["Tasks"])

def verify_team_access(user_id: int, project_id: int, db: Session) -> bool:
    """
    Verificar que el usuario tiene acceso al proyecto (es miembro del equipo)
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        return False

    membership = db.query(TeamMember).filter(
        and_(TeamMember.team_id == project.team_id, TeamMember.user_id == user_id)
    ).first()

    return membership is not None

def verify_task_access(user_id: int, task_id: int, db: Session) -> Task:
    """
    Verificar que el usuario tiene acceso a la tarea y devolverla
    """
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    if not verify_team_access(user_id, task.project_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this task"
        )

    return task

# =====================
# CRUD DE TAREAS
# =====================

@router.post("/", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
        task_data: TaskCreate,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Crear nueva tarea
    Solo miembros del equipo pueden crear tareas en el proyecto
    """
    # Verificar acceso al proyecto
    if not verify_team_access(current_user.id, task_data.project_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this project"
        )

    # Verificar que el assignee (si hay) también tenga acceso al proyecto
    if task_data.assignee_id:
        if not verify_team_access(task_data.assignee_id, task_data.project_id, db):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assignee doesn't have access to this project"
            )

    # Crear tarea
    new_task = Task(
        project_id=task_data.project_id,
        title=task_data.title,
        description=task_data.description,
        priority=task_data.priority,
        assignee_id=task_data.assignee_id,
        creator_id=current_user.id,
        due_date=task_data.due_date,
        estimated_hours=task_data.estimated_hours,
        tags=task_data.tags
    )

    db.add(new_task)
    db.commit()
    db.refresh(new_task)

    return new_task

@router.get("/", response_model=List[TaskResponse])
def get_tasks(
        # Filtros
        project_id: Optional[int] = Query(None, description="Filter by project ID"),
        assignee_id: Optional[int] = Query(None, description="Filter by assignee ID"),
        creator_id: Optional[int] = Query(None, description="Filter by creator ID"),
        status: Optional[TaskStatus] = Query(None, description="Filter by status"),
        priority: Optional[TaskPriority] = Query(None, description="Filter by priority"),
        due_date_from: Optional[datetime] = Query(None, description="Filter tasks due from this date"),
        due_date_to: Optional[datetime] = Query(None, description="Filter tasks due until this date"),
        search: Optional[str] = Query(None, description="Search in title and description"),
        overdue: Optional[bool] = Query(None, description="Filter overdue tasks"),

        # Paginación
        page: int = Query(1, ge=1, description="Page number"),
        limit: int = Query(20, ge=1, le=100, description="Items per page"),

        # Ordenamiento
        sort_by: str = Query("created_at", description="Sort by field"),
        sort_order: str = Query("desc", regex="^(asc|desc)$", description="Sort order"),

        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Obtener tareas con filtros avanzados
    Solo tareas de proyectos donde el usuario es miembro
    """
    # Base query: solo tareas de equipos donde el usuario es miembro
    query = db.query(Task).join(Project).join(Team).join(TeamMember).filter(
        TeamMember.user_id == current_user.id
    )

    # Aplicar filtros
    if project_id:
        if not verify_team_access(current_user.id, project_id, db):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this project"
            )
        query = query.filter(Task.project_id == project_id)

    if assignee_id:
        query = query.filter(Task.assignee_id == assignee_id)

    if creator_id:
        query = query.filter(Task.creator_id == creator_id)

    if status:
        query = query.filter(Task.status == status)

    if priority:
        query = query.filter(Task.priority == priority)

    if due_date_from:
        query = query.filter(Task.due_date >= due_date_from)

    if due_date_to:
        query = query.filter(Task.due_date <= due_date_to)

    if search:
        search_term = f"%{search}%"
        query = query.filter(
            or_(
                Task.title.ilike(search_term),
                Task.description.ilike(search_term)
            )
        )

    if overdue:
        now = datetime.utcnow()
        if overdue:
            query = query.filter(
                and_(
                    Task.due_date < now,
                    Task.status != TaskStatus.DONE
                )
            )
        else:
            query = query.filter(
                or_(
                    Task.due_date >= now,
                    Task.due_date.is_(None),
                    Task.status == TaskStatus.DONE
                )
            )

    # Aplicar ordenamiento
    if hasattr(Task, sort_by):
        order_col = getattr(Task, sort_by)
        if sort_order == "desc":
            query = query.order_by(desc(order_col))
        else:
            query = query.order_by(order_col)

    # Aplicar paginación
    offset = (page - 1) * limit
    tasks = query.offset(offset).limit(limit).all()

    return tasks

@router.get("/my-tasks", response_model=List[TaskSummary])
def get_my_tasks(
        status: Optional[TaskStatus] = Query(None, description="Filter by status"),
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Obtener tareas asignadas al usuario actual
    """
    query = db.query(Task).filter(Task.assignee_id == current_user.id)

    if status:
        query = query.filter(Task.status == status)

    tasks = query.order_by(desc(Task.created_at)).all()
    return tasks

@router.get("/overdue", response_model=List[TaskSummary])
def get_overdue_tasks(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Obtener tareas vencidas del usuario
    """
    now = datetime.utcnow()

    tasks = db.query(Task).join(Project).join(Team).join(TeamMember).filter(
        and_(
            TeamMember.user_id == current_user.id,
            Task.due_date < now,
            Task.status != TaskStatus.DONE
        )
    ).order_by(Task.due_date).all()

    return tasks

@router.get("/{task_id}", response_model=TaskResponse)
def get_task_by_id(
        task_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Obtener tarea por ID
    """
    task = verify_task_access(current_user.id, task_id, db)
    return task

@router.put("/{task_id}", response_model=TaskResponse)
def update_task(
        task_id: int,
        task_update: TaskUpdate,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Actualizar tarea
    Solo el asignado, creador o miembros del equipo pueden actualizar
    """
    task = verify_task_access(current_user.id, task_id, db)

    # Verificar que el nuevo assignee (si hay) tenga acceso al proyecto
    if task_update.assignee_id is not None:
        if task_update.assignee_id != 0:  # 0 significa quitar asignación
            if not verify_team_access(task_update.assignee_id, task.project_id, db):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="New assignee doesn't have access to this project"
                )

    # Actualizar campos
    update_data = task_update.dict(exclude_unset=True)

    # Manejar assignee_id especial (0 = None)
    if "assignee_id" in update_data and update_data["assignee_id"] == 0:
        update_data["assignee_id"] = None

    for field, value in update_data.items():
        setattr(task, field, value)

    db.commit()
    db.refresh(task)

    return task

@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
        task_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Eliminar tarea
    Solo el creador o admin del equipo pueden eliminar
    """
    task = verify_task_access(current_user.id, task_id, db)

    # Solo el creador puede eliminar (por simplicidad)
    # En el futuro se puede agregar lógica para admins del equipo
    if task.creator_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only task creator can delete the task"
        )

    db.delete(task)
    db.commit()

@router.post("/{task_id}/clone", response_model=TaskResponse)
def clone_task(
        task_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Clonar tarea existente
    """
    original_task = verify_task_access(current_user.id, task_id, db)

    # Crear copia
    cloned_task = Task(
        project_id=original_task.project_id,
        title=f"{original_task.title} (Copy)",
        description=original_task.description,
        priority=original_task.priority,
        creator_id=current_user.id,
        estimated_hours=original_task.estimated_hours,
        tags=original_task.tags.copy() if original_task.tags else []
    )

    db.add(cloned_task)
    db.commit()
    db.refresh(cloned_task)

    return cloned_task

# =====================
# BULK OPERATIONS
# =====================

@router.post("/bulk-update", status_code=status.HTTP_200_OK)
def bulk_update_tasks(
        bulk_update: TaskBulkUpdate,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Actualizar múltiples tareas a la vez
    Útil para cambiar estado de varias tareas, asignar en lote, etc.
    """
    if not bulk_update.task_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No task IDs provided"
        )

    # Verificar acceso a todas las tareas
    tasks = []
    for task_id in bulk_update.task_ids:
        task = verify_task_access(current_user.id, task_id, db)
        tasks.append(task)

    # Verificar nuevo assignee si se está cambiando
    if bulk_update.updates.assignee_id is not None:
        if bulk_update.updates.assignee_id != 0:
            # Verificar que el assignee tenga acceso a todos los proyectos
            project_ids = {task.project_id for task in tasks}
            for project_id in project_ids:
                if not verify_team_access(bulk_update.updates.assignee_id, project_id, db):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Assignee doesn't have access to project {project_id}"
                    )

    # Aplicar actualizaciones
    update_data = bulk_update.updates.dict(exclude_unset=True)

    # Manejar assignee_id especial
    if "assignee_id" in update_data and update_data["assignee_id"] == 0:
        update_data["assignee_id"] = None

    updated_count = 0
    for task in tasks:
        for field, value in update_data.items():
            setattr(task, field, value)
        updated_count += 1

    db.commit()

    return {
        "message": f"Successfully updated {updated_count} tasks",
        "updated_task_ids": bulk_update.task_ids
    }
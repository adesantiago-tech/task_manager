# app/routers/dashboard.py
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_, func, desc, case, or_
from typing import List, Dict, Any
from datetime import datetime, timedelta

from app.database import get_db
from app.models import (
    User, Task, Project, Team, TeamMember, Comment, ActivityLog,
    TaskStatus, TaskPriority, TeamMemberRole
)
from app.schemas import (
    PersonalDashboard, TeamDashboard, TaskStats, TaskSummary,
    ActivityLogResponse, UserSummary, TeamResponse
)
from app.dependencies.auth import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])

def calculate_task_stats(query) -> TaskStats:
    """
    Calcular estadísticas de tareas desde un query
    """
    # Alternativa más compatible: usar filter en lugar de case
    todo_count = query.filter(Task.status == TaskStatus.TODO).count()
    in_progress_count = query.filter(Task.status == TaskStatus.IN_PROGRESS).count()
    review_count = query.filter(Task.status == TaskStatus.REVIEW).count()
    done_count = query.filter(Task.status == TaskStatus.DONE).count()

    return TaskStats(
        todo=todo_count,
        in_progress=in_progress_count,
        review=review_count,
        done=done_count
    )

# =====================
# DASHBOARD PERSONAL
# =====================

@router.get("/personal", response_model=PersonalDashboard)
def get_personal_dashboard(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Dashboard personal del usuario
    Incluye sus tareas, deadlines próximos, actividad reciente
    """
    # Estadísticas de tareas asignadas al usuario
    my_tasks_query = db.query(Task).filter(Task.assignee_id == current_user.id)
    my_tasks_stats = calculate_task_stats(my_tasks_query)

    # Contar tareas asignadas total
    assigned_tasks_count = my_tasks_query.count()

    # Tareas vencidas (overdue)
    now = datetime.utcnow()
    overdue_tasks_count = my_tasks_query.filter(
        and_(
            Task.due_date < now,
            Task.status != TaskStatus.DONE
        )
    ).count()

    # Próximos deadlines (próximos 7 días)
    upcoming_deadline = now + timedelta(days=7)
    upcoming_tasks = my_tasks_query.filter(
        and_(
            Task.due_date.between(now, upcoming_deadline),
            Task.status != TaskStatus.DONE
        )
    ).order_by(Task.due_date).limit(5).all()

    # Actividad reciente en tareas del usuario (últimos 10)
    recent_activity = db.query(ActivityLog).join(Task).filter(
        or_(
            Task.assignee_id == current_user.id,
            Task.creator_id == current_user.id,
            ActivityLog.user_id == current_user.id
        )
    ).order_by(desc(ActivityLog.created_at)).limit(10).all()

    # Crear TaskSummary para upcoming tasks
    upcoming_deadlines = []
    for task in upcoming_tasks:
        task_summary = TaskSummary(
            id=task.id,
            title=task.title,
            status=task.status,
            priority=task.priority,
            due_date=task.due_date
        )

        # Agregar assignee si existe
        if task.assignee:
            task_summary.assignee = UserSummary(
                id=task.assignee.id,
                name=task.assignee.name,
                email=task.assignee.email,
                avatar_url=task.assignee.avatar_url
            )

        upcoming_deadlines.append(task_summary)

    return PersonalDashboard(
        user=UserSummary(
            id=current_user.id,
            name=current_user.name,
            email=current_user.email,
            avatar_url=current_user.avatar_url
        ),
        my_tasks=my_tasks_stats,
        assigned_tasks_count=assigned_tasks_count,
        overdue_tasks_count=overdue_tasks_count,
        upcoming_deadlines=upcoming_deadlines,
        recent_activity=recent_activity
    )

# =====================
# DASHBOARD DE EQUIPO
# =====================

@router.get("/team/{team_id}", response_model=TeamDashboard)
def get_team_dashboard(
        team_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Dashboard del equipo
    Solo miembros del equipo pueden verlo
    """
    # Verificar que es miembro del equipo
    membership = db.query(TeamMember).filter(
        and_(TeamMember.team_id == team_id, TeamMember.user_id == current_user.id)
    ).first()

    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this team"
        )

    # Obtener equipo
    team = db.query(Team).filter(Team.id == team_id).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )

    # Estadísticas de tareas del equipo
    team_tasks_query = db.query(Task).join(Project).filter(Project.team_id == team_id)
    team_tasks_stats = calculate_task_stats(team_tasks_query)

    # Miembros activos
    active_members_count = db.query(TeamMember).filter(TeamMember.team_id == team_id).count()

    # Productividad del equipo (últimos 30 días)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)

    completed_tasks_30d = team_tasks_query.filter(
        and_(
            Task.status == TaskStatus.DONE,
            Task.updated_at >= thirty_days_ago
        )
    ).count()

    total_tasks_30d = team_tasks_query.filter(
        Task.created_at >= thirty_days_ago
    ).count()

    # Calcular tasa de completado
    completion_rate = (completed_tasks_30d / total_tasks_30d * 100) if total_tasks_30d > 0 else 0
    tasks_per_member = team_tasks_query.count() / active_members_count if active_members_count > 0 else 0

    # Tareas recientes del equipo
    recent_tasks_data = team_tasks_query.order_by(desc(Task.created_at)).limit(10).all()

    # Crear TaskSummary para recent tasks
    recent_tasks = []
    for task in recent_tasks_data:
        task_summary = TaskSummary(
            id=task.id,
            title=task.title,
            status=task.status,
            priority=task.priority,
            due_date=task.due_date
        )

        # Agregar assignee si existe
        if task.assignee:
            task_summary.assignee = UserSummary(
                id=task.assignee.id,
                name=task.assignee.name,
                email=task.assignee.email,
                avatar_url=task.assignee.avatar_url
            )

        recent_tasks.append(task_summary)

    # Crear objeto de productividad
    team_productivity = {
        "completed_tasks_last_30_days": completed_tasks_30d,
        "total_tasks_last_30_days": total_tasks_30d,
        "completion_rate": round(completion_rate, 2),
        "tasks_per_member": round(tasks_per_member, 2)
    }

    return TeamDashboard(
        team=TeamResponse(
            id=team.id,
            name=team.name,
            description=team.description,
            owner_id=team.owner_id,
            created_at=team.created_at,
            updated_at=team.updated_at,
            owner=UserSummary(
                id=team.owner.id,
                name=team.owner.name,
                email=team.owner.email,
                avatar_url=team.owner.avatar_url
            ),
            member_count=active_members_count
        ),
        team_tasks=team_tasks_stats,
        team_productivity=team_productivity,
        active_members=active_members_count,
        recent_tasks=recent_tasks
    )

# =====================
# MÉTRICAS SIMPLES
# =====================

@router.get("/stats/overview")
def get_stats_overview(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Overview rápido de estadísticas del usuario
    """
    # Tareas del usuario
    my_tasks = db.query(Task).filter(Task.assignee_id == current_user.id)

    # Equipos del usuario
    my_teams_count = db.query(TeamMember).filter(TeamMember.user_id == current_user.id).count()

    # Proyectos activos donde participa
    active_projects = db.query(Project).join(Team).join(TeamMember).filter(
        and_(
            TeamMember.user_id == current_user.id,
            Project.status == "active"
        )
    ).count()

    # Comentarios realizados (último mes)
    last_month = datetime.utcnow() - timedelta(days=30)
    comments_count = db.query(Comment).filter(
        and_(
            Comment.user_id == current_user.id,
            Comment.created_at >= last_month
        )
    ).count()

    return {
        "user_id": current_user.id,
        "total_tasks_assigned": my_tasks.count(),
        "pending_tasks": my_tasks.filter(Task.status != TaskStatus.DONE).count(),
        "completed_tasks": my_tasks.filter(Task.status == TaskStatus.DONE).count(),
        "teams_count": my_teams_count,
        "active_projects": active_projects,
        "comments_last_month": comments_count
    }

@router.get("/stats/team/{team_id}/overview")
def get_team_stats_overview(
        team_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Overview rápido de estadísticas del equipo
    """
    # Verificar que es miembro del equipo
    membership = db.query(TeamMember).filter(
        and_(TeamMember.team_id == team_id, TeamMember.user_id == current_user.id)
    ).first()

    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this team"
        )

    # Tareas del equipo
    team_tasks = db.query(Task).join(Project).filter(Project.team_id == team_id)

    # Proyectos del equipo
    projects_count = db.query(Project).filter(Project.team_id == team_id).count()
    active_projects = db.query(Project).filter(
        and_(Project.team_id == team_id, Project.status == "active")
    ).count()

    # Miembros del equipo
    members_count = db.query(TeamMember).filter(TeamMember.team_id == team_id).count()

    return {
        "team_id": team_id,
        "total_tasks": team_tasks.count(),
        "pending_tasks": team_tasks.filter(Task.status != TaskStatus.DONE).count(),
        "completed_tasks": team_tasks.filter(Task.status == TaskStatus.DONE).count(),
        "total_projects": projects_count,
        "active_projects": active_projects,
        "members_count": members_count
    }
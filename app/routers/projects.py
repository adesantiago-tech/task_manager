# app/routers/projects.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import List
from app.models import Task  # ← FALTA ESTE IMPORT
from app.database import get_db
from app.models import User, Project, Team, TeamMember
from app.schemas import ProjectCreate, ProjectUpdate, ProjectResponse, ProjectStatus
from app.dependencies.auth import get_current_user

router = APIRouter(prefix="/api/projects", tags=["Projects"])

def verify_team_membership(user_id: int, team_id: int, db: Session) -> bool:
    """
    Verificar que el usuario es miembro del equipo
    """
    membership = db.query(TeamMember).filter(
        and_(TeamMember.team_id == team_id, TeamMember.user_id == user_id)
    ).first()
    return membership is not None

@router.post("/", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
        project_data: ProjectCreate,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Crear nuevo proyecto
    Solo miembros del equipo pueden crear proyectos
    """
    # Verificar que el usuario es miembro del equipo
    if not verify_team_membership(current_user.id, project_data.team_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this team"
        )

    # Verificar que el equipo existe
    team = db.query(Team).filter(Team.id == project_data.team_id).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )

    # Crear proyecto
    new_project = Project(
        team_id=project_data.team_id,
        name=project_data.name,
        description=project_data.description
    )

    db.add(new_project)
    db.commit()
    db.refresh(new_project)

    return new_project

@router.get("/", response_model=List[ProjectResponse])
def get_projects(
        team_id: int = None,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Obtener proyectos
    Si se especifica team_id, solo proyectos de ese equipo
    Si no, todos los proyectos de equipos donde el usuario es miembro
    """
    if team_id:
        # Verificar acceso al equipo
        if not verify_team_membership(current_user.id, team_id, db):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not a member of this team"
            )

        projects = db.query(Project).filter(Project.team_id == team_id).all()
    else:
        # Todos los proyectos de equipos donde es miembro
        projects = db.query(Project).join(Team).join(TeamMember).filter(
            TeamMember.user_id == current_user.id
        ).all()

    # Agregar task count para cada proyecto
    for project in projects:
        project.task_count = db.query(Task).filter(Task.project_id == project.id).count()

    return projects

@router.get("/{project_id}", response_model=ProjectResponse)
def get_project_by_id(
        project_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Obtener proyecto por ID
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    # Verificar acceso
    if not verify_team_membership(current_user.id, project.team_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this project"
        )

    # Agregar task count
    project.task_count = db.query(Task).filter(Task.project_id == project.id).count()

    return project

@router.put("/{project_id}", response_model=ProjectResponse)
def update_project(
        project_id: int,
        project_update: ProjectUpdate,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Actualizar proyecto
    Solo miembros del equipo pueden actualizar
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    # Verificar acceso
    if not verify_team_membership(current_user.id, project.team_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this project"
        )

    # Actualizar campos
    update_data = project_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(project, field, value)

    db.commit()
    db.refresh(project)

    return project

@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
        project_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Eliminar proyecto
    Solo miembros del equipo pueden eliminar
    CUIDADO: Esto eliminará todas las tareas del proyecto
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    # Verificar acceso
    if not verify_team_membership(current_user.id, project.team_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this project"
        )

    # Verificar que no tenga tareas (para seguridad)
    task_count = db.query(Task).filter(Task.project_id == project_id).count()
    if task_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete project with {task_count} tasks. Archive it instead or delete tasks first."
        )

    db.delete(project)
    db.commit()

@router.post("/{project_id}/archive", response_model=ProjectResponse)
def archive_project(
        project_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Archivar proyecto
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    # Verificar acceso
    if not verify_team_membership(current_user.id, project.team_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this project"
        )

    project.status = ProjectStatus.ARCHIVED
    db.commit()
    db.refresh(project)

    return project

@router.post("/{project_id}/unarchive", response_model=ProjectResponse)
def unarchive_project(
        project_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Desarchivar proyecto
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    # Verificar acceso
    if not verify_team_membership(current_user.id, project.team_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this project"
        )

    project.status = ProjectStatus.ACTIVE
    db.commit()
    db.refresh(project)

    return project
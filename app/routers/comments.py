# app/routers/comments.py
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_, desc
from typing import List

from app.database import get_db
from app.models import User, Task, Comment, Project, Team, TeamMember
from app.schemas import CommentCreate, CommentUpdate, CommentResponse
from app.dependencies.auth import get_current_user

router = APIRouter(prefix="/api", tags=["Comments"])

def verify_task_access(user_id: int, task_id: int, db: Session) -> Task:
    """
    Verificar que el usuario tiene acceso a la tarea
    """
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    # Verificar que es miembro del equipo del proyecto
    project = db.query(Project).filter(Project.id == task.project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    membership = db.query(TeamMember).filter(
        and_(TeamMember.team_id == project.team_id, TeamMember.user_id == user_id)
    ).first()

    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this task"
        )

    return task

def verify_comment_access(user_id: int, comment_id: int, db: Session) -> Comment:
    """
    Verificar que el usuario tiene acceso al comentario
    """
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comment not found"
        )

    # Verificar acceso a la tarea
    verify_task_access(user_id, comment.task_id, db)

    return comment

# =====================
# CRUD DE COMENTARIOS
# =====================

@router.post("/tasks/{task_id}/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
def create_comment(
        task_id: int,
        comment_data: CommentCreate,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Agregar comentario a una tarea
    Solo miembros del equipo pueden comentar
    """
    # Verificar acceso a la tarea
    task = verify_task_access(current_user.id, task_id, db)

    # Verificar que las menciones son válidas (usuarios del equipo)
    if comment_data.mentions:
        project = db.query(Project).filter(Project.id == task.project_id).first()
        team_member_ids = db.query(TeamMember.user_id).filter(
            TeamMember.team_id == project.team_id
        ).subquery()

        valid_mentions = db.query(User.id).filter(
            User.id.in_(comment_data.mentions),
            User.id.in_(team_member_ids)
        ).all()

        valid_mention_ids = [user.id for user in valid_mentions]
        invalid_mentions = set(comment_data.mentions) - set(valid_mention_ids)

        if invalid_mentions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid mentions: {list(invalid_mentions)}. Users must be team members."
            )

    # Crear comentario
    new_comment = Comment(
        task_id=task_id,
        user_id=current_user.id,
        content=comment_data.content,
        mentions=comment_data.mentions
    )

    db.add(new_comment)
    db.commit()
    db.refresh(new_comment)

    # TODO: Enviar notificaciones a usuarios mencionados

    return new_comment

@router.get("/tasks/{task_id}/comments", response_model=List[CommentResponse])
def get_task_comments(
        task_id: int,
        page: int = Query(1, ge=1, description="Page number"),
        limit: int = Query(20, ge=1, le=100, description="Comments per page"),
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Obtener comentarios de una tarea
    Ordenados del más reciente al más antiguo
    """
    # Verificar acceso a la tarea
    verify_task_access(current_user.id, task_id, db)

    # Obtener comentarios con paginación
    offset = (page - 1) * limit
    comments = db.query(Comment).filter(
        Comment.task_id == task_id
    ).order_by(desc(Comment.created_at)).offset(offset).limit(limit).all()

    return comments

@router.put("/comments/{comment_id}", response_model=CommentResponse)
def update_comment(
        comment_id: int,
        comment_update: CommentUpdate,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Actualizar comentario
    Solo el autor puede editar su comentario
    """
    # Verificar acceso al comentario
    comment = verify_comment_access(current_user.id, comment_id, db)

    # Verificar que es el autor
    if comment.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only edit your own comments"
        )

    # Actualizar contenido
    comment.content = comment_update.content

    db.commit()
    db.refresh(comment)

    return comment

@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
        comment_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Eliminar comentario
    Solo el autor puede eliminar su comentario
    """
    # Verificar acceso al comentario
    comment = verify_comment_access(current_user.id, comment_id, db)

    # Verificar que es el autor
    if comment.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only delete your own comments"
        )

    db.delete(comment)
    db.commit()

@router.get("/comments/{comment_id}", response_model=CommentResponse)
def get_comment_by_id(
        comment_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Obtener comentario específico por ID
    """
    comment = verify_comment_access(current_user.id, comment_id, db)
    return comment
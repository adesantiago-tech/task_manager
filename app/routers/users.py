# app/routers/users.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import UserResponse, UserUpdate, UserSummary
from app.dependencies.auth import get_current_user

router = APIRouter(prefix="/api/users", tags=["Users"])

@router.get("/me", response_model=UserResponse)
def get_current_user_profile(current_user: User = Depends(get_current_user)):
    """
    Obtener perfil del usuario actual
    """
    return current_user

@router.put("/me", response_model=UserResponse)
def update_current_user_profile(
        user_update: UserUpdate,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Actualizar perfil del usuario actual
    """
    # Actualizar campos si están presentes
    if user_update.name is not None:
        current_user.name = user_update.name

    if user_update.avatar_url is not None:
        current_user.avatar_url = user_update.avatar_url

    db.commit()
    db.refresh(current_user)

    return current_user

@router.get("/{user_id}", response_model=UserSummary)
def get_user_by_id(
        user_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Obtener información básica de otro usuario por ID
    Solo para usuarios autenticados
    """
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    return user

@router.get("/", response_model=list[UserSummary])
def search_users(
        q: str = "",
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Buscar usuarios por nombre o email
    Para invitaciones a equipos
    """
    if len(q) < 2:
        return []

    users = db.query(User).filter(
        User.is_active == True,
        (User.name.ilike(f"%{q}%") | User.email.ilike(f"%{q}%"))
    ).limit(10).all()

    return users
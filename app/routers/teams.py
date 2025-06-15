# app/routers/teams.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import List
from datetime import datetime, timedelta

from app.database import get_db
from app.models import User, Team, TeamMember, TeamInvitation
from app.schemas import (
    TeamCreate, TeamUpdate, TeamResponse, TeamWithMembers,
    TeamMemberResponse, TeamInvitationCreate, TeamInvitationResponse
)
from app.dependencies.auth import get_current_user
from app.models import TeamMemberRole, InvitationStatus

router = APIRouter(prefix="/api/teams", tags=["Teams"])

# =====================
# CRUD DE EQUIPOS
# =====================

@router.post("/", response_model=TeamResponse, status_code=status.HTTP_201_CREATED)
def create_team(
        team_data: TeamCreate,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Crear nuevo equipo
    El usuario que lo crea se convierte en owner automáticamente
    """
    # Crear equipo
    new_team = Team(
        name=team_data.name,
        description=team_data.description,
        owner_id=current_user.id
    )

    db.add(new_team)
    db.commit()
    db.refresh(new_team)

    # Agregar al usuario como owner en la tabla de membresías
    team_member = TeamMember(
        team_id=new_team.id,
        user_id=current_user.id,
        role=TeamMemberRole.OWNER
    )

    db.add(team_member)
    db.commit()

    return new_team

@router.get("/", response_model=List[TeamResponse])
def get_my_teams(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Obtener todos los equipos del usuario actual
    """
    teams = db.query(Team).join(TeamMember).filter(
        TeamMember.user_id == current_user.id
    ).all()

    # Agregar count de miembros
    for team in teams:
        team.member_count = db.query(TeamMember).filter(
            TeamMember.team_id == team.id
        ).count()

    return teams

@router.get("/{team_id}", response_model=TeamWithMembers)
def get_team_details(
        team_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Obtener detalles de un equipo específico
    Solo miembros del equipo pueden verlo
    """
    # Verificar que el usuario es miembro del equipo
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

    # Obtener miembros
    members = db.query(TeamMember).filter(TeamMember.team_id == team_id).all()

    return {
        **team.__dict__,
        "members": members
    }

@router.put("/{team_id}", response_model=TeamResponse)
def update_team(
        team_id: int,
        team_update: TeamUpdate,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Actualizar equipo
    Solo owner o admin pueden actualizar
    """
    # Verificar permisos
    membership = db.query(TeamMember).filter(
        and_(
            TeamMember.team_id == team_id,
            TeamMember.user_id == current_user.id,
            TeamMember.role.in_([TeamMemberRole.OWNER, TeamMemberRole.ADMIN])
        )
    ).first()

    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only team owner or admin can update team"
        )

    # Obtener y actualizar equipo
    team = db.query(Team).filter(Team.id == team_id).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )

    # Actualizar campos
    if team_update.name is not None:
        team.name = team_update.name
    if team_update.description is not None:
        team.description = team_update.description

    db.commit()
    db.refresh(team)

    return team

@router.delete("/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_team(
        team_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Eliminar equipo
    Solo el owner puede eliminar
    """
    # Verificar que es owner
    team = db.query(Team).filter(
        and_(Team.id == team_id, Team.owner_id == current_user.id)
    ).first()

    if not team:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only team owner can delete team"
        )

    db.delete(team)
    db.commit()

# =====================
# GESTIÓN DE MIEMBROS
# =====================

@router.get("/{team_id}/members", response_model=List[TeamMemberResponse])
def get_team_members(
        team_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Obtener lista de miembros del equipo
    """
    # Verificar que es miembro
    membership = db.query(TeamMember).filter(
        and_(TeamMember.team_id == team_id, TeamMember.user_id == current_user.id)
    ).first()

    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this team"
        )

    members = db.query(TeamMember).filter(TeamMember.team_id == team_id).all()
    return members

@router.delete("/{team_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_team_member(
        team_id: int,
        user_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Remover miembro del equipo
    Solo owner/admin pueden remover otros miembros
    Un usuario puede removerse a sí mismo (salir del equipo)
    """
    # Verificar permisos
    if user_id != current_user.id:
        # Solo owner/admin pueden remover otros
        admin_membership = db.query(TeamMember).filter(
            and_(
                TeamMember.team_id == team_id,
                TeamMember.user_id == current_user.id,
                TeamMember.role.in_([TeamMemberRole.OWNER, TeamMemberRole.ADMIN])
            )
        ).first()

        if not admin_membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only team owner or admin can remove members"
            )

    # No permitir que el owner se remueva a sí mismo
    team = db.query(Team).filter(Team.id == team_id).first()
    if team and team.owner_id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Team owner cannot leave the team. Transfer ownership first."
        )

    # Remover membresía
    membership = db.query(TeamMember).filter(
        and_(TeamMember.team_id == team_id, TeamMember.user_id == user_id)
    ).first()

    if not membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User is not a member of this team"
        )

    db.delete(membership)
    db.commit()

# =====================
# SISTEMA DE INVITACIONES
# =====================

@router.post("/{team_id}/invite", response_model=TeamInvitationResponse, status_code=status.HTTP_201_CREATED)
def invite_user_to_team(
        team_id: int,
        invitation_data: TeamInvitationCreate,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Invitar usuario al equipo por email
    Solo owner/admin pueden invitar
    """
    # Verificar permisos
    membership = db.query(TeamMember).filter(
        and_(
            TeamMember.team_id == team_id,
            TeamMember.user_id == current_user.id,
            TeamMember.role.in_([TeamMemberRole.OWNER, TeamMemberRole.ADMIN])
        )
    ).first()

    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only team owner or admin can invite members"
        )

    # Verificar que el equipo existe
    team = db.query(Team).filter(Team.id == team_id).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )

    # Verificar si el usuario ya es miembro
    existing_user = db.query(User).filter(User.email == invitation_data.email).first()
    if existing_user:
        existing_membership = db.query(TeamMember).filter(
            and_(TeamMember.team_id == team_id, TeamMember.user_id == existing_user.id)
        ).first()
        if existing_membership:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User is already a member of this team"
            )

    # Verificar si ya hay una invitación pendiente
    existing_invitation = db.query(TeamInvitation).filter(
        and_(
            TeamInvitation.team_id == team_id,
            TeamInvitation.email == invitation_data.email,
            TeamInvitation.status == InvitationStatus.PENDING
        )
    ).first()

    if existing_invitation:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="There is already a pending invitation for this email"
        )

    # Crear invitación
    expires_at = datetime.utcnow() + timedelta(days=7)  # Expira en 7 días

    new_invitation = TeamInvitation(
        team_id=team_id,
        email=invitation_data.email,
        invited_by=current_user.id,
        expires_at=expires_at
    )

    db.add(new_invitation)
    db.commit()
    db.refresh(new_invitation)

    # TODO: Enviar email de invitación aquí

    return new_invitation

@router.get("/invitations", response_model=List[TeamInvitationResponse])
def get_my_invitations(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Obtener invitaciones pendientes del usuario actual
    """
    invitations = db.query(TeamInvitation).filter(
        and_(
            TeamInvitation.email == current_user.email,
            TeamInvitation.status == InvitationStatus.PENDING,
            TeamInvitation.expires_at > datetime.utcnow()
        )
    ).all()

    return invitations

@router.post("/invitations/{invitation_id}/accept", status_code=status.HTTP_200_OK)
def accept_team_invitation(
        invitation_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Aceptar invitación a equipo
    """
    # Obtener invitación
    invitation = db.query(TeamInvitation).filter(
        and_(
            TeamInvitation.id == invitation_id,
            TeamInvitation.email == current_user.email,
            TeamInvitation.status == InvitationStatus.PENDING
        )
    ).first()

    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation not found or not for your email"
        )

    # Verificar que no haya expirado
    if invitation.expires_at < datetime.utcnow():
        invitation.status = InvitationStatus.EXPIRED
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invitation has expired"
        )

    # Verificar que no sea ya miembro
    existing_membership = db.query(TeamMember).filter(
        and_(TeamMember.team_id == invitation.team_id, TeamMember.user_id == current_user.id)
    ).first()

    if existing_membership:
        invitation.status = InvitationStatus.ACCEPTED
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You are already a member of this team"
        )

    # Agregar como miembro
    new_member = TeamMember(
        team_id=invitation.team_id,
        user_id=current_user.id,
        role=TeamMemberRole.MEMBER
    )

    db.add(new_member)

    # Marcar invitación como aceptada
    invitation.status = InvitationStatus.ACCEPTED

    db.commit()

    return {"message": "Successfully joined the team"}

@router.post("/invitations/{invitation_id}/reject", status_code=status.HTTP_200_OK)
def reject_team_invitation(
        invitation_id: int,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    """
    Rechazar invitación a equipo
    """
    # Obtener invitación
    invitation = db.query(TeamInvitation).filter(
        and_(
            TeamInvitation.id == invitation_id,
            TeamInvitation.email == current_user.email,
            TeamInvitation.status == InvitationStatus.PENDING
        )
    ).first()

    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation not found or not for your email"
        )

    # Marcar como rechazada
    invitation.status = InvitationStatus.REJECTED
    db.commit()

    return {"message": "Invitation rejected"}
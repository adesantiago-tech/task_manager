# app/services/team_service.py
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from typing import List, Optional
from datetime import datetime, timedelta

from app.models import User, Team, TeamMember, TeamInvitation, TeamMemberRole, InvitationStatus
from app.schemas import TeamCreate, TeamUpdate

class TeamService:
    def __init__(self, db: Session):
        self.db = db

    def create_team(self, team_data: TeamCreate, owner_id: int) -> Team:
        """
        Crear nuevo equipo con owner automático
        """
        # Crear equipo
        new_team = Team(
            name=team_data.name,
            description=team_data.description,
            owner_id=owner_id
        )

        self.db.add(new_team)
        self.db.commit()
        self.db.refresh(new_team)

        # Agregar owner como miembro
        owner_membership = TeamMember(
            team_id=new_team.id,
            user_id=owner_id,
            role=TeamMemberRole.OWNER
        )

        self.db.add(owner_membership)
        self.db.commit()

        return new_team

    def get_user_teams(self, user_id: int) -> List[Team]:
        """
        Obtener todos los equipos del usuario
        """
        teams = self.db.query(Team).join(TeamMember).filter(
            TeamMember.user_id == user_id
        ).all()

        # Agregar member count
        for team in teams:
            team.member_count = self.get_member_count(team.id)

        return teams

    def get_team_by_id(self, team_id: int, user_id: int) -> Optional[Team]:
        """
        Obtener equipo por ID verificando acceso
        """
        # Verificar que es miembro
        if not self.is_team_member(user_id, team_id):
            return None

        team = self.db.query(Team).filter(Team.id == team_id).first()
        if team:
            team.member_count = self.get_member_count(team_id)

        return team

    def update_team(self, team_id: int, team_update: TeamUpdate, user_id: int) -> Optional[Team]:
        """
        Actualizar equipo (solo owner/admin)
        """
        # Verificar permisos
        if not self.is_team_admin(user_id, team_id):
            return None

        team = self.db.query(Team).filter(Team.id == team_id).first()
        if not team:
            return None

        # Actualizar campos
        if team_update.name is not None:
            team.name = team_update.name
        if team_update.description is not None:
            team.description = team_update.description

        self.db.commit()
        self.db.refresh(team)

        return team

    def delete_team(self, team_id: int, user_id: int) -> bool:
        """
        Eliminar equipo (solo owner)
        """
        team = self.db.query(Team).filter(
            and_(Team.id == team_id, Team.owner_id == user_id)
        ).first()

        if not team:
            return False

        self.db.delete(team)
        self.db.commit()

        return True

    def is_team_member(self, user_id: int, team_id: int) -> bool:
        """
        Verificar si el usuario es miembro del equipo
        """
        membership = self.db.query(TeamMember).filter(
            and_(TeamMember.team_id == team_id, TeamMember.user_id == user_id)
        ).first()

        return membership is not None

    def is_team_admin(self, user_id: int, team_id: int) -> bool:
        """
        Verificar si el usuario es admin/owner del equipo
        """
        membership = self.db.query(TeamMember).filter(
            and_(
                TeamMember.team_id == team_id,
                TeamMember.user_id == user_id,
                TeamMember.role.in_([TeamMemberRole.OWNER, TeamMemberRole.ADMIN])
            )
        ).first()

        return membership is not None

    def get_team_members(self, team_id: int, user_id: int) -> Optional[List[TeamMember]]:
        """
        Obtener miembros del equipo
        """
        if not self.is_team_member(user_id, team_id):
            return None

        return self.db.query(TeamMember).filter(TeamMember.team_id == team_id).all()

    def get_member_count(self, team_id: int) -> int:
        """
        Obtener cantidad de miembros del equipo
        """
        return self.db.query(TeamMember).filter(TeamMember.team_id == team_id).count()

    def add_member(self, team_id: int, user_id: int, role: TeamMemberRole = TeamMemberRole.MEMBER) -> bool:
        """
        Agregar miembro al equipo
        """
        # Verificar que no sea ya miembro
        if self.is_team_member(user_id, team_id):
            return False

        new_member = TeamMember(
            team_id=team_id,
            user_id=user_id,
            role=role
        )

        self.db.add(new_member)
        self.db.commit()

        return True

    def remove_member(self, team_id: int, user_id: int, removed_by: int) -> bool:
        """
        Remover miembro del equipo
        """
        # Verificar permisos
        if user_id != removed_by and not self.is_team_admin(removed_by, team_id):
            return False

        # No permitir que el owner se remueva
        team = self.db.query(Team).filter(Team.id == team_id).first()
        if team and team.owner_id == user_id:
            return False

        # Remover membresía
        membership = self.db.query(TeamMember).filter(
            and_(TeamMember.team_id == team_id, TeamMember.user_id == user_id)
        ).first()

        if not membership:
            return False

        self.db.delete(membership)
        self.db.commit()

        return True

    def change_member_role(self, team_id: int, user_id: int, new_role: TeamMemberRole, changed_by: int) -> bool:
        """
        Cambiar rol de miembro (solo owner)
        """
        # Solo el owner puede cambiar roles
        team = self.db.query(Team).filter(Team.id == team_id).first()
        if not team or team.owner_id != changed_by:
            return False

        # No se puede cambiar el rol del owner
        if user_id == team.owner_id:
            return False

        membership = self.db.query(TeamMember).filter(
            and_(TeamMember.team_id == team_id, TeamMember.user_id == user_id)
        ).first()

        if not membership:
            return False

        membership.role = new_role
        self.db.commit()

        return True

    def invite_user(self, team_id: int, email: str, invited_by: int) -> Optional[TeamInvitation]:
        """
        Invitar usuario al equipo
        """
        # Verificar permisos
        if not self.is_team_admin(invited_by, team_id):
            return None

        # Verificar que el equipo existe
        team = self.db.query(Team).filter(Team.id == team_id).first()
        if not team:
            return None

        # Verificar si ya es miembro
        existing_user = self.db.query(User).filter(User.email == email).first()
        if existing_user and self.is_team_member(existing_user.id, team_id):
            return None

        # Verificar invitación pendiente
        existing_invitation = self.db.query(TeamInvitation).filter(
            and_(
                TeamInvitation.team_id == team_id,
                TeamInvitation.email == email,
                TeamInvitation.status == InvitationStatus.PENDING
            )
        ).first()

        if existing_invitation:
            return None

        # Crear invitación
        expires_at = datetime.utcnow() + timedelta(days=7)

        new_invitation = TeamInvitation(
            team_id=team_id,
            email=email,
            invited_by=invited_by,
            expires_at=expires_at
        )

        self.db.add(new_invitation)
        self.db.commit()
        self.db.refresh(new_invitation)

        return new_invitation

    def get_user_invitations(self, user_email: str) -> List[TeamInvitation]:
        """
        Obtener invitaciones pendientes del usuario
        """
        return self.db.query(TeamInvitation).filter(
            and_(
                TeamInvitation.email == user_email,
                TeamInvitation.status == InvitationStatus.PENDING,
                TeamInvitation.expires_at > datetime.utcnow()
            )
        ).all()

    def accept_invitation(self, invitation_id: int, user_id: int) -> bool:
        """
        Aceptar invitación a equipo
        """
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            return False

        invitation = self.db.query(TeamInvitation).filter(
            and_(
                TeamInvitation.id == invitation_id,
                TeamInvitation.email == user.email,
                TeamInvitation.status == InvitationStatus.PENDING
            )
        ).first()

        if not invitation:
            return False

        # Verificar expiración
        if invitation.expires_at < datetime.utcnow():
            invitation.status = InvitationStatus.EXPIRED
            self.db.commit()
            return False

        # Verificar que no sea ya miembro
        if self.is_team_member(user_id, invitation.team_id):
            invitation.status = InvitationStatus.ACCEPTED
            self.db.commit()
            return False

        # Agregar como miembro
        self.add_member(invitation.team_id, user_id)

        # Marcar invitación como aceptada
        invitation.status = InvitationStatus.ACCEPTED
        self.db.commit()

        return True

    def reject_invitation(self, invitation_id: int, user_id: int) -> bool:
        """
        Rechazar invitación a equipo
        """
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            return False

        invitation = self.db.query(TeamInvitation).filter(
            and_(
                TeamInvitation.id == invitation_id,
                TeamInvitation.email == user.email,
                TeamInvitation.status == InvitationStatus.PENDING
            )
        ).first()

        if not invitation:
            return False

        invitation.status = InvitationStatus.REJECTED
        self.db.commit()

        return True

    def cleanup_expired_invitations(self):
        """
        Limpiar invitaciones expiradas
        Se debe ejecutar como tarea programada
        """
        now = datetime.utcnow()

        updated_count = self.db.query(TeamInvitation).filter(
            and_(
                TeamInvitation.status == InvitationStatus.PENDING,
                TeamInvitation.expires_at < now
            )
        ).update({"status": InvitationStatus.EXPIRED})

        self.db.commit()

        return updated_count
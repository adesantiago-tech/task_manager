# tests/test_teams.py
import pytest
from fastapi import status
from datetime import datetime, timedelta


class TestTeamCreation:
    """Test team creation functionality."""

    def test_create_team_success(self, client, auth_headers, valid_team_data):
        """Test successful team creation."""
        response = client.post("/api/teams/", headers=auth_headers, json=valid_team_data)

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["name"] == valid_team_data["name"]
        assert data["description"] == valid_team_data["description"]
        assert "id" in data
        assert "owner_id" in data
        assert "created_at" in data
        assert "updated_at" in data

    def test_create_team_no_auth(self, client, valid_team_data):
        """Test team creation without authentication."""
        response = client.post("/api/teams/", json=valid_team_data)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_create_team_missing_name(self, client, auth_headers, valid_team_data):
        """Test team creation with missing name."""
        del valid_team_data["name"]

        response = client.post("/api/teams/", headers=auth_headers, json=valid_team_data)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_create_team_empty_name(self, client, auth_headers, valid_team_data):
        """Test team creation with empty name."""
        valid_team_data["name"] = ""

        response = client.post("/api/teams/", headers=auth_headers, json=valid_team_data)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_create_team_without_description(self, client, auth_headers):
        """Test team creation without description (should be optional)."""
        team_data = {"name": "Team Without Description"}

        response = client.post("/api/teams/", headers=auth_headers, json=team_data)

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["name"] == team_data["name"]
        assert data["description"] is None

    def test_create_team_owner_becomes_member(self, client, auth_headers, valid_team_data, db_session):
        """Test that team creator automatically becomes owner member."""
        response = client.post("/api/teams/", headers=auth_headers, json=valid_team_data)

        assert response.status_code == status.HTTP_201_CREATED
        team_id = response.json()["id"]

        # Check team details include membership
        response = client.get(f"/api/teams/{team_id}", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK

        data = response.json()
        assert "members" in data
        assert len(data["members"]) == 1
        assert data["members"][0]["role"] == "owner"


class TestTeamRetrieval:
    """Test team retrieval functionality."""

    def test_get_my_teams(self, client, auth_headers, test_team):
        """Test getting current user's teams."""
        response = client.get("/api/teams/", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1

        team_ids = [team["id"] for team in data]
        assert test_team.id in team_ids

    def test_get_my_teams_no_auth(self, client):
        """Test getting teams without authentication."""
        response = client.get("/api/teams/")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_get_my_teams_empty(self, client):
        """Test getting teams when user has no teams."""
        # Create new user without teams
        new_user_data = {
            "email": "noteams@example.com",
            "name": "No Teams User",
            "password": "password123"
        }
        client.post("/api/auth/register", json=new_user_data)

        # Login as new user
        login_response = client.post("/api/auth/login", json={
            "email": new_user_data["email"],
            "password": new_user_data["password"]
        })
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/api/teams/", headers=headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data == []

    def test_get_team_by_id(self, client, auth_headers, test_team):
        """Test getting team by ID."""
        response = client.get(f"/api/teams/{test_team.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == test_team.id
        assert data["name"] == test_team.name
        assert data["description"] == test_team.description
        assert "members" in data

    def test_get_team_by_id_not_member(self, client, test_team):
        """Test getting team by ID when not a member."""
        # Create new user
        new_user_data = {
            "email": "notmember@example.com",
            "name": "Not Member User",
            "password": "password123"
        }
        client.post("/api/auth/register", json=new_user_data)

        # Login as new user
        login_response = client.post("/api/auth/login", json={
            "email": new_user_data["email"],
            "password": new_user_data["password"]
        })
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get(f"/api/teams/{test_team.id}", headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_get_team_by_id_nonexistent(self, client, auth_headers):
        """Test getting non-existent team."""
        response = client.get("/api/teams/99999", headers=auth_headers)

        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestTeamUpdate:
    """Test team update functionality."""

    def test_update_team_as_owner(self, client, auth_headers, test_team):
        """Test updating team as owner."""
        update_data = {
            "name": "Updated Team Name",
            "description": "Updated description"
        }

        response = client.put(f"/api/teams/{test_team.id}", headers=auth_headers, json=update_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["name"] == update_data["name"]
        assert data["description"] == update_data["description"]

    def test_update_team_partial(self, client, auth_headers, test_team):
        """Test partially updating team."""
        update_data = {"name": "Partially Updated Name"}

        response = client.put(f"/api/teams/{test_team.id}", headers=auth_headers, json=update_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["name"] == update_data["name"]
        assert data["description"] == test_team.description  # Should remain unchanged

    def test_update_team_as_regular_member(self, client, test_team, test_user2, db_session):
        """Test updating team as regular member (should fail)."""
        from app.models import TeamMember, TeamMemberRole

        # Add test_user2 as regular member
        member = TeamMember(
            team_id=test_team.id,
            user_id=test_user2.id,
            role=TeamMemberRole.MEMBER
        )
        db_session.add(member)
        db_session.commit()

        # Login as test_user2
        login_response = client.post("/api/auth/login", json={
            "email": test_user2.email,
            "password": "testpass123"
        })
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        update_data = {"name": "Should Not Work"}
        response = client.put(f"/api/teams/{test_team.id}", headers=headers, json=update_data)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_update_team_not_member(self, client, test_team):
        """Test updating team when not a member."""
        # Create new user
        new_user_data = {
            "email": "notmember@example.com",
            "name": "Not Member User",
            "password": "password123"
        }
        client.post("/api/auth/register", json=new_user_data)

        # Login as new user
        login_response = client.post("/api/auth/login", json={
            "email": new_user_data["email"],
            "password": new_user_data["password"]
        })
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        update_data = {"name": "Should Not Work"}
        response = client.put(f"/api/teams/{test_team.id}", headers=headers, json=update_data)

        assert response.status_code == status.HTTP_403_FORBIDDEN


class TestTeamDeletion:
    """Test team deletion functionality."""

    def test_delete_team_as_owner(self, client, auth_headers, test_team):
        """Test deleting team as owner."""
        response = client.delete(f"/api/teams/{test_team.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_204_NO_CONTENT

        # Verify team is deleted
        get_response = client.get(f"/api/teams/{test_team.id}", headers=auth_headers)
        assert get_response.status_code == status.HTTP_404_NOT_FOUND

    def test_delete_team_not_owner(self, client, test_team, test_user2, db_session):
        """Test deleting team when not owner."""
        from app.models import TeamMember, TeamMemberRole

        # Add test_user2 as admin (not owner)
        member = TeamMember(
            team_id=test_team.id,
            user_id=test_user2.id,
            role=TeamMemberRole.ADMIN
        )
        db_session.add(member)
        db_session.commit()

        # Login as test_user2
        login_response = client.post("/api/auth/login", json={
            "email": test_user2.email,
            "password": "testpass123"
        })
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.delete(f"/api/teams/{test_team.id}", headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_delete_team_nonexistent(self, client, auth_headers):
        """Test deleting non-existent team."""
        response = client.delete("/api/teams/99999", headers=auth_headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN


class TestTeamMemberManagement:
    """Test team member management functionality."""

    def test_get_team_members(self, client, auth_headers, test_team):
        """Test getting team members."""
        response = client.get(f"/api/teams/{test_team.id}/members", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1  # At least the owner

    def test_remove_team_member_as_owner(self, client, auth_headers, test_team, test_user2, db_session):
        """Test removing team member as owner."""
        from app.models import TeamMember, TeamMemberRole

        # Add test_user2 as member
        member = TeamMember(
            team_id=test_team.id,
            user_id=test_user2.id,
            role=TeamMemberRole.MEMBER
        )
        db_session.add(member)
        db_session.commit()

        response = client.delete(f"/api/teams/{test_team.id}/members/{test_user2.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_204_NO_CONTENT

    def test_remove_team_member_self(self, client, test_team, test_user2, db_session):
        """Test user removing themselves from team."""
        from app.models import TeamMember, TeamMemberRole

        # Add test_user2 as member
        member = TeamMember(
            team_id=test_team.id,
            user_id=test_user2.id,
            role=TeamMemberRole.MEMBER
        )
        db_session.add(member)
        db_session.commit()

        # Login as test_user2
        login_response = client.post("/api/auth/login", json={
            "email": test_user2.email,
            "password": "testpass123"
        })
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.delete(f"/api/teams/{test_team.id}/members/{test_user2.id}", headers=headers)

        assert response.status_code == status.HTTP_204_NO_CONTENT

    def test_owner_cannot_remove_self(self, client, auth_headers, test_team, test_user):
        """Test that owner cannot remove themselves."""
        response = client.delete(f"/api/teams/{test_team.id}/members/{test_user.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_400_BAD_REQUEST


class TestTeamInvitations:
    """Test team invitation functionality."""

    def test_invite_user_to_team(self, client, auth_headers, test_team):
        """Test inviting user to team."""
        invitation_data = {"email": "invite@example.com"}

        response = client.post(f"/api/teams/{test_team.id}/invite", headers=auth_headers, json=invitation_data)

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["email"] == invitation_data["email"]
        assert data["team_id"] == test_team.id
        assert data["status"] == "pending"
        assert "expires_at" in data

    def test_invite_existing_member(self, client, auth_headers, test_team, test_user):
        """Test inviting user who is already a member."""
        invitation_data = {"email": test_user.email}

        response = client.post(f"/api/teams/{test_team.id}/invite", headers=auth_headers, json=invitation_data)

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_invite_duplicate_pending(self, client, auth_headers, test_team):
        """Test creating duplicate pending invitation."""
        invitation_data = {"email": "duplicate@example.com"}

        # First invitation
        response1 = client.post(f"/api/teams/{test_team.id}/invite", headers=auth_headers, json=invitation_data)
        assert response1.status_code == status.HTTP_201_CREATED

        # Second invitation (should fail)
        response2 = client.post(f"/api/teams/{test_team.id}/invite", headers=auth_headers, json=invitation_data)
        assert response2.status_code == status.HTTP_400_BAD_REQUEST

    def test_get_my_invitations(self, client, auth_headers, test_team, test_user):
        """Test getting user's pending invitations."""
        # Create invitation for current user
        invitation_data = {"email": test_user.email}

        # First remove user from team to allow invitation
        client.delete(f"/api/teams/{test_team.id}/members/{test_user.id}", headers=auth_headers)

        # Create invitation
        admin_response = client.post(f"/api/teams/{test_team.id}/invite", headers=auth_headers, json=invitation_data)

        response = client.get("/api/teams/invitations", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)

    def test_accept_team_invitation(self, client, test_team, test_user2, db_session):
        """Test accepting team invitation."""
        from app.models import TeamInvitation, InvitationStatus

        # Create invitation manually
        invitation = TeamInvitation(
            team_id=test_team.id,
            email=test_user2.email,
            invited_by=test_team.owner_id,
            expires_at=datetime.utcnow() + timedelta(days=7)
        )
        db_session.add(invitation)
        db_session.commit()
        db_session.refresh(invitation)

        # Login as invited user
        login_response = client.post("/api/auth/login", json={
            "email": test_user2.email,
            "password": "testpass123"
        })
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.post(f"/api/teams/invitations/{invitation.id}/accept", headers=headers)

        assert response.status_code == status.HTTP_200_OK

    def test_reject_team_invitation(self, client, test_team, test_user2, db_session):
        """Test rejecting team invitation."""
        from app.models import TeamInvitation

        # Create invitation manually
        invitation = TeamInvitation(
            team_id=test_team.id,
            email=test_user2.email,
            invited_by=test_team.owner_id,
            expires_at=datetime.utcnow() + timedelta(days=7)
        )
        db_session.add(invitation)
        db_session.commit()
        db_session.refresh(invitation)

        # Login as invited user
        login_response = client.post("/api/auth/login", json={
            "email": test_user2.email,
            "password": "testpass123"
        })
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.post(f"/api/teams/invitations/{invitation.id}/reject", headers=headers)


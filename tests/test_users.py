# tests/test_users.py
import pytest
from fastapi import status


class TestUserProfile:
    """Test user profile functionality."""

    def test_get_current_user_profile(self, client, auth_headers, test_user):
        """Test getting current user profile."""
        response = client.get("/api/users/me", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == test_user.id
        assert data["email"] == test_user.email
        assert data["name"] == test_user.name
        assert data["is_active"] == test_user.is_active
        assert data["role"] == test_user.role
        assert "password" not in data

    def test_get_current_user_profile_no_auth(self, client):
        """Test getting current user profile without authentication."""
        response = client.get("/api/users/me")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_update_current_user_profile(self, client, auth_headers, test_user):
        """Test updating current user profile."""
        update_data = {
            "name": "Updated Name",
            "avatar_url": "https://example.com/avatar.jpg"
        }

        response = client.put("/api/users/me", headers=auth_headers, json=update_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["name"] == update_data["name"]
        assert data["avatar_url"] == update_data["avatar_url"]
        assert data["email"] == test_user.email  # Should not change

    def test_update_current_user_profile_partial(self, client, auth_headers, test_user):
        """Test partially updating current user profile."""
        update_data = {"name": "Partially Updated Name"}

        response = client.put("/api/users/me", headers=auth_headers, json=update_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["name"] == update_data["name"]
        assert data["email"] == test_user.email

    def test_update_current_user_profile_empty_data(self, client, auth_headers):
        """Test updating current user profile with empty data."""
        update_data = {}

        response = client.put("/api/users/me", headers=auth_headers, json=update_data)

        assert response.status_code == status.HTTP_200_OK

    def test_update_current_user_profile_no_auth(self, client):
        """Test updating current user profile without authentication."""
        update_data = {"name": "Should Fail"}

        response = client.put("/api/users/me", json=update_data)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestUserSearch:
    """Test user search functionality."""

    def test_search_users_by_name(self, client, auth_headers, test_user, test_user2):
        """Test searching users by name."""
        search_query = test_user.name[:3]  # First 3 characters

        response = client.get(f"/api/users/?q={search_query}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        # Should find at least the test user
        user_ids = [user["id"] for user in data]
        assert test_user.id in user_ids

    def test_search_users_by_email(self, client, auth_headers, test_user):
        """Test searching users by email."""
        search_query = test_user.email[:5]  # First 5 characters

        response = client.get(f"/api/users/?q={search_query}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        user_ids = [user["id"] for user in data]
        assert test_user.id in user_ids

    def test_search_users_short_query(self, client, auth_headers):
        """Test searching users with short query (less than 2 characters)."""
        response = client.get("/api/users/?q=a", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data == []  # Should return empty list

    def test_search_users_no_query(self, client, auth_headers):
        """Test searching users without query parameter."""
        response = client.get("/api/users/", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data == []  # Should return empty list

    def test_search_users_no_results(self, client, auth_headers):
        """Test searching users with query that has no matches."""
        response = client.get("/api/users/?q=nonexistentuser", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data == []

    def test_search_users_case_insensitive(self, client, auth_headers, test_user):
        """Test that user search is case insensitive."""
        search_query = test_user.name.upper()[:4]

        response = client.get(f"/api/users/?q={search_query}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        user_ids = [user["id"] for user in data]
        assert test_user.id in user_ids

    def test_search_users_limit(self, client, auth_headers, db_session):
        """Test that user search respects limit."""
        # Create multiple users with similar names
        from app.models import User
        from app.core.security import get_password_hash

        for i in range(15):
            user = User(
                email=f"searchuser{i}@example.com",
                name=f"Search User {i}",
                password_hash=get_password_hash("password123")
            )
            db_session.add(user)
        db_session.commit()

        response = client.get("/api/users/?q=Search", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) <= 10  # Should respect the limit

    def test_search_users_no_auth(self, client):
        """Test searching users without authentication."""
        response = client.get("/api/users/?q=test")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestGetUserById:
    """Test getting user by ID functionality."""

    def test_get_user_by_id_success(self, client, auth_headers, test_user2):
        """Test getting user by ID successfully."""
        response = client.get(f"/api/users/{test_user2.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == test_user2.id
        assert data["name"] == test_user2.name
        assert data["email"] == test_user2.email
        assert "password" not in data

    def test_get_user_by_id_nonexistent(self, client, auth_headers):
        """Test getting non-existent user by ID."""
        response = client.get("/api/users/99999", headers=auth_headers)

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_get_user_by_id_inactive_user(self, client, auth_headers, db_session, test_user2):
        """Test getting inactive user by ID."""
        # Deactivate user
        test_user2.is_active = False
        db_session.commit()

        response = client.get(f"/api/users/{test_user2.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_get_user_by_id_no_auth(self, client, test_user2):
        """Test getting user by ID without authentication."""
        response = client.get(f"/api/users/{test_user2.id}")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_get_user_by_id_invalid_id(self, client, auth_headers):
        """Test getting user with invalid ID format."""
        response = client.get("/api/users/invalid_id", headers=auth_headers)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestUserDataSecurity:
    """Test user data security and privacy."""

    def test_user_summary_excludes_sensitive_data(self, client, auth_headers, test_user2):
        """Test that user summary doesn't include sensitive data."""
        response = client.get(f"/api/users/{test_user2.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Should not include sensitive fields
        assert "password" not in data
        assert "password_hash" not in data

        # Should include public fields
        assert "id" in data
        assert "name" in data
        assert "email" in data
        assert "avatar_url" in data

    def test_current_user_includes_all_allowed_fields(self, client, auth_headers, test_user):
        """Test that current user endpoint includes all allowed fields."""
        response = client.get("/api/users/me", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Should include all user fields except password
        expected_fields = ["id", "email", "name", "avatar_url", "role", "is_active", "created_at", "updated_at"]
        for field in expected_fields:
            assert field in data

        assert "password" not in data
        assert "password_hash" not in data
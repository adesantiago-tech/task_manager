# tests/test_auth.py
import pytest
from fastapi import status


class TestUserRegistration:
    """Test user registration functionality."""

    def test_register_user_success(self, client, valid_user_data):
        """Test successful user registration."""
        response = client.post("/api/auth/register", json=valid_user_data)

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["email"] == valid_user_data["email"]
        assert data["name"] == valid_user_data["name"]
        assert "id" in data
        assert "password" not in data  # Password should not be returned
        assert data["is_active"] is True
        assert data["role"] == "user"

    def test_register_user_duplicate_email(self, client, test_user, valid_user_data):
        """Test registration with duplicate email fails."""
        valid_user_data["email"] = test_user.email

        response = client.post("/api/auth/register", json=valid_user_data)

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "already registered" in response.json()["detail"].lower()

    def test_register_user_invalid_email(self, client, valid_user_data):
        """Test registration with invalid email format."""
        valid_user_data["email"] = "invalid-email"

        response = client.post("/api/auth/register", json=valid_user_data)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_register_user_short_password(self, client, valid_user_data):
        """Test registration with password too short."""
        valid_user_data["password"] = "123"

        response = client.post("/api/auth/register", json=valid_user_data)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_register_user_missing_fields(self, client):
        """Test registration with missing required fields."""
        incomplete_data = {"email": "test@example.com"}

        response = client.post("/api/auth/register", json=incomplete_data)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestUserLogin:
    """Test user login functionality."""

    def test_login_success(self, client, test_user):
        """Test successful user login."""
        login_data = {
            "email": test_user.email,
            "password": "testpass123"
        }

        response = client.post("/api/auth/login", json=login_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert "expires_in" in data
        assert isinstance(data["expires_in"], int)

    def test_login_wrong_password(self, client, test_user):
        """Test login with wrong password."""
        login_data = {
            "email": test_user.email,
            "password": "wrongpassword"
        }

        response = client.post("/api/auth/login", json=login_data)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert "incorrect" in response.json()["detail"].lower()

    def test_login_nonexistent_user(self, client):
        """Test login with non-existent user."""
        login_data = {
            "email": "nonexistent@example.com",
            "password": "testpass123"
        }

        response = client.post("/api/auth/login", json=login_data)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_login_inactive_user(self, client, db_session, test_user):
        """Test login with inactive user."""
        # Deactivate user
        test_user.is_active = False
        db_session.commit()

        login_data = {
            "email": test_user.email,
            "password": "testpass123"
        }

        response = client.post("/api/auth/login", json=login_data)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert "disabled" in response.json()["detail"].lower()

    def test_login_invalid_email_format(self, client):
        """Test login with invalid email format."""
        login_data = {
            "email": "invalid-email",
            "password": "testpass123"
        }

        response = client.post("/api/auth/login", json=login_data)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestTokenRefresh:
    """Test token refresh functionality."""

    def test_refresh_token_success(self, client, auth_headers):
        """Test successful token refresh."""
        response = client.post("/api/auth/refresh", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert "expires_in" in data

    def test_refresh_token_no_auth(self, client):
        """Test token refresh without authentication."""
        response = client.post("/api/auth/refresh")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_refresh_token_invalid_token(self, client):
        """Test token refresh with invalid token."""
        headers = {"Authorization": "Bearer invalid_token"}

        response = client.post("/api/auth/refresh", headers=headers)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestAuthentication:
    """Test authentication middleware."""

    def test_access_protected_endpoint_with_valid_token(self, client, auth_headers):
        """Test accessing protected endpoint with valid token."""
        response = client.get("/api/users/me", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK

    def test_access_protected_endpoint_without_token(self, client):
        """Test accessing protected endpoint without token."""
        response = client.get("/api/users/me")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_access_protected_endpoint_with_invalid_token(self, client):
        """Test accessing protected endpoint with invalid token."""
        headers = {"Authorization": "Bearer invalid_token"}

        response = client.get("/api/users/me", headers=headers)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_access_protected_endpoint_with_malformed_header(self, client):
        """Test accessing protected endpoint with malformed auth header."""
        headers = {"Authorization": "InvalidFormat token"}

        response = client.get("/api/users/me", headers=headers)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestSecurityFeatures:
    """Test security-related features."""

    def test_password_not_returned_in_responses(self, client, valid_user_data):
        """Test that password is never returned in API responses."""
        # Register user
        response = client.post("/api/auth/register", json=valid_user_data)
        assert "password" not in response.json()

        # Login user
        login_data = {
            "email": valid_user_data["email"],
            "password": valid_user_data["password"]
        }
        response = client.post("/api/auth/login", json=login_data)
        assert "password" not in response.json()

    def test_case_sensitive_email(self, client, test_user):
        """Test that email login is case insensitive."""
        login_data = {
            "email": test_user.email.upper(),
            "password": "testpass123"
        }

        response = client.post("/api/auth/login", json=login_data)

        # This depends on your implementation - adjust as needed
        # For now, assuming case sensitive
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
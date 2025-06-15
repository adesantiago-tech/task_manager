# tests/conftest.py
import pytest
import asyncio
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import get_db, Base
from app.models import User, Team, Project, Task, Comment
from app.core.security import get_password_hash
from app.services.websocket_service import manager

# Test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_taskmanagement.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="function")
def db_session():
    """Create a fresh database session for each test."""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="function")
def client(db_session):
    """Create a test client."""
    with TestClient(app) as test_client:
        yield test_client

@pytest.fixture
def test_user(db_session):
    """Create a test user."""
    user = User(
        email="test@example.com",
        name="Test User",
        password_hash=get_password_hash("testpass123"),
        is_active=True
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user

@pytest.fixture
def test_admin_user(db_session):
    """Create a test admin user."""
    user = User(
        email="admin@example.com",
        name="Admin User",
        password_hash=get_password_hash("adminpass123"),
        role="admin",
        is_active=True
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user

@pytest.fixture
def test_user2(db_session):
    """Create a second test user."""
    user = User(
        email="test2@example.com",
        name="Test User 2",
        password_hash=get_password_hash("testpass123"),
        is_active=True
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user

@pytest.fixture
def auth_headers(client, test_user):
    """Get authentication headers for test user."""
    response = client.post("/api/auth/login", json={
        "email": test_user.email,
        "password": "testpass123"
    })
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

@pytest.fixture
def admin_auth_headers(client, test_admin_user):
    """Get authentication headers for admin user."""
    response = client.post("/api/auth/login", json={
        "email": test_admin_user.email,
        "password": "adminpass123"
    })
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

@pytest.fixture
def test_team(db_session, test_user):
    """Create a test team."""
    from app.models import TeamMember, TeamMemberRole

    team = Team(
        name="Test Team",
        description="A test team",
        owner_id=test_user.id
    )
    db_session.add(team)
    db_session.commit()
    db_session.refresh(team)

    # Add owner as team member
    team_member = TeamMember(
        team_id=team.id,
        user_id=test_user.id,
        role=TeamMemberRole.OWNER
    )
    db_session.add(team_member)
    db_session.commit()

    return team

@pytest.fixture
def test_project(db_session, test_team):
    """Create a test project."""
    project = Project(
        team_id=test_team.id,
        name="Test Project",
        description="A test project"
    )
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)
    return project

@pytest.fixture
def test_task(db_session, test_project, test_user):
    """Create a test task."""
    from app.models import TaskStatus, TaskPriority

    task = Task(
        project_id=test_project.id,
        title="Test Task",
        description="A test task",
        creator_id=test_user.id,
        assignee_id=test_user.id,
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM
    )
    db_session.add(task)
    db_session.commit()
    db_session.refresh(task)
    return task

@pytest.fixture
def test_comment(db_session, test_task, test_user):
    """Create a test comment."""
    comment = Comment(
        task_id=test_task.id,
        user_id=test_user.id,
        content="This is a test comment"
    )
    db_session.add(comment)
    db_session.commit()
    db_session.refresh(comment)
    return comment

@pytest.fixture(scope="function", autouse=True)
def cleanup_websocket():
    """Clean up WebSocket connections after each test."""
    yield
    # Reset WebSocket manager
    manager.active_connections.clear()
    manager.connection_count = 0

# Test data fixtures
@pytest.fixture
def valid_user_data():
    """Valid user registration data."""
    return {
        "email": "newuser@example.com",
        "name": "New User",
        "password": "newuserpass123"
    }

@pytest.fixture
def valid_team_data():
    """Valid team creation data."""
    return {
        "name": "New Team",
        "description": "A new test team"
    }

@pytest.fixture
def valid_project_data(test_team):
    """Valid project creation data."""
    return {
        "name": "New Project",
        "description": "A new test project",
        "team_id": test_team.id
    }

@pytest.fixture
def valid_task_data(test_project):
    """Valid task creation data."""
    return {
        "title": "New Task",
        "description": "A new test task",
        "project_id": test_project.id,
        "priority": "high"
    }

@pytest.fixture
def valid_comment_data():
    """Valid comment creation data."""
    return {
        "content": "This is a new test comment"
    }
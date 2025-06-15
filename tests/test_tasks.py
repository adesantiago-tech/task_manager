# tests/test_tasks.py
import pytest
from fastapi import status
from datetime import datetime, timedelta


class TestTaskCreation:
    """Test task creation functionality."""

    def test_create_task_success(self, client, auth_headers, valid_task_data):
        """Test successful task creation."""
        response = client.post("/api/tasks/", headers=auth_headers, json=valid_task_data)

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["title"] == valid_task_data["title"]
        assert data["description"] == valid_task_data["description"]
        assert data["priority"] == valid_task_data["priority"]
        assert data["project_id"] == valid_task_data["project_id"]
        assert data["status"] == "todo"  # Default status
        assert "id" in data
        assert "created_at" in data

    def test_create_task_with_assignee(self, client, auth_headers, valid_task_data, test_user):
        """Test creating task with assignee."""
        valid_task_data["assignee_id"] = test_user.id

        response = client.post("/api/tasks/", headers=auth_headers, json=valid_task_data)

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["assignee_id"] == test_user.id

    def test_create_task_with_due_date(self, client, auth_headers, valid_task_data):
        """Test creating task with due date."""
        due_date = (datetime.utcnow() + timedelta(days=7)).isoformat()
        valid_task_data["due_date"] = due_date

        response = client.post("/api/tasks/", headers=auth_headers, json=valid_task_data)

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["due_date"] is not None

    def test_create_task_with_tags(self, client, auth_headers, valid_task_data):
        """Test creating task with tags."""
        valid_task_data["tags"] = ["urgent", "frontend", "bug"]

        response = client.post("/api/tasks/", headers=auth_headers, json=valid_task_data)

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["tags"] == valid_task_data["tags"]

    def test_create_task_no_auth(self, client, valid_task_data):
        """Test task creation without authentication."""
        response = client.post("/api/tasks/", json=valid_task_data)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_create_task_no_project_access(self, client, valid_task_data):
        """Test creating task for project user doesn't have access to."""
        # Create new user without team access
        new_user_data = {
            "email": "noaccess@example.com",
            "name": "No Access User",
            "password": "password123"
        }
    def test_get_task_by_id_no_access(self, client, test_task):
        """Test getting task without access."""
        # Create new user without team access
        new_user_data = {
            "email": "noaccess@example.com",
            "name": "No Access User",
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

        response = client.get(f"/api/tasks/{test_task.id}", headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_get_task_by_id_nonexistent(self, client, auth_headers):
        """Test getting non-existent task."""
        response = client.get("/api/tasks/99999", headers=auth_headers)

        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestTaskUpdate:
    """Test task update functionality."""

    def test_update_task_title(self, client, auth_headers, test_task):
        """Test updating task title."""
        update_data = {"title": "Updated Task Title"}

        response = client.put(f"/api/tasks/{test_task.id}", headers=auth_headers, json=update_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["title"] == update_data["title"]

    def test_update_task_status(self, client, auth_headers, test_task):
        """Test updating task status."""
        update_data = {"status": "in_progress"}

        response = client.put(f"/api/tasks/{test_task.id}", headers=auth_headers, json=update_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["status"] == update_data["status"]

    def test_update_task_assignee(self, client, auth_headers, test_task, test_user2, test_team, db_session):
        """Test updating task assignee."""
        from app.models import TeamMember, TeamMemberRole

        # Add test_user2 to team
        member = TeamMember(
            team_id=test_team.id,
            user_id=test_user2.id,
            role=TeamMemberRole.MEMBER
        )
        db_session.add(member)
        db_session.commit()

        update_data = {"assignee_id": test_user2.id}

        response = client.put(f"/api/tasks/{test_task.id}", headers=auth_headers, json=update_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["assignee_id"] == test_user2.id

    def test_update_task_remove_assignee(self, client, auth_headers, test_task):
        """Test removing task assignee."""
        update_data = {"assignee_id": 0}  # 0 means remove assignee

        response = client.put(f"/api/tasks/{test_task.id}", headers=auth_headers, json=update_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["assignee_id"] is None

    def test_update_task_invalid_assignee(self, client, auth_headers, test_task):
        """Test updating task with invalid assignee."""
        # Create user not in team
        new_user_data = {
            "email": "notinteam@example.com",
            "name": "Not In Team User",
            "password": "password123"
        }
        register_response = client.post("/api/auth/register", json=new_user_data)
        new_user_id = register_response.json()["id"]

        update_data = {"assignee_id": new_user_id}

        response = client.put(f"/api/tasks/{test_task.id}", headers=auth_headers, json=update_data)

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_update_task_due_date(self, client, auth_headers, test_task):
        """Test updating task due date."""
        due_date = (datetime.utcnow() + timedelta(days=14)).isoformat()
        update_data = {"due_date": due_date}

        response = client.put(f"/api/tasks/{test_task.id}", headers=auth_headers, json=update_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["due_date"] is not None

    def test_update_task_tags(self, client, auth_headers, test_task):
        """Test updating task tags."""
        update_data = {"tags": ["updated", "testing", "api"]}

        response = client.put(f"/api/tasks/{test_task.id}", headers=auth_headers, json=update_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["tags"] == update_data["tags"]

    def test_update_task_no_access(self, client, test_task):
        """Test updating task without access."""
        # Create new user without team access
        new_user_data = {
            "email": "noaccess@example.com",
            "name": "No Access User",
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

        update_data = {"title": "Should Not Work"}
        response = client.put(f"/api/tasks/{test_task.id}", headers=headers, json=update_data)

        assert response.status_code == status.HTTP_403_FORBIDDEN


class TestTaskDeletion:
    """Test task deletion functionality."""

    def test_delete_task_as_creator(self, client, auth_headers, test_task):
        """Test deleting task as creator."""
        response = client.delete(f"/api/tasks/{test_task.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_204_NO_CONTENT

        # Verify task is deleted
        get_response = client.get(f"/api/tasks/{test_task.id}", headers=auth_headers)
        assert get_response.status_code == status.HTTP_404_NOT_FOUND

    def test_delete_task_not_creator(self, client, test_task, test_user2, test_team, db_session):
        """Test deleting task when not creator."""
        from app.models import TeamMember, TeamMemberRole

        # Add test_user2 to team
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

        response = client.delete(f"/api/tasks/{test_task.id}", headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_delete_task_no_access(self, client, test_task):
        """Test deleting task without access."""
        # Create new user without team access
        new_user_data = {
            "email": "noaccess@example.com",
            "name": "No Access User",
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

        response = client.delete(f"/api/tasks/{test_task.id}", headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_delete_task_nonexistent(self, client, auth_headers):
        """Test deleting non-existent task."""
        response = client.delete("/api/tasks/99999", headers=auth_headers)

        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestTaskCloning:
    """Test task cloning functionality."""

    def test_clone_task_success(self, client, auth_headers, test_task):
        """Test successful task cloning."""
        response = client.post(f"/api/tasks/{test_task.id}/clone", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["title"] == f"{test_task.title} (Copy)"
        assert data["description"] == test_task.description
        assert data["priority"] == test_task.priority
        assert data["project_id"] == test_task.project_id
        assert data["status"] == "todo"  # Should reset to default
        assert data["id"] != test_task.id  # Should be different

    def test_clone_task_no_access(self, client, test_task):
        """Test cloning task without access."""
        # Create new user without team access
        new_user_data = {
            "email": "noaccess@example.com",
            "name": "No Access User",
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

        response = client.post(f"/api/tasks/{test_task.id}/clone", headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_clone_task_nonexistent(self, client, auth_headers):
        """Test cloning non-existent task."""
        response = client.post("/api/tasks/99999/clone", headers=auth_headers)

        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestBulkTaskOperations:
    """Test bulk task operations."""

    def test_bulk_update_tasks_status(self, client, auth_headers, test_task, db_session):
        """Test bulk updating task status."""
        from app.models import Task, TaskStatus

        # Create additional tasks
        task2 = Task(
            project_id=test_task.project_id,
            title="Bulk Task 2",
            description="Second task for bulk operations",
            creator_id=test_task.creator_id,
            status=TaskStatus.TODO
        )
        task3 = Task(
            project_id=test_task.project_id,
            title="Bulk Task 3",
            description="Third task for bulk operations",
            creator_id=test_task.creator_id,
            status=TaskStatus.TODO
        )
        db_session.add_all([task2, task3])
        db_session.commit()
        db_session.refresh(task2)
        db_session.refresh(task3)

        bulk_data = {
            "task_ids": [test_task.id, task2.id, task3.id],
            "updates": {"status": "in_progress"}
        }

        response = client.post("/api/tasks/bulk-update", headers=auth_headers, json=bulk_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["updated_task_ids"] == bulk_data["task_ids"]

    def test_bulk_update_tasks_assignee(self, client, auth_headers, test_task, test_user2, test_team, db_session):
        """Test bulk updating task assignee."""
        from app.models import TeamMember, TeamMemberRole, Task, TaskStatus

        # Add test_user2 to team
        member = TeamMember(
            team_id=test_team.id,
            user_id=test_user2.id,
            role=TeamMemberRole.MEMBER
        )
        db_session.add(member)

        # Create additional task
        task2 = Task(
            project_id=test_task.project_id,
            title="Bulk Task 2",
            description="Second task for bulk operations",
            creator_id=test_task.creator_id,
            status=TaskStatus.TODO
        )
        db_session.add(task2)
        db_session.commit()
        db_session.refresh(task2)

        bulk_data = {
            "task_ids": [test_task.id, task2.id],
            "updates": {"assignee_id": test_user2.id}
        }

        response = client.post("/api/tasks/bulk-update", headers=auth_headers, json=bulk_data)

        assert response.status_code == status.HTTP_200_OK

    def test_bulk_update_tasks_empty_list(self, client, auth_headers):
        """Test bulk update with empty task list."""
        bulk_data = {
            "task_ids": [],
            "updates": {"status": "in_progress"}
        }

        response = client.post("/api/tasks/bulk-update", headers=auth_headers, json=bulk_data)

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_bulk_update_tasks_no_access(self, client, test_task):
        """Test bulk update without access to tasks."""
        # Create new user without team access
        new_user_data = {
            "email": "noaccess@example.com",
            "name": "No Access User",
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

        bulk_data = {
            "task_ids": [test_task.id],
            "updates": {"status": "in_progress"}
        }

        response = client.post("/api/tasks/bulk-update", headers=headers, json=bulk_data)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["updated_task_ids"] == []  # No tasks updated due to no access


class TestTaskValidation:
    """Test task validation."""

    def test_create_task_invalid_priority(self, client, auth_headers, valid_task_data):
        """Test creating task with invalid priority."""
        valid_task_data["priority"] = "invalid_priority"

        response = client.post("/api/tasks/", headers=auth_headers, json=valid_task_data)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_update_task_invalid_status(self, client, auth_headers, test_task):
        """Test updating task with invalid status."""
        update_data = {"status": "invalid_status"}

        response = client.put(f"/api/tasks/{test_task.id}", headers=auth_headers, json=update_data)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_create_task_negative_estimated_hours(self, client, auth_headers, valid_task_data):
        """Test creating task with negative estimated hours."""
        valid_task_data["estimated_hours"] = -5

        response = client.post("/api/tasks/", headers=auth_headers, json=valid_task_data)

        # Should either be rejected or converted to positive/null
        # Adjust based on your validation logic
        assert response.status_code in [status.HTTP_422_UNPROCESSABLE_ENTITY, status.HTTP_201_CREATED]

    def test_update_task_past_due_date(self, client, auth_headers, test_task):
        """Test updating task with past due date."""
        past_date = (datetime.utcnow() - timedelta(days=1)).isoformat()
        update_data = {"due_date": past_date}

        response = client.put(f"/api/tasks/{test_task.id}", headers=auth_headers, json=update_data)

        # Should be allowed - tasks can be overdue
        assert response.status_code == status.HTTP_200_OK.post("/api/auth/register", json=new_user_data)

        # Login as new user
        login_response = client.post("/api/auth/login", json={
            "email": new_user_data["email"],
            "password": new_user_data["password"]
        })
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.post("/api/tasks/", headers=headers, json=valid_task_data)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_create_task_invalid_assignee(self, client, auth_headers, valid_task_data):
        """Test creating task with assignee who doesn't have project access."""
        # Create user not in team
        new_user_data = {
            "email": "notinteam@example.com",
            "name": "Not In Team User",
            "password": "password123"
        }
        register_response = client.post("/api/auth/register", json=new_user_data)
        new_user_id = register_response.json()["id"]

        valid_task_data["assignee_id"] = new_user_id

        response = client.post("/api/tasks/", headers=auth_headers, json=valid_task_data)

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_task_missing_title(self, client, auth_headers, valid_task_data):
        """Test creating task without title."""
        del valid_task_data["title"]

        response = client.post("/api/tasks/", headers=auth_headers, json=valid_task_data)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestTaskRetrieval:
    """Test task retrieval functionality."""

    def test_get_tasks(self, client, auth_headers, test_task):
        """Test getting tasks."""
        response = client.get("/api/tasks/", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1

        task_ids = [task["id"] for task in data]
        assert test_task.id in task_ids

    def test_get_tasks_with_project_filter(self, client, auth_headers, test_task, test_project):
        """Test getting tasks filtered by project."""
        response = client.get(f"/api/tasks/?project_id={test_project.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)

        for task in data:
            assert task["project_id"] == test_project.id

    def test_get_tasks_with_status_filter(self, client, auth_headers, test_task):
        """Test getting tasks filtered by status."""
        response = client.get("/api/tasks/?status=todo", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)

        for task in data:
            assert task["status"] == "todo"

    def test_get_tasks_with_assignee_filter(self, client, auth_headers, test_task, test_user):
        """Test getting tasks filtered by assignee."""
        response = client.get(f"/api/tasks/?assignee_id={test_user.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)

        for task in data:
            assert task["assignee_id"] == test_user.id

    def test_get_tasks_with_search(self, client, auth_headers, test_task):
        """Test getting tasks with search term."""
        search_term = test_task.title[:5]
        response = client.get(f"/api/tasks/?search={search_term}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)

    def test_get_tasks_with_pagination(self, client, auth_headers, test_task):
        """Test getting tasks with pagination."""
        response = client.get("/api/tasks/?page=1&limit=5", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) <= 5

    def test_get_overdue_tasks(self, client, auth_headers, test_task, db_session):
        """Test getting overdue tasks."""
        # Make task overdue
        test_task.due_date = datetime.utcnow() - timedelta(days=1)
        db_session.commit()

        response = client.get("/api/tasks/overdue", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)

    def test_get_my_tasks(self, client, auth_headers, test_task):
        """Test getting current user's assigned tasks."""
        response = client.get("/api/tasks/my-tasks", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)

    def test_get_task_by_id(self, client, auth_headers, test_task):
        """Test getting task by ID."""
        response = client.get(f"/api/tasks/{test_task.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == test_task.id
        assert data["title"] == test_task.title

    def test_get_task_by_id_no_access(self, client, test_task):
        """Test getting task without access."""
        # Create new user without team access
        new_user_data = {
            "email": "noaccess@example.com",
            "name": "No Access User",
            "password": "password123"
        }
        client
# tests/test_dashboard.py
import pytest
from fastapi import status
from datetime import datetime, timedelta


class TestPersonalDashboard:
    """Test personal dashboard functionality."""

    def test_get_personal_dashboard(self, client, auth_headers, test_user, test_task):
        """Test getting personal dashboard."""
        response = client.get("/api/dashboard/personal", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Check structure
        assert "user" in data
        assert "my_tasks" in data
        assert "assigned_tasks_count" in data
        assert "overdue_tasks_count" in data
        assert "upcoming_deadlines" in data
        assert "recent_activity" in data

        # Check user info
        assert data["user"]["id"] == test_user.id
        assert data["user"]["name"] == test_user.name
        assert data["user"]["email"] == test_user.email

        # Check task stats structure
        task_stats = data["my_tasks"]
        assert "todo" in task_stats
        assert "in_progress" in task_stats
        assert "review" in task_stats
        assert "done" in task_stats
        assert isinstance(task_stats["todo"], int)
        assert isinstance(task_stats["in_progress"], int)
        assert isinstance(task_stats["review"], int)
        assert isinstance(task_stats["done"], int)

        # Check counts are non-negative
        assert data["assigned_tasks_count"] >= 0
        assert data["overdue_tasks_count"] >= 0

        # Check lists
        assert isinstance(data["upcoming_deadlines"], list)
        assert isinstance(data["recent_activity"], list)

    def test_personal_dashboard_no_auth(self, client):
        """Test getting personal dashboard without authentication."""
        response = client.get("/api/dashboard/personal")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_personal_dashboard_with_overdue_tasks(self, client, auth_headers, test_task, db_session):
        """Test personal dashboard with overdue tasks."""
        # Make task overdue
        test_task.due_date = datetime.utcnow() - timedelta(days=1)
        db_session.commit()

        response = client.get("/api/dashboard/personal", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["overdue_tasks_count"] >= 1

    def test_personal_dashboard_with_upcoming_deadlines(self, client, auth_headers, test_task, db_session):
        """Test personal dashboard with upcoming deadlines."""
        # Set task due in 3 days
        test_task.due_date = datetime.utcnow() + timedelta(days=3)
        db_session.commit()

        response = client.get("/api/dashboard/personal", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Should appear in upcoming deadlines
        upcoming_task_ids = [task["id"] for task in data["upcoming_deadlines"]]
        assert test_task.id in upcoming_task_ids

    def test_personal_dashboard_task_stats_accuracy(self, client, auth_headers, test_user, test_project, db_session):
        """Test that task statistics are accurate."""
        from app.models import Task, TaskStatus, TaskPriority
        from fastapi import status as http_status  # <-- Agregar este import específico

        # Create tasks with different statuses
        tasks_data = [
            ("Todo Task 1", TaskStatus.TODO),
            ("Todo Task 2", TaskStatus.TODO),
            ("In Progress Task", TaskStatus.IN_PROGRESS),
            ("Review Task", TaskStatus.REVIEW),
            ("Done Task 1", TaskStatus.DONE),
            ("Done Task 2", TaskStatus.DONE),
            ("Done Task 3", TaskStatus.DONE),
        ]

        for title, task_status in tasks_data:  # Cambiar 'status' por 'task_status'
            task = Task(
                project_id=test_project.id,
                title=title,
                creator_id=test_user.id,
                assignee_id=test_user.id,
                status=task_status,  # Usar 'task_status'
                priority=TaskPriority.MEDIUM
            )
            db_session.add(task)

        db_session.commit()

        response = client.get("/api/dashboard/personal", headers=auth_headers)

        assert response.status_code == http_status.HTTP_200_OK  # Usar http_status
        data = response.json()

        task_stats = data["my_tasks"]
        assert task_stats["todo"] >= 2
        assert task_stats["in_progress"] >= 1
        assert task_stats["review"] >= 1
        assert task_stats["done"] >= 3

    def test_personal_dashboard_recent_activity_limit(self, client, auth_headers, test_user, test_project, db_session):
        """Test that recent activity is limited to reasonable number."""
        from app.models import ActivityLog, Task, TaskStatus, TaskPriority

        # Crear una tarea primero para usar en ActivityLog
        test_task = Task(
            project_id=test_project.id,
            title="Test Task for Activity",
            creator_id=test_user.id,
            assignee_id=test_user.id,
            status=TaskStatus.TODO,
            priority=TaskPriority.MEDIUM
        )
        db_session.add(test_task)
        db_session.commit()

        # Create many activity log entries
        for i in range(20):
            activity = ActivityLog(
                task_id=test_task.id,  # Usar la tarea creada
                user_id=test_user.id,
                action="test_action",
                field_name="test_field",
                old_value=f"old_value_{i}",
                new_value=f"new_value_{i}"
            )
            db_session.add(activity)

        db_session.commit()

        response = client.get("/api/dashboard/personal", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Should limit recent activity to reasonable number (e.g., 10)
        assert len(data["recent_activity"]) <= 10


class TestTeamDashboard:
    """Test team dashboard functionality."""

    def test_get_team_dashboard(self, client, auth_headers, test_team, test_task):
        """Test getting team dashboard."""
        response = client.get(f"/api/dashboard/team/{test_team.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Check structure
        assert "team" in data
        assert "team_tasks" in data
        assert "team_productivity" in data
        assert "active_members" in data
        assert "recent_tasks" in data

        # Check team info
        assert data["team"]["id"] == test_team.id
        assert data["team"]["name"] == test_team.name

        # Check task stats structure
        task_stats = data["team_tasks"]
        assert "todo" in task_stats
        assert "in_progress" in task_stats
        assert "review" in task_stats
        assert "done" in task_stats

        # Check productivity info
        productivity = data["team_productivity"]
        assert "completed_tasks_last_30_days" in productivity
        assert "total_tasks_last_30_days" in productivity
        assert "completion_rate" in productivity
        assert "tasks_per_member" in productivity

        # Check members count
        assert isinstance(data["active_members"], int)
        assert data["active_members"] >= 1

        # Check recent tasks
        assert isinstance(data["recent_tasks"], list)

    def test_team_dashboard_not_member(self, client, test_team):
        """Test getting team dashboard when not a member."""
        # Create new user not in team
        new_user_data = {
            "email": "notinteam@example.com",
            "name": "Not In Team User",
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

        response = client.get(f"/api/dashboard/team/{test_team.id}", headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_team_dashboard_nonexistent_team(self, client, auth_headers):
        """Test getting dashboard for non-existent team."""
        response = client.get("/api/dashboard/team/99999", headers=auth_headers)

        # Tu endpoint verifica membership antes de verificar si existe el team
        # Como no es miembro de un team que no existe, devuelve 403
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_team_dashboard_no_auth(self, client, test_team):
        """Test getting team dashboard without authentication."""
        response = client.get(f"/api/dashboard/team/{test_team.id}")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_team_dashboard_productivity_calculation(self, client, auth_headers, test_team, test_project, test_user, db_session):
        """Test team productivity calculations."""
        from app.models import Task, TaskStatus, TaskPriority
        from datetime import datetime, timedelta

        # Create tasks completed in last 30 days
        recent_date = datetime.utcnow() - timedelta(days=15)
        old_date = datetime.utcnow() - timedelta(days=45)

        # Recent completed task
        recent_task = Task(
            project_id=test_project.id,
            title="Recent Completed Task",
            creator_id=test_user.id,
            status=TaskStatus.DONE,
            priority=TaskPriority.MEDIUM
        )
        recent_task.updated_at = recent_date
        db_session.add(recent_task)

        # Old completed task (should not count)
        old_task = Task(
            project_id=test_project.id,
            title="Old Completed Task",
            creator_id=test_user.id,
            status=TaskStatus.DONE,
            priority=TaskPriority.MEDIUM
        )
        old_task.updated_at = old_date
        db_session.add(old_task)

        # Recent incomplete task
        recent_incomplete = Task(
            project_id=test_project.id,
            title="Recent Incomplete Task",
            creator_id=test_user.id,
            status=TaskStatus.TODO,
            priority=TaskPriority.MEDIUM
        )
        recent_incomplete.created_at = recent_date
        db_session.add(recent_incomplete)

        db_session.commit()

        response = client.get(f"/api/dashboard/team/{test_team.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        productivity = data["team_productivity"]
        assert productivity["completed_tasks_last_30_days"] >= 1
        assert productivity["total_tasks_last_30_days"] >= 2
        assert 0 <= productivity["completion_rate"] <= 100
        assert productivity["tasks_per_member"] >= 0

    def test_team_dashboard_recent_tasks_order(self, client, auth_headers, test_team, test_project, test_user, db_session):
        """Test that recent tasks are ordered by creation date."""
        from app.models import Task, TaskStatus, TaskPriority
        from datetime import datetime, timedelta

        # Usar fechas explícitas en lugar de time.sleep()
        older_time = datetime.utcnow() - timedelta(minutes=10)
        newer_time = datetime.utcnow() - timedelta(minutes=5)

        # Create older task
        task1 = Task(
            project_id=test_project.id,
            title="Older Task",
            creator_id=test_user.id,
            status=TaskStatus.TODO,
            priority=TaskPriority.MEDIUM
        )
        # Establecer explícitamente la fecha de creación
        task1.created_at = older_time
        db_session.add(task1)
        db_session.commit()

        # Create newer task
        task2 = Task(
            project_id=test_project.id,
            title="Newer Task",
            creator_id=test_user.id,
            status=TaskStatus.TODO,
            priority=TaskPriority.MEDIUM
        )
        # Establecer explícitamente la fecha de creación
        task2.created_at = newer_time
        db_session.add(task2)
        db_session.commit()

        response = client.get(f"/api/dashboard/team/{test_team.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        recent_tasks = data["recent_tasks"]

        # Verificar que ambas tareas están presentes
        task_titles = [task["title"] for task in recent_tasks]
        assert "Newer Task" in task_titles
        assert "Older Task" in task_titles

        # Verificar el orden: la tarea más nueva debería aparecer primero
        if len(recent_tasks) >= 2:
            newer_task_index = next((i for i, task in enumerate(recent_tasks) if task["title"] == "Newer Task"), -1)
            older_task_index = next((i for i, task in enumerate(recent_tasks) if task["title"] == "Older Task"), -1)

            if newer_task_index != -1 and older_task_index != -1:
                assert newer_task_index < older_task_index, f"Newer task at index {newer_task_index}, older task at index {older_task_index}. Tasks: {[t['title'] for t in recent_tasks]}"




class TestDashboardStatsOverview:
    """Test dashboard statistics overview endpoints."""

    def test_get_stats_overview(self, client, auth_headers, test_user, test_task):
        """Test getting user statistics overview."""
        response = client.get("/api/dashboard/stats/overview", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Check required fields
        assert "user_id" in data
        assert "total_tasks_assigned" in data
        assert "pending_tasks" in data
        assert "completed_tasks" in data
        assert "teams_count" in data
        assert "active_projects" in data
        assert "comments_last_month" in data

        # Check data types
        assert isinstance(data["user_id"], int)
        assert isinstance(data["total_tasks_assigned"], int)
        assert isinstance(data["pending_tasks"], int)
        assert isinstance(data["completed_tasks"], int)
        assert isinstance(data["teams_count"], int)
        assert isinstance(data["active_projects"], int)
        assert isinstance(data["comments_last_month"], int)

        # Check logical constraints
        assert data["user_id"] == test_user.id
        assert data["total_tasks_assigned"] >= 0
        assert data["pending_tasks"] >= 0
        assert data["completed_tasks"] >= 0
        assert data["pending_tasks"] + data["completed_tasks"] <= data["total_tasks_assigned"]

    def test_get_team_stats_overview(self, client, auth_headers, test_team, test_task):
        """Test getting team statistics overview."""
        response = client.get(f"/api/dashboard/stats/team/{test_team.id}/overview", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Check required fields
        assert "team_id" in data
        assert "total_tasks" in data
        assert "pending_tasks" in data
        assert "completed_tasks" in data
        assert "total_projects" in data
        assert "active_projects" in data
        assert "members_count" in data

        # Check data types and values
        assert data["team_id"] == test_team.id
        assert isinstance(data["total_tasks"], int)
        assert isinstance(data["pending_tasks"], int)
        assert isinstance(data["completed_tasks"], int)
        assert isinstance(data["total_projects"], int)
        assert isinstance(data["active_projects"], int)
        assert isinstance(data["members_count"], int)

        # Check logical constraints
        assert data["total_tasks"] >= 0
        assert data["pending_tasks"] + data["completed_tasks"] <= data["total_tasks"]
        assert data["active_projects"] <= data["total_projects"]
        assert data["members_count"] >= 1  # At least the team owner

    def test_team_stats_overview_not_member(self, client, test_team):
        """Test getting team stats when not a member."""
        # Create new user not in team
        new_user_data = {
            "email": "notinteam@example.com",
            "name": "Not In Team User",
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

        response = client.get(f"/api/dashboard/stats/team/{test_team.id}/overview", headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_stats_overview_no_auth(self, client):
        """Test getting stats overview without authentication."""
        response = client.get("/api/dashboard/stats/overview")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_team_stats_overview_no_auth(self, client, test_team):
        """Test getting team stats overview without authentication."""
        response = client.get(f"/api/dashboard/stats/team/{test_team.id}/overview")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestDashboardPerformance:
    """Test dashboard performance with large datasets."""

    def test_personal_dashboard_with_many_tasks(self, client, auth_headers, test_user, test_project, db_session):
        """Test personal dashboard performance with many tasks."""
        from app.models import Task, TaskStatus, TaskPriority

        # Create many tasks
        tasks = []
        for i in range(100):
            task = Task(
                project_id=test_project.id,
                title=f"Performance Test Task {i}",
                creator_id=test_user.id,
                assignee_id=test_user.id,
                status=TaskStatus.TODO if i % 2 == 0 else TaskStatus.DONE,
                priority=TaskPriority.MEDIUM
            )
            tasks.append(task)

        db_session.add_all(tasks)
        db_session.commit()

        # Should still respond quickly
        import time
        start_time = time.time()

        response = client.get("/api/dashboard/personal", headers=auth_headers)

        end_time = time.time()

        assert response.status_code == status.HTTP_200_OK
        assert end_time - start_time < 5.0  # Should complete in under 5 seconds

        data = response.json()
        assert data["assigned_tasks_count"] >= 100

    def test_team_dashboard_with_many_members_and_tasks(self, client, auth_headers, test_team, test_project, db_session):
        """Test team dashboard with many members and tasks."""
        from app.models import User, TeamMember, TeamMemberRole, Task, TaskStatus, TaskPriority
        from app.core.security import get_password_hash

        # Create many users and add them to team
        users = []
        for i in range(20):
            user = User(
                email=f"teamuser{i}@example.com",
                name=f"Team User {i}",
                password_hash=get_password_hash("password123")
            )
            users.append(user)

        db_session.add_all(users)
        db_session.commit()

        # Add users to team
        for user in users:
            member = TeamMember(
                team_id=test_team.id,
                user_id=user.id,
                role=TeamMemberRole.MEMBER
            )
            db_session.add(member)

        # Create many tasks
        tasks = []
        for i in range(200):
            task = Task(
                project_id=test_project.id,
                title=f"Team Performance Test Task {i}",
                creator_id=users[i % len(users)].id,
                assignee_id=users[i % len(users)].id,
                status=TaskStatus.TODO if i % 3 == 0 else TaskStatus.DONE,
                priority=TaskPriority.MEDIUM
            )
            tasks.append(task)

        db_session.add_all(tasks)
        db_session.commit()

        # Should still respond in reasonable time
        import time
        start_time = time.time()

        response = client.get(f"/api/dashboard/team/{test_team.id}", headers=auth_headers)

        end_time = time.time()

        assert response.status_code == status.HTTP_200_OK
        assert end_time - start_time < 10.0  # Should complete in under 10 seconds

        data = response.json()
        assert data["active_members"] >= 20
# tests/integration/test_full_workflow.py
"""
Integration tests for complete API workflows.
These tests simulate real user scenarios from start to finish.
"""
import pytest
from fastapi import status
from datetime import datetime, timedelta


class TestCompleteUserWorkflow:
    """Test complete user workflow from registration to task management."""

    def test_complete_user_journey(self, client):
        """Test complete user journey: register -> login -> create team -> project -> tasks -> comments."""

        # 1. User Registration
        user_data = {
            "email": "workflow.user@example.com",
            "name": "Workflow User",
            "password": "workflowpass123"
        }

        register_response = client.post("/api/auth/register", json=user_data)
        assert register_response.status_code == status.HTTP_201_CREATED
        user_id = register_response.json()["id"]

        # 2. User Login
        login_response = client.post("/api/auth/login", json={
            "email": user_data["email"],
            "password": user_data["password"]
        })
        assert login_response.status_code == status.HTTP_200_OK
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 3. Create Team
        team_data = {
            "name": "Workflow Team",
            "description": "Team created during workflow test"
        }

        team_response = client.post("/api/teams/", headers=headers, json=team_data)
        assert team_response.status_code == status.HTTP_201_CREATED
        team_id = team_response.json()["id"]

        # 4. Create Project
        project_data = {
            "name": "Workflow Project",
            "description": "Project created during workflow test",
            "team_id": team_id
        }

        project_response = client.post("/api/projects/", headers=headers, json=project_data)
        assert project_response.status_code == status.HTTP_201_CREATED
        project_id = project_response.json()["id"]

        # 5. Create Tasks
        task1_data = {
            "title": "First Workflow Task",
            "description": "First task in the workflow",
            "project_id": project_id,
            "priority": "high"
        }

        task1_response = client.post("/api/tasks/", headers=headers, json=task1_data)
        assert task1_response.status_code == status.HTTP_201_CREATED
        task1_id = task1_response.json()["id"]

        task2_data = {
            "title": "Second Workflow Task",
            "description": "Second task in the workflow",
            "project_id": project_id,
            "assignee_id": user_id,
            "priority": "medium",
            "due_date": (datetime.utcnow() + timedelta(days=7)).isoformat()
        }

        task2_response = client.post("/api/tasks/", headers=headers, json=task2_data)
        assert task2_response.status_code == status.HTTP_201_CREATED
        task2_id = task2_response.json()["id"]

        # 6. Update Task Status
        task_update = {"status": "in_progress"}
        update_response = client.put(f"/api/tasks/{task1_id}", headers=headers, json=task_update)
        assert update_response.status_code == status.HTTP_200_OK
        assert update_response.json()["status"] == "in_progress"

        # 7. Add Comments
        comment_data = {
            "content": "Starting work on this task"
        }

        comment_response = client.post(
            f"/api/tasks/{task1_id}/comments",
            headers=headers,
            json=comment_data
        )
        assert comment_response.status_code == status.HTTP_201_CREATED
        comment_id = comment_response.json()["id"]

        # 8. Check Personal Dashboard
        dashboard_response = client.get("/api/dashboard/personal", headers=headers)
        assert dashboard_response.status_code == status.HTTP_200_OK
        dashboard_data = dashboard_response.json()

        assert dashboard_data["assigned_tasks_count"] >= 1
        assert dashboard_data["my_tasks"]["in_progress"] >= 1
        assert len(dashboard_data["upcoming_deadlines"]) >= 1

        # 9. Check Team Dashboard
        team_dashboard_response = client.get(f"/api/dashboard/team/{team_id}", headers=headers)
        assert team_dashboard_response.status_code == status.HTTP_200_OK
        team_dashboard_data = team_dashboard_response.json()

        assert team_dashboard_data["active_members"] == 1
        assert team_dashboard_data["team_tasks"]["in_progress"] >= 1

        # 10. Complete Task
        complete_task = {"status": "done"}
        complete_response = client.put(f"/api/tasks/{task1_id}", headers=headers, json=complete_task)
        assert complete_response.status_code == status.HTTP_200_OK

        # 11. Verify Final State
        final_dashboard = client.get("/api/dashboard/personal", headers=headers)
        final_data = final_dashboard.json()
        assert final_data["my_tasks"]["done"] >= 1


class TestTeamCollaborationWorkflow:
    """Test team collaboration workflow with multiple users."""

    def test_multi_user_collaboration(self, client):
        """Test collaboration between multiple users in a team."""

        # Create first user (team owner)
        owner_data = {
            "email": "team.owner@example.com",
            "name": "Team Owner",
            "password": "ownerpass123"
        }

        client.post("/api/auth/register", json=owner_data)
        owner_login = client.post("/api/auth/login", json={
            "email": owner_data["email"],
            "password": owner_data["password"]
        })
        owner_token = owner_login.json()["access_token"]
        owner_headers = {"Authorization": f"Bearer {owner_token}"}
        owner_id = owner_login.json().get("user_id")  # Adjust based on your login response

        # Create second user
        member_data = {
            "email": "team.member@example.com",
            "name": "Team Member",
            "password": "memberpass123"
        }

        member_register = client.post("/api/auth/register", json=member_data)
        member_id = member_register.json()["id"]

        member_login = client.post("/api/auth/login", json={
            "email": member_data["email"],
            "password": member_data["password"]
        })
        member_token = member_login.json()["access_token"]
        member_headers = {"Authorization": f"Bearer {member_token}"}

        # Owner creates team
        team_data = {
            "name": "Collaboration Team",
            "description": "Team for testing collaboration"
        }

        team_response = client.post("/api/teams/", headers=owner_headers, json=team_data)
        team_id = team_response.json()["id"]

        # Owner invites member
        invitation_data = {"email": member_data["email"]}
        invite_response = client.post(
            f"/api/teams/{team_id}/invite",
            headers=owner_headers,
            json=invitation_data
        )
        assert invite_response.status_code == status.HTTP_201_CREATED
        invitation_id = invite_response.json()["id"]

        # Member accepts invitation
        accept_response = client.post(
            f"/api/teams/invitations/{invitation_id}/accept",
            headers=member_headers
        )
        assert accept_response.status_code == status.HTTP_200_OK

        # Owner creates project
        project_data = {
            "name": "Collaboration Project",
            "description": "Project for testing collaboration",
            "team_id": team_id
        }

        project_response = client.post("/api/projects/", headers=owner_headers, json=project_data)
        project_id = project_response.json()["id"]

        # Owner creates task and assigns to member
        task_data = {
            "title": "Collaborative Task",
            "description": "Task assigned to team member",
            "project_id": project_id,
            "assignee_id": member_id,
            "priority": "high"
        }

        task_response = client.post("/api/tasks/", headers=owner_headers, json=task_data)
        task_id = task_response.json()["id"]

        # Member updates task status
        update_data = {"status": "in_progress"}
        member_update = client.put(f"/api/tasks/{task_id}", headers=member_headers, json=update_data)
        assert member_update.status_code == status.HTTP_200_OK

        # Member adds comment
        comment_data = {"content": "Started working on this task"}
        comment_response = client.post(
            f"/api/tasks/{task_id}/comments",
            headers=member_headers,
            json=comment_data
        )
        assert comment_response.status_code == status.HTTP_201_CREATED

        # Owner can see member's progress
        task_details = client.get(f"/api/tasks/{task_id}", headers=owner_headers)
        assert task_details.json()["status"] == "in_progress"

        comments_response = client.get(f"/api/tasks/{task_id}/comments", headers=owner_headers)
        assert len(comments_response.json()) >= 1

        # Both users can see team dashboard
        owner_dashboard = client.get(f"/api/dashboard/team/{team_id}", headers=owner_headers)
        member_dashboard = client.get(f"/api/dashboard/team/{team_id}", headers=member_headers)

        assert owner_dashboard.status_code == status.HTTP_200_OK
        assert member_dashboard.status_code == status.HTTP_200_OK
        assert owner_dashboard.json()["active_members"] == 2
        assert member_dashboard.json()["active_members"] == 2


class TestProjectLifecycleWorkflow:
    """Test complete project lifecycle from creation to completion."""

    def test_project_lifecycle(self, client):
        """Test complete project lifecycle."""

        # Setup user
        user_data = {
            "email": "project.manager@example.com",
            "name": "Project Manager",
            "password": "projectpass123"
        }

        client.post("/api/auth/register", json=user_data)
        login_response = client.post("/api/auth/login", json={
            "email": user_data["email"],
            "password": user_data["password"]
        })
        headers = {"Authorization": f"Bearer {login_response.json()['access_token']}"}

        # Create team
        team_response = client.post("/api/teams/", headers=headers, json={
            "name": "Project Team",
            "description": "Team for project lifecycle test"
        })
        team_id = team_response.json()["id"]

        # Create project
        project_response = client.post("/api/projects/", headers=headers, json={
            "name": "Lifecycle Project",
            "description": "Project to test complete lifecycle",
            "team_id": team_id
        })
        project_id = project_response.json()["id"]
        assert project_response.json()["status"] == "active"

        # Create multiple tasks for different phases
        tasks = [
            {"title": "Requirements Analysis", "priority": "high"},
            {"title": "Design Phase", "priority": "high"},
            {"title": "Development", "priority": "medium"},
            {"title": "Testing", "priority": "medium"},
            {"title": "Deployment", "priority": "low"}
        ]

        task_ids = []
        for task_data in tasks:
            task_data.update({"project_id": project_id})
            task_response = client.post("/api/tasks/", headers=headers, json=task_data)
            task_ids.append(task_response.json()["id"])

        # Progress through tasks
        statuses = ["in_progress", "review", "done", "done", "done"]
        for i, (task_id, status) in enumerate(zip(task_ids, statuses)):
            update_response = client.put(
                f"/api/tasks/{task_id}",
                headers=headers,
                json={"status": status}
            )
            assert update_response.status_code == status.HTTP_200_OK

            # Add progress comment
            comment_response = client.post(
                f"/api/tasks/{task_id}/comments",
                headers=headers,
                json={"content": f"Task {i+1} progress update"}
            )
            assert comment_response.status_code == status.HTTP_201_CREATED

        # Check project progress via dashboard
        dashboard_response = client.get(f"/api/dashboard/team/{team_id}", headers=headers)
        dashboard_data = dashboard_response.json()

        assert dashboard_data["team_tasks"]["done"] >= 3
        assert dashboard_data["team_tasks"]["in_progress"] >= 1

        # Complete remaining tasks
        for task_id in task_ids[:2]:  # Complete first two tasks
            client.put(f"/api/tasks/{task_id}", headers=headers, json={"status": "done"})

        # Archive project when complete
        archive_response = client.post(f"/api/projects/{project_id}/archive", headers=headers)
        assert archive_response.status_code == status.HTTP_200_OK
        assert archive_response.json()["status"] == "archived"

        # Verify project appears as archived
        projects_response = client.get("/api/projects/", headers=headers)
        archived_project = next(
            (p for p in projects_response.json() if p["id"] == project_id),
            None
        )
        assert archived_project["status"] == "archived"


class TestErrorHandlingWorkflow:
    """Test error handling across different API operations."""

    def test_permission_errors_workflow(self, client):
        """Test permission error handling in a realistic workflow."""

        # Create two users
        user1_data = {
            "email": "user1@example.com",
            "name": "User One",
            "password": "user1pass123"
        }

        user2_data = {
            "email": "user2@example.com",
            "name": "User Two",
            "password": "user2pass123"
        }

        client.post("/api/auth/register", json=user1_data)
        client.post("/api/auth/register", json=user2_data)

        # Login both users
        user1_login = client.post("/api/auth/login", json={
            "email": user1_data["email"],
            "password": user1_data["password"]
        })
        user1_headers = {"Authorization": f"Bearer {user1_login.json()['access_token']}"}

        user2_login = client.post("/api/auth/login", json={
            "email": user2_data["email"],
            "password": user2_data["password"]
        })
        user2_headers = {"Authorization": f"Bearer {user2_login.json()['access_token']}"}

        # User1 creates team and project
        team_response = client.post("/api/teams/", headers=user1_headers, json={
            "name": "Private Team",
            "description": "Team that user2 shouldn't access"
        })
        team_id = team_response.json()["id"]

        project_response = client.post("/api/projects/", headers=user1_headers, json={
            "name": "Private Project",
            "description": "Project that user2 shouldn't access",
            "team_id": team_id
        })
        project_id = project_response.json()["id"]

        task_response = client.post("/api/tasks/", headers=user1_headers, json={
            "title": "Private Task",
            "description": "Task that user2 shouldn't access",
            "project_id": project_id
        })
        task_id = task_response.json()["id"]

        # User2 tries to access user1's resources (should fail)

        # Try to view team
        team_access = client.get(f"/api/teams/{team_id}", headers=user2_headers)
        assert team_access.status_code == status.HTTP_403_FORBIDDEN

        # Try to update team
        team_update = client.put(
            f"/api/teams/{team_id}",
            headers=user2_headers,
            json={"name": "Hacked Team"}
        )
        assert team_update.status_code == status.HTTP_403_FORBIDDEN

        # Try to view project
        project_access = client.get(f"/api/projects/{project_id}", headers=user2_headers)
        assert project_access.status_code == status.HTTP_403_FORBIDDEN

        # Try to create task in user1's project
        unauthorized_task = client.post("/api/tasks/", headers=user2_headers, json={
            "title": "Unauthorized Task",
            "project_id": project_id
        })
        assert unauthorized_task.status_code == status.HTTP_403_FORBIDDEN

        # Try to view task
        task_access = client.get(f"/api/tasks/{task_id}", headers=user2_headers)
        assert task_access.status_code == status.HTTP_403_FORBIDDEN

        # Try to comment on task
        comment_attempt = client.post(
            f"/api/tasks/{task_id}/comments",
            headers=user2_headers,
            json={"content": "Unauthorized comment"}
        )
        assert comment_attempt.status_code == status.HTTP_403_FORBIDDEN

        # Try to view team dashboard
        dashboard_access = client.get(f"/api/dashboard/team/{team_id}", headers=user2_headers)
        assert dashboard_access.status_code == status.HTTP_403_FORBIDDEN

        # Verify user1 still has access to everything
        assert client.get(f"/api/teams/{team_id}", headers=user1_headers).status_code == status.HTTP_200_OK
        assert client.get(f"/api/projects/{project_id}", headers=user1_headers).status_code == status.HTTP_200_OK
        assert client.get(f"/api/tasks/{task_id}", headers=user1_headers).status_code == status.HTTP_200_OK
        assert client.get(f"/api/dashboard/team/{team_id}", headers=user1_headers).status_code == status.HTTP_200_OK

    def test_data_consistency_workflow(self, client):
        """Test data consistency when operations fail."""

        # Setup user
        user_data = {
            "email": "consistency.user@example.com",
            "name": "Consistency User",
            "password": "consistencypass123"
        }

        client.post("/api/auth/register", json=user_data)
        login_response = client.post("/api/auth/login", json={
            "email": user_data["email"],
            "password": user_data["password"]
        })
        headers = {"Authorization": f"Bearer {login_response.json()['access_token']}"}

        # Create team and project
        team_response = client.post("/api/teams/", headers=headers, json={
            "name": "Consistency Team"
        })
        team_id = team_response.json()["id"]

        project_response = client.post("/api/projects/", headers=headers, json={
            "name": "Consistency Project",
            "team_id": team_id
        })
        project_id = project_response.json()["id"]

        # Try to create task with invalid data
        invalid_task = client.post("/api/tasks/", headers=headers, json={
            "title": "",  # Empty title should fail
            "project_id": project_id
        })
        assert invalid_task.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

        # Verify no task was created
        tasks_response = client.get("/api/tasks/", headers=headers)
        initial_task_count = len(tasks_response.json())

        # Create valid task
        valid_task = client.post("/api/tasks/", headers=headers, json={
            "title": "Valid Task",
            "project_id": project_id
        })
        assert valid_task.status_code == status.HTTP_201_CREATED
        task_id = valid_task.json()["id"]

        # Verify task count increased by exactly 1
        tasks_response = client.get("/api/tasks/", headers=headers)
        assert len(tasks_response.json()) == initial_task_count + 1

        # Try to assign task to non-existent user
        invalid_assignment = client.put(f"/api/tasks/{task_id}", headers=headers, json={
            "assignee_id": 99999
        })
        assert invalid_assignment.status_code == status.HTTP_400_BAD_REQUEST

        # Verify task wasn't modified
        task_check = client.get(f"/api/tasks/{task_id}", headers=headers)
        assert task_check.json()["assignee_id"] is None

        # Delete project with tasks should fail
        delete_response = client.delete(f"/api/projects/{project_id}", headers=headers)
        assert delete_response.status_code == status.HTTP_400_BAD_REQUEST

        # Verify project still exists
        project_check = client.get(f"/api/projects/{project_id}", headers=headers)
        assert project_check.status_code == status.HTTP_200_OK
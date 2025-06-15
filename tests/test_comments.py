# tests/test_comments.py
import pytest
from fastapi import status


class TestCommentCreation:
    """Test comment creation functionality."""

    def test_create_comment_success(self, client, auth_headers, test_task, valid_comment_data):
        """Test successful comment creation."""
        response = client.post(
            f"/api/tasks/{test_task.id}/comments",
            headers=auth_headers,
            json=valid_comment_data
        )

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["content"] == valid_comment_data["content"]
        assert data["task_id"] == test_task.id
        assert "id" in data
        assert "user_id" in data
        assert "created_at" in data
        assert "user" in data

    def test_create_comment_with_mentions(self, client, auth_headers, test_task, test_user2, test_team, db_session):
        """Test creating comment with user mentions."""
        from app.models import TeamMember, TeamMemberRole

        # Add test_user2 to team so they can be mentioned
        member = TeamMember(
            team_id=test_team.id,
            user_id=test_user2.id,
            role=TeamMemberRole.MEMBER
        )
        db_session.add(member)
        db_session.commit()

        comment_data = {
            "content": "This comment mentions a user",
            "mentions": [test_user2.id]
        }

        response = client.post(
            f"/api/tasks/{test_task.id}/comments",
            headers=auth_headers,
            json=comment_data
        )

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["mentions"] == [test_user2.id]

    def test_create_comment_invalid_mentions(self, client, auth_headers, test_task):
        """Test creating comment with invalid mentions (users not in team)."""
        # Create user not in team
        new_user_data = {
            "email": "notinteam@example.com",
            "name": "Not In Team User",
            "password": "password123"
        }
        register_response = client.post("/api/auth/register", json=new_user_data)
        new_user_id = register_response.json()["id"]

        comment_data = {
            "content": "This comment has invalid mentions",
            "mentions": [new_user_id]
        }

        response = client.post(
            f"/api/tasks/{test_task.id}/comments",
            headers=auth_headers,
            json=comment_data
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_comment_mentions_duplicate_validation(self, client, auth_headers, test_task, test_user2, test_team, db_session):
        """Test comment mentions with duplicate user IDs."""
        from app.models import TeamMember, TeamMemberRole

        # Add test_user2 to team
        member = TeamMember(
            team_id=test_team.id,
            user_id=test_user2.id,
            role=TeamMemberRole.MEMBER
        )
        db_session.add(member)
        db_session.commit()

        comment_data = {
            "content": "Test comment with duplicate mentions",
            "mentions": [test_user2.id, test_user2.id]  # Duplicate mentions
        }

        response = client.post(
            f"/api/tasks/{test_task.id}/comments",
            headers=auth_headers,
            json=comment_data
        )

        # Should either be accepted (duplicates removed) or rejected
        assert response.status_code in [status.HTTP_201_CREATED, status.HTTP_400_BAD_REQUEST]

    def test_comment_mentions_self(self, client, auth_headers, test_task, test_user):
        """Test comment mentioning oneself."""
        comment_data = {
            "content": "Test comment mentioning myself",
            "mentions": [test_user.id]
        }

        response = client.post(
            f"/api/tasks/{test_task.id}/comments",
            headers=auth_headers,
            json=comment_data
        )

        # Should be allowed - users can mention themselves
        assert response.status_code == status.HTTP_201_CREATED

    def test_comment_mentions_invalid_format(self, client, auth_headers, test_task):
        """Test comment mentions with invalid format."""
        comment_data = {
            "content": "Test comment",
            "mentions": ["invalid", "not_a_number"]
        }

        response = client.post(
            f"/api/tasks/{test_task.id}/comments",
            headers=auth_headers,
            json=comment_data
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestCommentSecurity:
    """Test comment security features."""

    def test_comment_author_info_included(self, client, auth_headers, test_comment):
        """Test that comment includes author information."""
        response = client.get(f"/api/comments/{test_comment.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "user" in data
        assert "id" in data["user"]
        assert "name" in data["user"]
        assert "email" in data["user"]
        # Should not include password information
        assert "password" not in data["user"]
        assert "password_hash" not in data["user"]

    def test_comment_task_access_required(self, client, auth_headers, test_task):
        """Test that comment operations require task access."""
        # This is tested throughout other test methods but worth highlighting
        # that all comment operations verify task access first
        pass

    def test_comment_isolation_between_tasks(self, client, auth_headers, test_user, test_project, db_session):
        """Test that comments are isolated between different tasks."""
        from app.models import Task, TaskStatus, TaskPriority, Comment

        # Create second task
        task2 = Task(
            project_id=test_project.id,
            title="Second Task",
            description="Another task for isolation testing",
            creator_id=test_user.id,
            status=TaskStatus.TODO,
            priority=TaskPriority.MEDIUM
        )
        db_session.add(task2)
        db_session.commit()
        db_session.refresh(task2)

        # Create comment on second task
        comment2 = Comment(
            task_id=task2.id,
            user_id=test_user.id,
            content="Comment on second task"
        )
        db_session.add(comment2)
        db_session.commit()

        # Get comments for first task - should not include comment from second task
        response = client.get(f"/api/tasks/{test_project.tasks[0].id}/comments", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK

        comments = response.json()
        task2_comment_ids = [c["id"] for c in comments if c["id"] == comment2.id]
        assert len(task2_comment_ids) == 0


class TestCommentTimestamps:
    """Test comment timestamp functionality."""

    def test_comment_created_at_timestamp(self, client, auth_headers, test_task, valid_comment_data):
        """Test that comment includes created_at timestamp."""
        response = client.post(
            f"/api/tasks/{test_task.id}/comments",
            headers=auth_headers,
            json=valid_comment_data
        )

        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "created_at" in data
        assert data["created_at"] is not None

        # Verify timestamp format (ISO format)
        from datetime import datetime
        try:
            datetime.fromisoformat(data["created_at"].replace('Z', '+00:00'))
        except ValueError:
            pytest.fail("created_at timestamp is not in valid ISO format")

    def test_comment_updated_at_timestamp(self, client, auth_headers, test_comment):
        """Test that comment includes updated_at timestamp after update."""
        original_response = client.get(f"/api/comments/{test_comment.id}", headers=auth_headers)
        original_data = original_response.json()
        original_updated_at = original_data["updated_at"]

        # Small delay to ensure different timestamp
        import time
        time.sleep(0.01)

        # Update comment
        update_data = {"content": "Updated content"}
        response = client.put(
            f"/api/comments/{test_comment.id}",
            headers=auth_headers,
            json=update_data
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "updated_at" in data
        assert data["updated_at"] != original_updated_at


class TestCommentPagination:
    """Test comment pagination in detail."""

    def test_comment_pagination_first_page(self, client, auth_headers, test_task, db_session):
        """Test getting first page of comments."""
        from app.models import Comment

        # Create multiple comments
        for i in range(25):
            comment = Comment(
                task_id=test_task.id,
                user_id=test_task.creator_id,
                content=f"Pagination test comment {i}"
            )
            db_session.add(comment)
        db_session.commit()

        response = client.get(
            f"/api/tasks/{test_task.id}/comments?page=1&limit=10",
            headers=auth_headers
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) == 10

    def test_comment_pagination_last_page(self, client, auth_headers, test_task, db_session):
        """Test getting last page of comments."""
        from app.models import Comment

        # Create exactly 15 comments (plus existing ones)
        for i in range(15):
            comment = Comment(
                task_id=test_task.id,
                user_id=test_task.creator_id,
                content=f"Last page test comment {i}"
            )
            db_session.add(comment)
        db_session.commit()

        # Get second page with limit 10 - should have remaining comments
        response = client.get(
            f"/api/tasks/{test_task.id}/comments?page=2&limit=10",
            headers=auth_headers
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) >= 5  # At least 5 comments on second page

    def test_comment_pagination_invalid_page(self, client, auth_headers, test_task):
        """Test pagination with invalid page parameters."""
        # Test negative page
        response = client.get(
            f"/api/tasks/{test_task.id}/comments?page=-1",
            headers=auth_headers
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

        # Test zero page
        response = client.get(
            f"/api/tasks/{test_task.id}/comments?page=0",
            headers=auth_headers
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_comment_pagination_invalid_limit(self, client, auth_headers, test_task):
        """Test pagination with invalid limit parameters."""
        # Test limit too large
        response = client.get(
            f"/api/tasks/{test_task.id}/comments?limit=1000",
            headers=auth_headers
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

        # Test negative limit
        response = client.get(
            f"/api/tasks/{test_task.id}/comments?limit=-1",
            headers=auth_headers
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITYD_REQUEST

    def test_create_comment_no_task_access(self, client, test_task):
        """Test creating comment without task access."""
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

        comment_data = {"content": "Should not work"}

        response = client.post(
            f"/api/tasks/{test_task.id}/comments",
            headers=headers,
            json=comment_data
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_create_comment_nonexistent_task(self, client, auth_headers, valid_comment_data):
        """Test creating comment for non-existent task."""
        response = client.post(
            "/api/tasks/99999/comments",
            headers=auth_headers,
            json=valid_comment_data
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_create_comment_no_auth(self, client, test_task, valid_comment_data):
        """Test creating comment without authentication."""
        response = client.post(
            f"/api/tasks/{test_task.id}/comments",
            json=valid_comment_data
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_create_comment_empty_content(self, client, auth_headers, test_task):
        """Test creating comment with empty content."""
        comment_data = {"content": ""}

        response = client.post(
            f"/api/tasks/{test_task.id}/comments",
            headers=auth_headers,
            json=comment_data
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_create_comment_missing_content(self, client, auth_headers, test_task):
        """Test creating comment without content field."""
        comment_data = {"mentions": []}

        response = client.post(
            f"/api/tasks/{test_task.id}/comments",
            headers=auth_headers,
            json=comment_data
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestCommentRetrieval:
    """Test comment retrieval functionality."""

    def test_get_task_comments(self, client, auth_headers, test_task, test_comment):
        """Test getting comments for a task."""
        response = client.get(f"/api/tasks/{test_task.id}/comments", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1

        comment_ids = [comment["id"] for comment in data]
        assert test_comment.id in comment_ids

    def test_get_task_comments_with_pagination(self, client, auth_headers, test_task, db_session):
        """Test getting comments with pagination."""
        from app.models import Comment

        # Create multiple comments
        for i in range(15):
            comment = Comment(
                task_id=test_task.id,
                user_id=test_task.creator_id,
                content=f"Test comment {i}"
            )
            db_session.add(comment)
        db_session.commit()

        # Test pagination
        response = client.get(
            f"/api/tasks/{test_task.id}/comments?page=1&limit=5",
            headers=auth_headers
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) <= 5

    def test_get_task_comments_ordered_by_date(self, client, auth_headers, test_task, db_session):
        """Test that comments are returned in date order (newest first)."""
        from app.models import Comment
        from datetime import datetime, timedelta

        # Create comments with different timestamps
        older_comment = Comment(
            task_id=test_task.id,
            user_id=test_task.creator_id,
            content="Older comment"
        )
        db_session.add(older_comment)
        db_session.commit()

        # Add a small delay to ensure different timestamps
        import time
        time.sleep(0.01)

        newer_comment = Comment(
            task_id=test_task.id,
            user_id=test_task.creator_id,
            content="Newer comment"
        )
        db_session.add(newer_comment)
        db_session.commit()

        response = client.get(f"/api/tasks/{test_task.id}/comments", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) >= 2

        # Newer comment should be first
        assert data[0]["content"] == "Newer comment"

    def test_get_task_comments_no_access(self, client, test_task):
        """Test getting comments without task access."""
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

        response = client.get(f"/api/tasks/{test_task.id}/comments", headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_get_task_comments_nonexistent_task(self, client, auth_headers):
        """Test getting comments for non-existent task."""
        response = client.get("/api/tasks/99999/comments", headers=auth_headers)

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_get_task_comments_empty_list(self, client, auth_headers, test_project, test_user, db_session):
        """Test getting comments for task with no comments."""
        from app.models import Task, TaskStatus, TaskPriority

        # Create task without comments
        task_without_comments = Task(
            project_id=test_project.id,
            title="Task Without Comments",
            description="This task has no comments",
            creator_id=test_user.id,
            status=TaskStatus.TODO,
            priority=TaskPriority.MEDIUM
        )
        db_session.add(task_without_comments)
        db_session.commit()
        db_session.refresh(task_without_comments)

        response = client.get(
            f"/api/tasks/{task_without_comments.id}/comments",
            headers=auth_headers
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data == []


class TestCommentUpdate:
    """Test comment update functionality."""

    def test_update_comment_as_author(self, client, auth_headers, test_comment):
        """Test updating comment as the author."""
        update_data = {"content": "Updated comment content"}

        response = client.put(
            f"/api/comments/{test_comment.id}",
            headers=auth_headers,
            json=update_data
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["content"] == update_data["content"]
        assert data["id"] == test_comment.id

    def test_update_comment_not_author(self, client, test_comment, test_user2, test_team, db_session):
        """Test updating comment when not the author."""
        from app.models import TeamMember, TeamMemberRole

        # Add test_user2 to team but they're not the comment author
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

        update_data = {"content": "Should not work"}

        response = client.put(
            f"/api/comments/{test_comment.id}",
            headers=headers,
            json=update_data
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_update_comment_no_access(self, client, test_comment):
        """Test updating comment without access."""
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

        update_data = {"content": "Should not work"}

        response = client.put(
            f"/api/comments/{test_comment.id}",
            headers=headers,
            json=update_data
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_update_comment_nonexistent(self, client, auth_headers):
        """Test updating non-existent comment."""
        update_data = {"content": "Should not work"}

        response = client.put(
            "/api/comments/99999",
            headers=auth_headers,
            json=update_data
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_update_comment_empty_content(self, client, auth_headers, test_comment):
        """Test updating comment with empty content."""
        update_data = {"content": ""}

        response = client.put(
            f"/api/comments/{test_comment.id}",
            headers=auth_headers,
            json=update_data
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestCommentDeletion:
    """Test comment deletion functionality."""

    def test_delete_comment_as_author(self, client, auth_headers, test_comment):
        """Test deleting comment as the author."""
        response = client.delete(f"/api/comments/{test_comment.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_204_NO_CONTENT

        # Verify comment is deleted
        get_response = client.get(f"/api/comments/{test_comment.id}", headers=auth_headers)
        assert get_response.status_code == status.HTTP_404_NOT_FOUND

    def test_delete_comment_not_author(self, client, test_comment, test_user2, test_team, db_session):
        """Test deleting comment when not the author."""
        from app.models import TeamMember, TeamMemberRole

        # Add test_user2 to team but they're not the comment author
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

        response = client.delete(f"/api/comments/{test_comment.id}", headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_delete_comment_no_access(self, client, test_comment):
        """Test deleting comment without access."""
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

        response = client.delete(f"/api/comments/{test_comment.id}", headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_delete_comment_nonexistent(self, client, auth_headers):
        """Test deleting non-existent comment."""
        response = client.delete("/api/comments/99999", headers=auth_headers)

        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestGetCommentById:
    """Test getting individual comment by ID."""

    def test_get_comment_by_id_success(self, client, auth_headers, test_comment):
        """Test getting comment by ID successfully."""
        response = client.get(f"/api/comments/{test_comment.id}", headers=auth_headers)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == test_comment.id
        assert data["content"] == test_comment.content
        assert data["task_id"] == test_comment.task_id
        assert "user" in data

    def test_get_comment_by_id_no_access(self, client, test_comment):
        """Test getting comment by ID without access."""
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

        response = client.get(f"/api/comments/{test_comment.id}", headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_get_comment_by_id_nonexistent(self, client, auth_headers):
        """Test getting non-existent comment by ID."""
        response = client.get("/api/comments/99999", headers=auth_headers)

        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestCommentValidation:
    """Test comment validation."""

    def test_comment_content_max_length(self, client, auth_headers, test_task):
        """Test comment content maximum length validation."""
        # Test with very long content
        long_content = "x" * 10000  # 10,000 characters
        comment_data = {"content": long_content}

        response = client.post(
            f"/api/tasks/{test_task.id}/comments",
            headers=auth_headers,
            json=comment_data
        )

        # Should either succeed or be rejected based on your validation rules
        assert response.status_code in [status.HTTP_201_CREATED, status.HTTP_422_UNPROCESSABLE_ENTITY]

    def test_comment_mentions_validation(self, client, auth_headers, test_task):
        """Test comment mentions validation."""
        # Test with non-existent user IDs
        comment_data = {
            "content": "Test comment",
            "mentions": [99999, 88888]
        }

        response = client.post(
            f"/api/tasks/{test_task.id}/comments",
            headers=auth_headers,
            json=comment_data
        )

        assert response.status_code == status.HTTP_400_BA
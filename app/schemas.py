# app/schemas.py
from pydantic import BaseModel, EmailStr, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

# Enums (mismo que en models.py)
class UserRole(str, Enum):
    ADMIN = "admin"
    USER = "user"

class TeamMemberRole(str, Enum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"

class TaskStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    REVIEW = "review"
    DONE = "done"

class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"

class ProjectStatus(str, Enum):
    ACTIVE = "active"
    ARCHIVED = "archived"

class InvitationStatus(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EXPIRED = "expired"

class NotificationType(str, Enum):
    TASK_ASSIGNED = "task_assigned"
    COMMENT_ADDED = "comment_added"
    MENTION = "mention"
    DUE_DATE_REMINDER = "due_date_reminder"
    STATUS_CHANGED = "status_changed"

# =====================
# USER SCHEMAS
# =====================

class UserBase(BaseModel):
    email: EmailStr
    name: str

class UserCreate(UserBase):
    password: str

    @validator('password')
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters')
        return v

class UserUpdate(BaseModel):
    name: Optional[str] = None
    avatar_url: Optional[str] = None

class UserResponse(UserBase):
    id: int
    avatar_url: Optional[str] = None
    role: UserRole
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class UserSummary(BaseModel):
    """Version resumida para listados"""
    id: int
    name: str
    email: str
    avatar_url: Optional[str] = None

    class Config:
        from_attributes = True

# =====================
# AUTH SCHEMAS
# =====================

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int

class TokenData(BaseModel):
    user_id: Optional[int] = None

# =====================
# TEAM SCHEMAS
# =====================

class TeamBase(BaseModel):
    name: str
    description: Optional[str] = None

class TeamCreate(TeamBase):
    pass

class TeamUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None

class TeamResponse(TeamBase):
    id: int
    owner_id: int
    created_at: datetime
    updated_at: datetime
    owner: UserSummary
    member_count: Optional[int] = 0

    class Config:
        from_attributes = True

class TeamMemberResponse(BaseModel):
    id: int
    user_id: int
    role: TeamMemberRole
    joined_at: datetime
    user: UserSummary

    class Config:
        from_attributes = True

class TeamWithMembers(TeamResponse):
    members: List[TeamMemberResponse] = []

# =====================
# PROJECT SCHEMAS
# =====================

class ProjectBase(BaseModel):
    name: str
    description: Optional[str] = None

class ProjectCreate(ProjectBase):
    team_id: int

class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[ProjectStatus] = None

class ProjectResponse(ProjectBase):
    id: int
    team_id: int
    status: ProjectStatus
    created_at: datetime
    updated_at: datetime
    task_count: Optional[int] = 0

    class Config:
        from_attributes = True

class ProjectSummary(BaseModel):
    id: int
    name: str
    status: ProjectStatus

    class Config:
        from_attributes = True

# =====================
# TASK SCHEMAS
# =====================

class TaskBase(BaseModel):
    title: str
    description: Optional[str] = None
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: Optional[datetime] = None
    estimated_hours: Optional[int] = None
    tags: List[str] = []

class TaskCreate(TaskBase):
    project_id: int
    assignee_id: Optional[int] = None

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None
    assignee_id: Optional[int] = None
    due_date: Optional[datetime] = None
    estimated_hours: Optional[int] = None
    actual_hours: Optional[int] = None
    tags: Optional[List[str]] = None

class TaskResponse(TaskBase):
    id: int
    project_id: int
    status: TaskStatus
    assignee_id: Optional[int] = None
    creator_id: int
    actual_hours: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    # Relaciones
    project: ProjectSummary
    assignee: Optional[UserSummary] = None
    creator: UserSummary
    comment_count: Optional[int] = 0

    class Config:
        from_attributes = True

class TaskSummary(BaseModel):
    id: int
    title: str
    status: TaskStatus
    priority: TaskPriority
    assignee: Optional[UserSummary] = None
    due_date: Optional[datetime] = None

    class Config:
        from_attributes = True

class TaskBulkUpdate(BaseModel):
    task_ids: List[int]
    updates: TaskUpdate

# =====================
# COMMENT SCHEMAS
# =====================

class CommentBase(BaseModel):
    content: str

class CommentCreate(CommentBase):
    mentions: List[int] = []

class CommentUpdate(CommentBase):
    pass

class CommentResponse(CommentBase):
    id: int
    task_id: int
    user_id: int
    mentions: List[int] = []
    created_at: datetime
    updated_at: datetime
    user: UserSummary

    class Config:
        from_attributes = True

# =====================
# ACTIVITY LOG SCHEMAS
# =====================

class ActivityLogResponse(BaseModel):
    id: int
    action: str
    field_name: Optional[str] = None
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    created_at: datetime
    user: UserSummary

    class Config:
        from_attributes = True

# =====================
# NOTIFICATION SCHEMAS
# =====================

class NotificationResponse(BaseModel):
    id: int
    type: NotificationType
    title: str
    content: str
    related_task_id: Optional[int] = None
    read: bool
    created_at: datetime
    task: Optional[TaskSummary] = None

    class Config:
        from_attributes = True

class NotificationUpdate(BaseModel):
    read: bool = True

# =====================
# INVITATION SCHEMAS
# =====================

class TeamInvitationCreate(BaseModel):
    email: EmailStr
    team_id: int

class TeamInvitationResponse(BaseModel):
    id: int
    team_id: int
    email: str
    status: InvitationStatus
    expires_at: datetime
    created_at: datetime
    team: Optional[Dict[str, Any]] = None
    inviter: Optional[UserSummary] = None

    class Config:
        from_attributes = True

# =====================
# DASHBOARD SCHEMAS
# =====================

class TaskStats(BaseModel):
    todo: int = 0
    in_progress: int = 0
    review: int = 0
    done: int = 0

class PersonalDashboard(BaseModel):
    user: UserSummary
    my_tasks: TaskStats
    assigned_tasks_count: int
    overdue_tasks_count: int
    upcoming_deadlines: List[TaskSummary]
    recent_activity: List[ActivityLogResponse]

class TeamDashboard(BaseModel):
    team: TeamResponse
    team_tasks: TaskStats
    team_productivity: Dict[str, Any]
    active_members: int
    recent_tasks: List[TaskSummary]

# =====================
# FILTER SCHEMAS
# =====================

class TaskFilters(BaseModel):
    project_id: Optional[int] = None
    assignee_id: Optional[int] = None
    creator_id: Optional[int] = None
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None
    due_date_from: Optional[datetime] = None
    due_date_to: Optional[datetime] = None
    tags: Optional[List[str]] = None
    search: Optional[str] = None  # Búsqueda en título/descripción

class PaginationParams(BaseModel):
    page: int = 1
    limit: int = 20

    @validator('page')
    def validate_page(cls, v):
        if v < 1:
            raise ValueError('Page must be >= 1')
        return v

    @validator('limit')
    def validate_limit(cls, v):
        if v < 1 or v > 100:
            raise ValueError('Limit must be between 1 and 100')
        return v

class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    limit: int
    pages: int

# =====================
# WEBSOCKET SCHEMAS
# =====================

class WebSocketMessage(BaseModel):
    type: str  # notification, task_update, user_typing, etc.
    data: Dict[str, Any]
    timestamp: datetime = None

    def __init__(self, **data):
        if data.get('timestamp') is None:
            data['timestamp'] = datetime.utcnow()
        super().__init__(**data)

# =====================
# ERROR SCHEMAS
# =====================

class ErrorResponse(BaseModel):
    detail: str
    code: Optional[str] = None

class ValidationErrorResponse(BaseModel):
    detail: List[Dict[str, Any]]
    code: str = "validation_error"
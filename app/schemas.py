from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import Priority, Role, TaskStatus


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- users & auth ----------
class UserCreate(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=72)


class UserOut(ORM):
    id: int
    email: EmailStr
    name: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- projects ----------
class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None


class ProjectOut(ORM):
    id: int
    name: str
    description: str | None
    created_at: datetime


class MemberAdd(BaseModel):
    email: EmailStr
    role: Role = Role.member


class MemberOut(BaseModel):
    user: UserOut
    role: Role


# ---------- tasks ----------
class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    priority: Priority = Priority.medium
    due_date: date | None = None
    assignee_id: int | None = None


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: TaskStatus | None = None
    priority: Priority | None = None
    due_date: date | None = None
    assignee_id: int | None = None


class TaskOut(ORM):
    id: int
    project_id: int
    title: str
    description: str | None
    status: TaskStatus
    priority: Priority
    due_date: date | None
    assignee_id: int | None
    created_by_id: int
    created_at: datetime
    updated_at: datetime


class TaskPage(BaseModel):
    items: list[TaskOut]
    total: int
    limit: int
    offset: int


class ProjectStats(BaseModel):
    total: int
    by_status: dict[TaskStatus, int]
    overdue: int

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.deps import DB, CurrentUser, get_membership
from app.models import Membership, Priority, Role, Task, TaskStatus
from app.schemas import TaskCreate, TaskOut, TaskPage, TaskUpdate

router = APIRouter(prefix="/projects/{project_id}/tasks", tags=["tasks"])


def _check_assignee(db: Session, project_id: int, assignee_id: int | None) -> None:
    """Tasks can only be assigned to members of the same project."""
    if assignee_id is None:
        return
    is_member = db.scalar(
        select(Membership).where(Membership.project_id == project_id, Membership.user_id == assignee_id)
    )
    if not is_member:
        raise HTTPException(422, "Assignee must be a project member")


def _get_task(db: Session, project_id: int, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if task is None or task.project_id != project_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    return task


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(project_id: int, body: TaskCreate, db: DB, user: CurrentUser) -> Task:
    get_membership(db, project_id, user)
    _check_assignee(db, project_id, body.assignee_id)
    task = Task(project_id=project_id, created_by_id=user.id, **body.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.get("", response_model=TaskPage)
def list_tasks(
    project_id: int,
    db: DB,
    user: CurrentUser,
    status_: Annotated[TaskStatus | None, Query(alias="status")] = None,
    priority: Priority | None = None,
    assignee_id: int | None = None,
    q: Annotated[str | None, Query(max_length=100, description="Search in title and description")] = None,
    sort: Annotated[str, Query(pattern="^(created_at|due_date|priority)$")] = "created_at",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TaskPage:
    get_membership(db, project_id, user)

    filters = [Task.project_id == project_id]
    if status_ is not None:
        filters.append(Task.status == status_)
    if priority is not None:
        filters.append(Task.priority == priority)
    if assignee_id is not None:
        filters.append(Task.assignee_id == assignee_id)
    if q:
        pattern = f"%{q}%"
        filters.append(or_(Task.title.ilike(pattern), Task.description.ilike(pattern)))

    total = db.scalar(select(func.count()).select_from(Task).where(*filters))
    order = {
        "created_at": Task.created_at.desc(),
        "due_date": Task.due_date.asc().nulls_last(),
        # explicit ranking so "high" sorts first on every database, not alphabetically
        "priority": case({Priority.high: 0, Priority.medium: 1, Priority.low: 2}, value=Task.priority),
    }[sort]
    items = db.scalars(select(Task).where(*filters).order_by(order, Task.id).limit(limit).offset(offset))
    return TaskPage(items=list(items), total=total or 0, limit=limit, offset=offset)


@router.get("/{task_id}", response_model=TaskOut)
def get_task(project_id: int, task_id: int, db: DB, user: CurrentUser) -> Task:
    get_membership(db, project_id, user)
    return _get_task(db, project_id, task_id)


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(project_id: int, task_id: int, body: TaskUpdate, db: DB, user: CurrentUser) -> Task:
    get_membership(db, project_id, user)
    task = _get_task(db, project_id, task_id)
    changes = body.model_dump(exclude_unset=True)
    if "assignee_id" in changes:
        _check_assignee(db, project_id, changes["assignee_id"])
    for field, value in changes.items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(project_id: int, task_id: int, db: DB, user: CurrentUser) -> None:
    membership = get_membership(db, project_id, user)
    task = _get_task(db, project_id, task_id)
    if membership.role != Role.owner and task.created_by_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the task creator or a project owner can delete it")
    db.delete(task)
    db.commit()

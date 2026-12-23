from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app.deps import DB, CurrentUser, get_membership, require_owner
from app.models import Membership, Project, Role, Task, TaskStatus, User
from app.schemas import MemberAdd, MemberOut, ProjectCreate, ProjectOut, ProjectStats, ProjectUpdate

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(body: ProjectCreate, db: DB, user: CurrentUser) -> Project:
    project = Project(name=body.name, description=body.description)
    project.memberships.append(Membership(user_id=user.id, role=Role.owner))
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("", response_model=list[ProjectOut])
def list_projects(db: DB, user: CurrentUser) -> list[Project]:
    stmt = select(Project).join(Membership).where(Membership.user_id == user.id).order_by(Project.created_at.desc())
    return list(db.scalars(stmt))


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: DB, user: CurrentUser) -> Project:
    get_membership(db, project_id, user)
    return db.get(Project, project_id)


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(project_id: int, body: ProjectUpdate, db: DB, user: CurrentUser) -> Project:
    require_owner(get_membership(db, project_id, user))
    project = db.get(Project, project_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: DB, user: CurrentUser) -> None:
    require_owner(get_membership(db, project_id, user))
    db.delete(db.get(Project, project_id))
    db.commit()


# ---------- members ----------
@router.get("/{project_id}/members", response_model=list[MemberOut])
def list_members(project_id: int, db: DB, user: CurrentUser) -> list[MemberOut]:
    get_membership(db, project_id, user)
    rows = db.scalars(select(Membership).where(Membership.project_id == project_id))
    return [MemberOut(user=m.user, role=m.role) for m in rows]


@router.post("/{project_id}/members", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def add_member(project_id: int, body: MemberAdd, db: DB, user: CurrentUser) -> MemberOut:
    require_owner(get_membership(db, project_id, user))
    new_user = db.scalar(select(User).where(User.email == body.email.lower()))
    if new_user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No user with that email")
    exists = db.scalar(select(Membership).where(Membership.project_id == project_id, Membership.user_id == new_user.id))
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, "User is already a member")
    membership = Membership(project_id=project_id, user_id=new_user.id, role=body.role)
    db.add(membership)
    db.commit()
    return MemberOut(user=new_user, role=membership.role)


@router.delete("/{project_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(project_id: int, user_id: int, db: DB, user: CurrentUser) -> None:
    require_owner(get_membership(db, project_id, user))
    membership = db.scalar(select(Membership).where(Membership.project_id == project_id, Membership.user_id == user_id))
    if membership is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found")
    if membership.role == Role.owner:
        owners = db.scalar(
            select(func.count()).where(Membership.project_id == project_id, Membership.role == Role.owner)
        )
        if owners == 1:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "A project must keep at least one owner")
    db.delete(membership)
    db.commit()


# ---------- stats ----------
@router.get("/{project_id}/stats", response_model=ProjectStats)
def project_stats(project_id: int, db: DB, user: CurrentUser) -> ProjectStats:
    get_membership(db, project_id, user)
    counts = dict(
        db.execute(select(Task.status, func.count()).where(Task.project_id == project_id).group_by(Task.status)).all()
    )
    by_status = {s: counts.get(s, 0) for s in TaskStatus}
    overdue = db.scalar(
        select(func.count()).where(
            Task.project_id == project_id,
            Task.status != TaskStatus.done,
            Task.due_date < datetime.now(UTC).date(),
        )
    )
    return ProjectStats(total=sum(by_status.values()), by_status=by_status, overdue=overdue or 0)

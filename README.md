# TaskBoard API

A REST API for team task tracking: users sign up, create projects, invite teammates, and manage tasks with
statuses, priorities, due dates and assignees. Built with FastAPI, PostgreSQL and SQLAlchemy, with JWT
authentication, role-based access control, database migrations, automated tests, Docker and CI.

Interactive API docs (Swagger UI) are served at `/docs` once the app is running.

## Features

- **Auth:** registration and login with bcrypt-hashed passwords and JWT bearer tokens.
- **Role-based access:** each project member is an `owner` or a `member`. Only owners can rename or delete a
  project and manage members; a project always keeps at least one owner. Non-members get `404`, so the API
  doesn't reveal which projects exist.
- **Tasks:** create, update, delete, with status (`todo` / `in_progress` / `done`), priority, due date and an
  assignee who must belong to the project. Only the task's creator or a project owner can delete it.
- **Querying:** filter by status, priority and assignee; text search across title and description; sort by
  creation date, due date or priority; limit/offset pagination with a total count.
- **Project stats:** task counts by status plus overdue tasks, computed with SQL aggregation.
- **Validation and errors:** request bodies validated with Pydantic, with consistent HTTP status codes
  (`401`, `403`, `404`, `409`, `422`).
- **Operations:** request logging with response times, a `/health` endpoint that checks the database,
  Alembic migrations, a Dockerfile, Docker Compose, and GitHub Actions CI.

## Tech stack

Python 3.12, FastAPI, SQLAlchemy 2.0, PostgreSQL, Alembic, Pydantic, PyJWT, bcrypt, pytest, Ruff, Docker,
GitHub Actions.

## Project structure

```
app/
  main.py            app setup, middleware, routers, health check
  core/config.py     settings from environment variables
  core/security.py   password hashing and JWT helpers
  db.py              engine, session and per-request session dependency
  models.py          SQLAlchemy models: User, Project, Membership, Task
  schemas.py         Pydantic request/response models
  deps.py            auth and permission dependencies
  routers/           auth, projects, tasks endpoints
alembic/             database migrations
tests/               API tests (pytest)
```

## API overview

| Method | Path | Description |
|---|---|---|
| POST | `/auth/register` | Create an account |
| POST | `/auth/login` | Get a JWT (form fields `username` = email, `password`) |
| GET | `/users/me` | Current user |
| GET, POST | `/projects` | List my projects / create one (creator becomes owner) |
| GET, PATCH, DELETE | `/projects/{id}` | Read / update (owner) / delete (owner) |
| GET, POST | `/projects/{id}/members` | List members / add by email (owner) |
| DELETE | `/projects/{id}/members/{user_id}` | Remove a member (owner) |
| GET | `/projects/{id}/stats` | Counts by status and overdue tasks |
| GET, POST | `/projects/{id}/tasks` | List with filters, search, sort, pagination / create |
| GET, PATCH, DELETE | `/projects/{id}/tasks/{task_id}` | Read / update / delete |
| GET | `/health` | Liveness and database check |

Example: `GET /projects/1/tasks?status=todo&priority=high&q=login&sort=due_date&limit=10&offset=0`

## Running locally

### With Docker (PostgreSQL included)

```bash
docker compose up --build
```

The API is at http://localhost:8000 and the docs at http://localhost:8000/docs. Migrations run automatically
on startup.

### Without Docker (SQLite)

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env               # Windows: copy .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

## Tests and linting

```bash
pytest                 # in-memory SQLite
ruff check . && ruff format --check .
```

To run the tests against PostgreSQL, as CI does:

```bash
TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/taskboard_test pytest
```

## CI

On every push and pull request, GitHub Actions:

1. lints and checks formatting with Ruff,
2. starts a PostgreSQL service, applies all migrations, checks that they match the models, and rolls them back,
3. runs the test suite against PostgreSQL,
4. builds the Docker image.

## Deployment

The Docker image runs migrations and then starts Uvicorn on `$PORT`, so it works on most container hosts.
Set these environment variables:

- `DATABASE_URL` - a PostgreSQL URL in the form `postgresql+psycopg://user:password@host:5432/dbname`
- `JWT_SECRET` - a long random string (`openssl rand -hex 32`)

## Design decisions

- **Membership table instead of an owner column.** Projects can have several owners and members, and
  permissions are checked in one place (`app/deps.py`).
- **404 for non-members.** Returning 403 would confirm that a project id exists.
- **Assignees must be members.** Checked in the API so a task can't be assigned to a stranger.
- **Explicit priority ordering.** Sorting uses a `CASE` expression so `high > medium > low` on every database
  rather than alphabetical order.
- **Migrations are tested.** CI checks that migrations apply, match the models and roll back cleanly.

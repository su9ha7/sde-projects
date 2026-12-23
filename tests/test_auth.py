from tests.conftest import register_and_login


def test_register_returns_user_without_password(client):
    res = client.post("/auth/register", json={"email": "A@Example.com", "name": "A", "password": "password123"})
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == "a@example.com"
    assert "password" not in body and "hashed_password" not in body


def test_duplicate_email_rejected(client):
    payload = {"email": "a@example.com", "name": "A", "password": "password123"}
    client.post("/auth/register", json=payload)
    assert client.post("/auth/register", json=payload).status_code == 409


def test_short_password_and_bad_email_rejected(client):
    short = {"email": "a@x.com", "name": "A", "password": "short"}
    bad_email = {"email": "nope", "name": "A", "password": "password123"}
    assert client.post("/auth/register", json=short).status_code == 422
    assert client.post("/auth/register", json=bad_email).status_code == 422


def test_login_wrong_password(client):
    client.post("/auth/register", json={"email": "a@example.com", "name": "A", "password": "password123"})
    res = client.post("/auth/login", data={"username": "a@example.com", "password": "wrongpass1"})
    assert res.status_code == 401


def test_me_requires_valid_token(client):
    assert client.get("/users/me").status_code == 401
    assert client.get("/users/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
    headers = register_and_login(client)
    assert client.get("/users/me", headers=headers).json()["name"] == "Alice"


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}

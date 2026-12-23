def test_creator_becomes_owner_and_sees_project(client, alice, project):
    projects = client.get("/projects", headers=alice).json()
    assert [p["name"] for p in projects] == ["Launch"]
    members = client.get(f"/projects/{project['id']}/members", headers=alice).json()
    assert members[0]["role"] == "owner"


def test_non_member_gets_404_not_403(client, bob, project):
    # 404 hides whether the project exists at all.
    assert client.get(f"/projects/{project['id']}", headers=bob).status_code == 404
    assert client.get("/projects", headers=bob).json() == []


def test_owner_adds_member_who_can_then_read(client, alice, bob, project):
    pid = project["id"]
    res = client.post(f"/projects/{pid}/members", json={"email": "bob@example.com"}, headers=alice)
    assert res.status_code == 201 and res.json()["role"] == "member"
    assert client.get(f"/projects/{pid}", headers=bob).status_code == 200
    # adding twice conflicts
    assert client.post(f"/projects/{pid}/members", json={"email": "bob@example.com"}, headers=alice).status_code == 409


def test_member_cannot_do_owner_actions(client, alice, bob, project):
    pid = project["id"]
    client.post(f"/projects/{pid}/members", json={"email": "bob@example.com"}, headers=alice)
    assert client.patch(f"/projects/{pid}", json={"name": "Hijack"}, headers=bob).status_code == 403
    assert client.delete(f"/projects/{pid}", headers=bob).status_code == 403
    assert client.post(f"/projects/{pid}/members", json={"email": "alice@example.com"}, headers=bob).status_code == 403


def test_cannot_remove_last_owner(client, alice, project):
    pid = project["id"]
    me = client.get("/users/me", headers=alice).json()
    assert client.delete(f"/projects/{pid}/members/{me['id']}", headers=alice).status_code == 400


def test_owner_updates_and_deletes_project(client, alice, project):
    pid = project["id"]
    assert client.patch(f"/projects/{pid}", json={"name": "Renamed"}, headers=alice).json()["name"] == "Renamed"
    assert client.delete(f"/projects/{pid}", headers=alice).status_code == 204
    assert client.get(f"/projects/{pid}", headers=alice).status_code == 404

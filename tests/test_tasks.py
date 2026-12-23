from datetime import UTC, datetime, timedelta


def _url(project):
    return f"/projects/{project['id']}/tasks"


def test_create_and_get_task(client, alice, project):
    res = client.post(_url(project), json={"title": "Write README", "priority": "high"}, headers=alice)
    assert res.status_code == 201
    task = res.json()
    assert task["status"] == "todo" and task["priority"] == "high"
    assert client.get(f"{_url(project)}/{task['id']}", headers=alice).json()["title"] == "Write README"


def test_validation_errors(client, alice, project):
    assert client.post(_url(project), json={"title": ""}, headers=alice).status_code == 422
    assert client.post(_url(project), json={"title": "x", "priority": "urgent"}, headers=alice).status_code == 422


def test_assignee_must_be_member(client, alice, bob, project):
    bob_id = client.get("/users/me", headers=bob).json()["id"]
    res = client.post(_url(project), json={"title": "x", "assignee_id": bob_id}, headers=alice)
    assert res.status_code == 422
    client.post(f"/projects/{project['id']}/members", json={"email": "bob@example.com"}, headers=alice)
    res = client.post(_url(project), json={"title": "x", "assignee_id": bob_id}, headers=alice)
    assert res.status_code == 201


def test_update_status(client, alice, project):
    task = client.post(_url(project), json={"title": "x"}, headers=alice).json()
    res = client.patch(f"{_url(project)}/{task['id']}", json={"status": "in_progress"}, headers=alice)
    assert res.json()["status"] == "in_progress"


def test_filter_search_and_pagination(client, alice, project):
    for i in range(25):
        priority = "high" if i % 5 == 0 else "low"
        client.post(_url(project), json={"title": f"Task {i}", "priority": priority}, headers=alice)
    client.post(_url(project), json={"title": "Fix login bug", "description": "500 on bad token"}, headers=alice)

    page = client.get(_url(project), params={"limit": 10, "offset": 20}, headers=alice).json()
    assert page["total"] == 26 and len(page["items"]) == 6

    high = client.get(_url(project), params={"priority": "high"}, headers=alice).json()
    assert high["total"] == 5

    found = client.get(_url(project), params={"q": "bad token"}, headers=alice).json()
    assert [t["title"] for t in found["items"]] == ["Fix login bug"]

    assert client.get(_url(project), params={"limit": 500}, headers=alice).status_code == 422


def test_task_ids_are_scoped_to_their_project(client, alice, project):
    other = client.post("/projects", json={"name": "Other"}, headers=alice).json()
    task = client.post(_url(project), json={"title": "x"}, headers=alice).json()
    assert client.get(f"/projects/{other['id']}/tasks/{task['id']}", headers=alice).status_code == 404


def test_only_creator_or_owner_can_delete(client, alice, bob, project):
    client.post(f"/projects/{project['id']}/members", json={"email": "bob@example.com"}, headers=alice)
    alices_task = client.post(_url(project), json={"title": "a"}, headers=alice).json()
    bobs_task = client.post(_url(project), json={"title": "b"}, headers=bob).json()
    assert client.delete(f"{_url(project)}/{alices_task['id']}", headers=bob).status_code == 403
    assert client.delete(f"{_url(project)}/{bobs_task['id']}", headers=bob).status_code == 204
    assert client.delete(f"{_url(project)}/{alices_task['id']}", headers=alice).status_code == 204


def test_stats_counts_status_and_overdue(client, alice, project):
    yesterday = (datetime.now(UTC).date() - timedelta(days=1)).isoformat()
    client.post(_url(project), json={"title": "late", "due_date": yesterday}, headers=alice)
    done = client.post(_url(project), json={"title": "done late", "due_date": yesterday}, headers=alice).json()
    client.patch(f"{_url(project)}/{done['id']}", json={"status": "done"}, headers=alice)
    stats = client.get(f"/projects/{project['id']}/stats", headers=alice).json()
    assert stats["total"] == 2
    assert stats["by_status"] == {"todo": 1, "in_progress": 0, "done": 1}
    assert stats["overdue"] == 1


def test_sort_by_priority_puts_high_first(client, alice, project):
    for p in ["low", "high", "medium"]:
        client.post(_url(project), json={"title": p, "priority": p}, headers=alice)
    items = client.get(_url(project), params={"sort": "priority"}, headers=alice).json()["items"]
    assert [t["priority"] for t in items] == ["high", "medium", "low"]

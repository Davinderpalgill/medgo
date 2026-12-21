from rest_framework.test import APIClient

from accounts.models import User


def test_login_returns_tokens_and_user(world):
    User.objects.filter(pk=world["ic"].pk).update(email="Ic@Hospital.org")
    res = APIClient().post("/api/auth/login/", {"email": "ic@hospital.org", "password": "pw-12345-x"})
    assert res.status_code == 200
    assert {"access", "refresh"} <= res.data.keys()
    assert res.data["user"]["role"] == "manager" and res.data["user"]["place"]["name"] == "Pharmacy"


def test_requires_authentication(db):
    assert APIClient().get("/api/tasks/").status_code == 401


def test_only_managers_and_place_admins_create_tasks(world, api):
    body = {"title": "x", "assigned_to": world["h1"].id}
    assert api(world["h1"]).post("/api/tasks/", body, format="json").status_code == 403
    assert api(world["admin"]).post("/api/tasks/", body, format="json").status_code == 403
    assert api(world["ic"]).post("/api/tasks/", body, format="json").status_code == 201
    assert api(world["pa"]).post("/api/tasks/", body, format="json").status_code == 201


def test_cannot_assign_staff_outside_your_team(world, api):
    ic = api(world["ic"])
    for outsider in ("h3", "h_lab"):  # another manager's staff, another place's staff
        res = ic.post("/api/tasks/", {"title": "x", "assigned_to": world[outsider].id}, format="json")
        assert res.status_code == 400 and "assigned_to" in res.data
    # the place admin may hand work to any of their managers' staff, and the task goes to that manager
    res = api(world["pa"]).post("/api/tasks/", {"title": "x", "assigned_to": world["h3"].id}, format="json")
    assert res.status_code == 201 and res.data["manager"]["id"] == world["m2"].id
    assert api(world["pa"]).post("/api/tasks/", {"title": "x", "assigned_to": world["h_lab"].id}, format="json").status_code == 400


def test_task_visibility_by_role(world, api, task):
    ids = lambda user: [t["id"] for t in api(user).get("/api/tasks/").data["results"]]  # noqa: E731
    for seen in ("admin", "pa", "ic", "h1"):
        assert ids(world[seen]) == [task["id"]], seen
    for blind in ("m2", "h2", "h3", "pa_lab", "ic_lab", "h_lab"):
        assert ids(world[blind]) == [], blind
        assert api(world[blind]).get(f"/api/tasks/{task['id']}/").status_code == 404
    assert task["manager"]["id"] == world["ic"].id and task["place_name"] == "Pharmacy"


def test_user_lists_are_limited_to_your_own_branch(world, api):
    names = lambda user: {u["username"] for u in api(user).get("/api/users/").data["results"]}  # noqa: E731
    assert names(world["ic"]) == {"h1", "h2"}
    assert names(world["m2"]) == {"h3"}
    assert names(world["pa"]) == {"ic", "m2", "h1", "h2", "h3"}
    assert names(world["pa_lab"]) == {"ic_lab", "h_lab"}
    assert {"pa", "pa_lab", "ic", "h_lab", "admin"} <= names(world["admin"])
    assert names(world["h1"]) == set()
    assert api(world["h1"]).post("/api/users/", {}, format="json").status_code == 403


def test_admin_creating_floor_staff_needs_a_manager(world, api):
    res = api(world["admin"]).post(
        "/api/users/",
        {"email": "new@hospital.org", "password": "str0ng-pass-99", "role": "helper", "staff_role": 1},
        format="json",
    )
    assert res.status_code == 400 and "parent" in res.data

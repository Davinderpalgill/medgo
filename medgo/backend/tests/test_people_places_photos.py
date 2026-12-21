from datetime import timedelta
from io import BytesIO

import pytest
from django.test import Client
from rest_framework.test import APIClient
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image

from accounts.models import StaffRole, User
from chat.models import Message
from tasks.models import Location, Task


@pytest.fixture
def roles(db):
    return {r.name: r for r in StaffRole.objects.all()}  # Helper, Courier, Wardboy come from a migration


@pytest.fixture
def places(world):
    return {
        "pharmacy": world["pharm"],
        "ward4": Location.objects.create(name="Ward 4"),
        "icu": Location.objects.create(name="ICU"),
        "lab": world["lab"],
    }


def jpeg(name="shot.jpg"):
    buf = BytesIO()
    Image.new("RGB", (20, 20), "teal").save(buf, "JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


def send_photo(api, user, task_id, **extra):
    return api(user).post(f"/api/tasks/{task_id}/messages/", {"kind": "photo", "file": jpeg(), **extra}, format="multipart")


@pytest.fixture
def trip(world, api, places):
    """Accepted task (not started yet): Pharmacy -> Ward 4."""
    res = api(world["ic"]).post("/api/tasks/", {
        "title": "Deliver insulin", "assigned_to": world["h1"].id,
        "pickup": places["pharmacy"].id, "dropoff": places["ward4"].id,
    }, format="json")
    assert res.status_code == 201, res.data
    tid = res.data["id"]
    api(world["h1"]).post(f"/api/tasks/{tid}/accept/")
    return tid


# ---------------------------------------------------------------- start / end photos

def test_helper_sends_start_and_end_photos_with_server_timestamps(world, api, trip):
    start = send_photo(api, world["h1"], trip, tag="start")
    assert start.status_code == 201 and start.data["tag"] == "start"
    assert start.data["created_at"]  # set by the server, not supplied by the phone
    assert api(world["ic"]).get(f"/api/tasks/{trip}/").data["status"] == "in_progress"  # the photo started it
    assert send_photo(api, world["h1"], trip, tag="end").status_code == 201

    task = api(world["ic"]).get(f"/api/tasks/{trip}/").data
    assert task["status"] == "completed" and task["completed_at"]  # and the End photo finished it
    assert task["start_photo"]["file_url"].startswith("/api/media/") and task["end_photo"]["file_url"].startswith("/api/media/")
    assert Client().get(task["start_photo"]["file_url"]).status_code == 200  # <img> tags carry no login
    assert task["start_photo"]["created_at"] <= task["end_photo"]["created_at"]


def test_untagged_photo_is_allowed_and_not_a_milestone(world, api, trip):
    res = send_photo(api, world["h1"], trip)
    assert res.status_code == 201 and res.data["tag"] == ""
    task = api(world["ic"]).get(f"/api/tasks/{trip}/").data
    assert task["start_photo"] is None and task["end_photo"] is None


def test_only_the_assigned_helper_can_tag_photos(world, api, trip):
    assert send_photo(api, world["ic"], trip, tag="start").status_code == 403
    assert send_photo(api, world["ic"], trip).status_code == 201  # plain photo is fine


def test_tag_is_only_for_photos(world, api, trip):
    res = api(world["h1"]).post(
        f"/api/tasks/{trip}/messages/", {"kind": "text", "body": "hi", "tag": "start"}, format="json"
    )
    assert res.status_code == 400 and "tag" in res.data


def test_tagging_needs_an_accepted_task(world, api, task):
    # freshly assigned, not yet accepted
    assert send_photo(api, world["h1"], task["id"], tag="start").status_code == 400
    api(world["h1"]).post(f"/api/tasks/{task['id']}/accept/")
    assert send_photo(api, world["h1"], task["id"], tag="start").status_code == 201


def test_a_task_starts_once_and_cannot_end_before_it_starts(world, api, trip):
    assert send_photo(api, world["h1"], trip, tag="end").status_code == 400  # not started yet
    assert send_photo(api, world["h1"], trip, tag="start").status_code == 201
    again = send_photo(api, world["h1"], trip, tag="start")
    assert again.status_code == 400 and "already been started" in again.data["detail"]
    assert Message.objects.filter(task_id=trip, tag="start").count() == 1  # the refused photo was not kept
    assert send_photo(api, world["h1"], trip, tag="end").status_code == 201
    done = send_photo(api, world["h1"], trip, tag="end")
    assert done.status_code == 400 and "completed" in done.data["detail"]


def test_photos_are_the_only_way_to_start_and_finish(world, api, trip):
    h1 = api(world["h1"])
    assert h1.post(f"/api/tasks/{trip}/start/").status_code == 404
    assert h1.post(f"/api/tasks/{trip}/complete/").status_code == 404
    send_photo(api, world["h1"], trip)  # an untagged photo changes nothing
    assert Task.objects.get(pk=trip).status == "accepted"
    send_photo(api, world["h1"], trip, tag="start")
    send_photo(api, world["h1"], trip)
    assert Task.objects.get(pk=trip).status == "in_progress"


def test_start_and_end_photos_notify_the_assigner_once_each(world, api, trip):
    from notifications.models import Notification

    send_photo(api, world["h1"], trip, tag="start")
    send_photo(api, world["h1"], trip, tag="end")
    kinds = list(Notification.objects.filter(recipient=world["ic"]).order_by("id").values_list("type", flat=True))
    assert kinds == ["accepted", "started", "completed"]  # no extra "sent a photo" alerts


def test_task_list_carries_the_photos_without_extra_queries_per_task(world, api, trip, django_assert_max_num_queries):
    send_photo(api, world["h1"], trip, tag="start")
    with django_assert_max_num_queries(12):
        res = api(world["ic"]).get("/api/tasks/")
    assert res.data["results"][0]["start_photo"]["file_url"]


def test_analytics_trip_time_comes_from_the_photos(world, api, trip):
    s = send_photo(api, world["h1"], trip, tag="start").data["id"]
    send_photo(api, world["h1"], trip, tag="end")
    Message.objects.filter(pk=s).update(created_at=timezone.now() - timedelta(minutes=12))
    data = api(world["ic"]).get("/api/analytics/summary/").data
    assert 700 <= data["totals"]["avg_travel_seconds"] <= 740
    row = next(h for h in data["helpers"] if h["id"] == world["h1"].id)
    assert 700 <= row["avg_travel_seconds"] <= 740


# ---------------------------------------------------------------- staff roles

def test_only_admin_manages_staff_roles(world, api, roles):
    assert {"Helper", "Courier", "Wardboy"} <= {r["name"] for r in api(world["ic"]).get("/api/staff-roles/").data["results"]}
    assert api(world["ic"]).post("/api/staff-roles/", {"name": "Porter"}, format="json").status_code == 403
    assert api(world["h1"]).post("/api/staff-roles/", {"name": "Porter"}, format="json").status_code == 403
    assert api(world["admin"]).post("/api/staff-roles/", {"name": "Porter"}, format="json").status_code == 201


def test_a_role_in_use_cannot_be_deleted(world, api, roles):
    User.objects.filter(pk=world["h1"].pk).update(staff_role=roles["Courier"])
    res = api(world["admin"]).delete(f"/api/staff-roles/{roles['Courier'].id}/")
    assert res.status_code == 400 and "still given" in res.data["detail"]
    assert api(world["admin"]).delete(f"/api/staff-roles/{roles['Wardboy'].id}/").status_code == 204


# ---------------------------------------------------------------- people

def new_person(**over):
    return {"email": "kofi@hospital.org", "first_name": "Kofi", "password": "str0ng-pass-99", **over}


def test_a_staff_person_must_have_a_role(world, api):
    res = api(world["ic"]).post("/api/users/", new_person(), format="json")
    assert res.status_code == 400 and "staff_role" in res.data


def test_manager_adds_a_person_using_a_predefined_role(world, api, roles):
    res = api(world["ic"]).post("/api/users/", new_person(staff_role=roles["Wardboy"].id), format="json")
    assert res.status_code == 201, res.data
    assert (res.data["role"], res.data["staff_role_name"], res.data["parent"], res.data["place"]["name"]) == (
        "helper", "Wardboy", world["ic"].id, "Pharmacy",
    )
    # and can then give them a task
    task = api(world["ic"]).post("/api/tasks/", {"title": "x", "assigned_to": res.data["id"]}, format="json")
    assert task.status_code == 201


def test_manager_cannot_choose_role_or_boss(world, api, roles):
    res = api(world["ic"]).post("/api/users/", new_person(
        staff_role=roles["Helper"].id, role="admin", parent=world["m2"].id,
    ), format="json")
    assert res.status_code == 201
    assert (res.data["role"], res.data["parent"]) == ("helper", world["ic"].id)


def test_helpers_cannot_add_people(world, api, roles):
    assert api(world["h1"]).post("/api/users/", new_person(staff_role=roles["Helper"].id), format="json").status_code == 403


def test_manager_edits_and_removes_only_their_own_staff(world, api, roles):
    ic = api(world["ic"])
    assert ic.patch(f"/api/users/{world['h1'].id}/", {"staff_role": roles["Courier"].id}, format="json").status_code == 200
    assert ic.patch(f"/api/users/{world['h_lab'].id}/", {"phone": "1"}, format="json").status_code == 404
    assert ic.delete(f"/api/users/{world['h_lab'].id}/").status_code == 404

    assert ic.delete(f"/api/users/{world['h2'].id}/").status_code == 204
    world["h2"].refresh_from_db()
    assert world["h2"].is_active is False  # deactivated, history kept
    assert {u["username"] for u in ic.get("/api/users/").data["results"]} == {"h1"}


def test_admin_can_filter_people_by_role(world, api, roles):
    User.objects.filter(pk=world["h1"].pk).update(staff_role=roles["Courier"])
    res = api(world["admin"]).get(f"/api/users/?staff_role={roles['Courier'].id}")
    assert [u["username"] for u in res.data["results"]] == ["h1"]


def test_dashboards_filter_by_staff_role(world, api, roles, trip):
    User.objects.filter(pk=world["h1"].pk).update(staff_role=roles["Courier"])
    mine = api(world["admin"]).get(f"/api/analytics/summary/?staff_role={roles['Courier'].id}").data
    assert mine["totals"]["assigned"] == 1 and [h["id"] for h in mine["helpers"]] == [world["h1"].id]
    assert mine["helpers"][0]["staff_role"] == "Courier"
    other = api(world["admin"]).get(f"/api/analytics/summary/?staff_role={roles['Wardboy'].id}").data
    assert other["totals"]["assigned"] == 0
    ic_view = api(world["ic"]).get(f"/api/analytics/summary/?staff_role={roles['Wardboy'].id}").data
    assert ic_view["totals"]["assigned"] == 0


def test_dashboards_search_a_person_by_name(world, api, trip):
    User.objects.filter(pk=world["h1"].pk).update(first_name="Zelda", last_name="Quill")
    admin = api(world["admin"])
    hit = admin.get("/api/analytics/summary/?search=zel qui").data
    assert hit["totals"]["assigned"] == 1 and [h["id"] for h in hit["helpers"]] == [world["h1"].id]
    miss = admin.get("/api/analytics/summary/?search=nobody-here").data
    assert miss["totals"]["assigned"] == 0 and miss["helpers"] == []
    assert api(world["ic"]).get("/api/analytics/summary/?search=QUILL").data["totals"]["assigned"] == 1


# ---------------------------------------------------------------- places and their place admins

def test_helpers_see_place_names_only(world, api, places):
    res = api(world["h1"]).get("/api/locations/").data["results"]
    assert all(set(p) == {"id", "name"} for p in res)


def test_only_an_admin_adds_edits_or_removes_places(world, api, places):
    ic = api(world["ic"])
    assert ic.post("/api/locations/", {"name": "Store"}, format="json").status_code == 403
    assert ic.patch(f"/api/locations/{places['pharmacy'].id}/", {"name": "x"}, format="json").status_code == 403
    assert ic.delete(f"/api/locations/{places['pharmacy'].id}/").status_code == 403
    assert api(world["h1"]).post("/api/locations/", {"name": "Store"}, format="json").status_code == 403
    made = api(world["admin"]).post("/api/locations/", {"name": "Store"}, format="json")
    assert made.status_code == 201


def test_tasks_can_be_filtered_by_place(world, api, places, trip):
    other = api(world["ic"]).post("/api/tasks/", {"title": "elsewhere", "assigned_to": world["h1"].id}, format="json").data["id"]
    ids = lambda q: [t["id"] for t in api(world["ic"]).get(f"/api/tasks/?place={q}").data["results"]]  # noqa: E731
    assert ids(places["ward4"].id) == [trip] and ids(places["pharmacy"].id) == [trip]
    assert other not in ids(places["icu"].id) and ids(places["icu"].id) == []


def test_removing_a_place_hides_it_but_keeps_task_history(world, api, places, trip):
    assert api(world["admin"]).delete(f"/api/locations/{places['pharmacy'].id}/").status_code == 204
    names = {p["name"] for p in api(world["ic"]).get("/api/locations/").data["results"]}
    assert "Pharmacy" not in names
    assert Task.objects.get(pk=trip).pickup_id == places["pharmacy"].id


# ---------------------------------------------------------------- email sign-in and first-time password

def test_new_person_gets_a_setup_link_and_chooses_their_own_password(world, api, roles, mailoutbox):
    res = api(world["ic"]).post("/api/users/", {
        "email": "Kofi@Hospital.org", "first_name": "Kofi", "staff_role": roles["Helper"].id,
    }, format="json")
    assert res.status_code == 201, res.data
    assert res.data["email"] == "kofi@hospital.org" and res.data["has_password"] is False
    code = res.data["setup_code"]
    assert code in res.data["setup_link"] and len(mailoutbox) == 1 and code in mailoutbox[0].body

    login = lambda pw: APIClient().post("/api/auth/login/", {"email": "kofi@hospital.org", "password": pw}, format="json")  # noqa: E731
    first = login("anything")
    assert first.status_code == 400 and first.data["code"] == "password_not_set"

    setup = lambda **o: APIClient().post("/api/auth/set-password/", {  # noqa: E731
        "email": "KOFI@hospital.org", "code": code, "password": "my-own-pass-42", **o}, format="json")
    assert setup(code="wrong").status_code == 400
    assert setup(password="123").status_code == 400  # fails the password rules
    done = setup()
    assert done.status_code == 200 and done.data["user"]["role"] == "helper" and "access" in done.data
    assert login("my-own-pass-42").status_code == 200
    assert setup().status_code == 400  # a setup link works only once


def test_email_must_be_unique_ignoring_case(world, api, roles):
    ok = api(world["ic"]).post("/api/users/", new_person(staff_role=roles["Helper"].id), format="json")
    assert ok.status_code == 201
    dup = api(world["ic"]).post("/api/users/", new_person(email="KOFI@hospital.org", staff_role=roles["Helper"].id), format="json")
    assert dup.status_code == 400 and "email" in dup.data


def test_wrong_password_and_inactive_users_cannot_sign_in(world):
    User.objects.filter(pk=world["h1"].pk).update(email="h1@hospital.org")
    client = APIClient()
    assert client.post("/api/auth/login/", {"email": "h1@hospital.org", "password": "nope"}).status_code == 401
    User.objects.filter(pk=world["h1"].pk).update(is_active=False)
    assert client.post("/api/auth/login/", {"email": "h1@hospital.org", "password": "pw-12345-x"}).status_code == 401


def test_manager_can_get_a_fresh_setup_link_for_their_staff_only(world, api):
    ok = api(world["ic"]).post(f"/api/users/{world['h1'].id}/invite/")
    assert ok.status_code == 200 and "setup_link" in ok.data
    assert api(world["ic"]).post(f"/api/users/{world['h_lab'].id}/invite/").status_code == 404
    assert api(world["h1"]).post(f"/api/users/{world['h2'].id}/invite/").status_code == 403

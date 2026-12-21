"""The org chart: admin > place admin (one per place) > managers > floor staff.

Each level sees its own branch and nothing beside it (see accounts/hierarchy.py).
"""
import pytest

from accounts.models import StaffRole, User
from notifications.models import Notification
from tasks import services
from tasks.models import Location, Task


@pytest.fixture
def helper_role(db):
    return StaffRole.objects.get(name="Helper")


def post_user(api, actor, **body):
    return api(actor).post("/api/users/", {"email": f"{body.pop('n', 'p')}@hospital.org", "first_name": "P", **body}, format="json")


# ---------------------------------------------------------------- creating people

def test_admin_creates_a_place_admin_for_a_place_without_one(world, api):
    ward = Location.objects.create(name="Ward 4")
    res = post_user(api, world["admin"], role="place_admin", place_id=ward.id)
    assert res.status_code == 201, res.data
    assert res.data["place"] == {"id": ward.id, "name": "Ward 4"} and res.data["parent"] is None
    ward.refresh_from_db()
    assert ward.admin_id == res.data["id"]


def test_a_place_has_exactly_one_place_admin(world, api):
    res = post_user(api, world["admin"], role="place_admin", place_id=world["pharm"].id)  # Pharmacy has pa
    assert res.status_code == 400 and "already has a place admin" in res.data["place_id"][0]
    assert post_user(api, world["admin"], role="place_admin").status_code == 400  # needs a place


def test_a_place_admin_runs_one_place_only(world, api):
    ward = Location.objects.create(name="Ward 4")
    res = api(world["admin"]).patch(f"/api/locations/{ward.id}/", {"admin": world["pa"].id}, format="json")
    assert res.status_code == 400 and "already runs Pharmacy" in res.data["admin"][0]
    free = Location.objects.create(name="Store")
    res = api(world["admin"]).patch(f"/api/locations/{free.id}/", {"admin": None}, format="json")
    assert res.status_code == 200


def test_admin_sets_a_places_admin_from_the_place_page(world, api, helper_role):
    spare = User.objects.create_user("spare", password="x", role="place_admin")
    ward = Location.objects.create(name="Ward 4")
    res = api(world["admin"]).patch(f"/api/locations/{ward.id}/", {"admin": spare.id}, format="json")
    assert res.status_code == 200 and res.data["admin_name"] == "spare"
    assert api(spare).get("/api/locations/?mine=1").data["results"][0]["name"] == "Ward 4"


def test_place_admin_adds_managers_and_staff_under_their_managers(world, api, helper_role):
    pa = world["pa"]
    boss = post_user(api, pa, n="mgr", role="manager", parent=world["pa_lab"].id)  # parent is forced to themselves
    assert boss.status_code == 201 and boss.data["parent"] == pa.id and boss.data["place"]["name"] == "Pharmacy"
    staff = post_user(api, pa, n="st", role="helper", parent=world["m2"].id, staff_role=helper_role.id)
    assert staff.status_code == 201 and staff.data["parent"] == world["m2"].id
    assert post_user(api, pa, n="st2", role="helper", staff_role=helper_role.id).status_code == 400  # needs a manager
    assert post_user(api, pa, n="x", role="helper", parent=world["ic_lab"].id, staff_role=helper_role.id).status_code == 403
    assert post_user(api, pa, n="y", role="place_admin").status_code == 400  # only the admin makes those
    assert post_user(api, pa, n="z", role="admin").status_code == 400


def test_managers_only_add_staff_to_their_own_team(world, api, helper_role):
    res = post_user(api, world["ic"], n="mine", role="manager", parent=world["pa"].id, staff_role=helper_role.id)
    assert res.status_code == 201
    assert (res.data["role"], res.data["parent"]) == ("helper", world["ic"].id)  # role and boss are theirs, not requested


def test_the_org_chart_shape_is_enforced(world, api, helper_role):
    admin = api(world["admin"])
    # staff must report to a manager, managers to a place admin
    bad_staff = post_user(api, world["admin"], n="a", role="helper", parent=world["pa"].id, staff_role=helper_role.id)
    assert bad_staff.status_code == 400 and "parent" in bad_staff.data
    bad_manager = post_user(api, world["admin"], n="b", role="manager", parent=world["ic"].id)
    assert bad_manager.status_code == 400 and "parent" in bad_manager.data
    assert post_user(api, world["admin"], n="c", role="manager").status_code == 400
    ok = post_user(api, world["admin"], n="d", role="manager", parent=world["pa_lab"].id)
    assert ok.status_code == 201
    assert admin.get(f"/api/users/{ok.data['id']}/").data["place"]["name"] == "Laboratory"


# ---------------------------------------------------------------- moving and removing people

def test_place_admin_moves_staff_between_managers_but_a_manager_cannot(world, api):
    move = api(world["pa"]).patch(f"/api/users/{world['h1'].id}/", {"parent": world["m2"].id}, format="json")
    assert move.status_code == 200 and move.data["parent"] == world["m2"].id
    assert [u["username"] for u in api(world["m2"]).get("/api/users/").data["results"] if u["username"] == "h1"] == ["h1"]
    # a manager's attempt to hand staff to another manager is ignored (parent is locked for them)
    res = api(world["m2"]).patch(f"/api/users/{world['h1'].id}/", {"parent": world["ic"].id}, format="json")
    world["h1"].refresh_from_db()
    assert res.status_code == 200 and world["h1"].parent_id == world["m2"].id
    # and nobody can move staff into another place
    assert api(world["pa"]).patch(f"/api/users/{world['h2'].id}/", {"parent": world["ic_lab"].id}, format="json").status_code == 403


def test_a_manager_with_a_team_cannot_be_removed_until_it_is_moved(world, api):
    pa = api(world["pa"])
    res = pa.delete(f"/api/users/{world['m2'].id}/")
    assert res.status_code == 400 and "Move or remove" in res.data["detail"]
    pa.patch(f"/api/users/{world['h3'].id}/", {"parent": world["ic"].id}, format="json")
    assert pa.delete(f"/api/users/{world['m2'].id}/").status_code == 204
    world["m2"].refresh_from_db()
    assert world["m2"].is_active is False


def test_removing_a_place_admin_frees_the_place(world, api):
    admin = api(world["admin"])
    assert admin.delete(f"/api/users/{world['pa_lab'].id}/").status_code == 400  # still has ic_lab
    api(world["pa_lab"])  # (kept for symmetry)
    admin.delete(f"/api/users/{world['h_lab'].id}/")
    admin.delete(f"/api/users/{world['ic_lab'].id}/")
    assert admin.delete(f"/api/users/{world['pa_lab'].id}/").status_code == 204
    world["lab"].refresh_from_db()
    assert world["lab"].admin_id is None


def test_a_person_with_a_team_keeps_their_role(world, api):
    res = api(world["admin"]).patch(f"/api/users/{world['ic'].id}/", {"role": "helper"}, format="json")
    assert res.status_code == 400 and "role" in res.data


# ---------------------------------------------------------------- what each level can see and do

def test_a_manager_never_sees_a_sibling_managers_task(world, api):
    mine = services.create_task(world["ic"], world["h1"], title="mine")
    theirs = services.create_task(world["m2"], world["h3"], title="theirs")
    seen = lambda who: {t["title"] for t in api(world[who]).get("/api/tasks/").data["results"]}  # noqa: E731
    assert seen("ic") == {"mine"} and seen("m2") == {"theirs"}
    assert seen("pa") == {"mine", "theirs"}  # the place admin sees every manager's work
    assert seen("pa_lab") == set() and seen("ic_lab") == set()
    assert seen("admin") == {"mine", "theirs"}
    for blocked in ("m2", "h3", "ic_lab", "pa_lab"):
        assert api(world[blocked]).get(f"/api/tasks/{mine.id}/").status_code == 404
        assert api(world[blocked]).get(f"/api/tasks/{mine.id}/messages/").status_code == 404
    assert api(world["pa"]).get(f"/api/tasks/{theirs.id}/").status_code == 200


def test_tasks_filter_by_manager(world, api):
    services.create_task(world["ic"], world["h1"], title="mine")
    services.create_task(world["m2"], world["h3"], title="theirs")
    res = api(world["pa"]).get(f"/api/tasks/?manager={world['m2'].id}").data["results"]
    assert [t["title"] for t in res] == ["theirs"]


def test_place_admin_chats_on_any_managers_task_and_the_manager_is_told(world, api):
    t = services.create_task(world["m2"], world["h3"], title="theirs")
    res = api(world["pa"]).post(f"/api/tasks/{t.id}/messages/", {"kind": "text", "body": "Hurry"}, format="json")
    assert res.status_code == 201
    assert Notification.objects.filter(recipient=world["h3"], type="message", task=t).count() == 1


def test_the_manager_and_creator_are_both_told_about_progress(world, api):
    t = services.create_task(world["pa"], world["h3"], title="from the top")  # place admin hands it to m2's staff
    services.accept(t.id, world["h3"])
    kinds = lambda who: list(  # noqa: E731
        Notification.objects.filter(recipient=world[who]).order_by("id").values_list("type", flat=True)
    )
    assert kinds("pa") == ["accepted"] and kinds("m2") == ["accepted"]
    assert kinds("ic") == []  # the other manager hears nothing


def test_place_admin_reassigns_a_rejected_task_to_another_managers_staff(world, api):
    t = services.create_task(world["ic"], world["h1"], title="x")
    services.reject(t.id, world["h1"], "busy")
    pa = api(world["pa"])
    res = pa.post(f"/api/tasks/{t.id}/reassign/", {"assigned_to": world["h3"].id}, format="json")
    assert res.status_code == 200 and res.data["manager"]["id"] == world["m2"].id
    assert api(world["ic"]).get(f"/api/tasks/{t.id}/").status_code == 404  # it left ic's team
    assert api(world["m2"]).get(f"/api/tasks/{t.id}/").status_code == 200


def test_manager_can_only_reassign_within_their_team(world, api):
    t = services.create_task(world["ic"], world["h1"], title="x")
    services.reject(t.id, world["h1"], "busy")
    ic = api(world["ic"])
    assert ic.post(f"/api/tasks/{t.id}/reassign/", {"assigned_to": world["h3"].id}, format="json").status_code == 400
    assert ic.post(f"/api/tasks/{t.id}/reassign/", {"assigned_to": world["h2"].id}, format="json").status_code == 200
    assert api(world["m2"]).post(f"/api/tasks/{t.id}/reassign/", {"assigned_to": world["h3"].id}, format="json").status_code == 404


def test_places_everyone_can_pick_from_but_only_admin_edits(world, api):
    ic = api(world["ic"])
    names = {p["name"] for p in ic.get("/api/locations/").data["results"]}
    assert {"Pharmacy", "Laboratory"} <= names  # tasks may go to any place
    assert ic.post("/api/locations/", {"name": "Store"}, format="json").status_code == 403
    assert api(world["pa"]).patch(f"/api/locations/{world['pharm'].id}/", {"name": "x"}, format="json").status_code == 403


def test_mine_returns_the_place_you_belong_to(world, api):
    for who in ("pa", "ic", "m2", "h1"):
        res = api(world[who]).get("/api/locations/?mine=1").data["results"]
        assert [p["name"] for p in res] == ["Pharmacy"], who
    assert [p["name"] for p in api(world["ic_lab"]).get("/api/locations/?mine=1").data["results"]] == ["Laboratory"]


def test_removing_a_place_releases_its_admin(world, api):
    assert api(world["admin"]).delete(f"/api/locations/{world['pharm'].id}/").status_code == 204
    world["pharm"].refresh_from_db()
    assert world["pharm"].is_active is False and world["pharm"].admin_id is None
    assert Task.objects.count() == 0


def test_people_search_and_filters_stay_inside_the_branch(world, api):
    res = api(world["pa"]).get("/api/users/?search=h3").data["results"]
    assert [u["username"] for u in res] == []  # search is by name/email; usernames are not searched
    User.objects.filter(pk=world["h3"].pk).update(first_name="Zelda")
    assert [u["username"] for u in api(world["pa"]).get("/api/users/?search=zel").data["results"]] == ["h3"]
    assert api(world["ic"]).get("/api/users/?search=zel").data["results"] == []  # not on ic's team
    by_parent = api(world["pa"]).get(f"/api/users/?parent={world['m2'].id}").data["results"]
    assert [u["username"] for u in by_parent] == ["h3"]
    by_place = api(world["admin"]).get(f"/api/users/?place={world['lab'].id}").data["results"]
    assert {u["username"] for u in by_place} == {"pa_lab", "ic_lab", "h_lab"}

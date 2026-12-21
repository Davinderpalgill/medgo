from datetime import timedelta

from django.utils import timezone

from tasks import services
from tasks.models import TaskAssignment


def make_flow(world):
    """h1: accept+complete. h2: reject then (reassigned to h1) accept. One pending task."""
    ic, h1, h2 = world["ic"], world["h1"], world["h2"]
    a = services.create_task(ic, h1, title="A")
    services.accept(a.id, h1); services.start(a.id, h1); services.complete(a.id, h1)
    b = services.create_task(ic, h2, title="B")
    services.reject(b.id, h2, "Too far")
    services.reassign(b.id, ic, h1)
    services.accept(b.id, h1)
    services.create_task(ic, h2, title="C")  # pending


SUMMARY = "/api/analytics/summary/"


def test_manager_summary_counts(world, api):
    make_flow(world)
    data = api(world["ic"]).get(SUMMARY).data
    assert data["totals"] == {
        **data["totals"], "assigned": 4, "accepted": 2, "rejected": 1, "pending": 1, "completed": 1,
    }
    assert data["totals"]["avg_acceptance_seconds"] is not None
    assert data["rejection_reasons"] == [{"reason": "too far", "count": 1}]
    by_name = {h["name"]: h for h in data["helpers"]}
    assert by_name["h1"]["assigned"] == 2 and by_name["h1"]["completed"] == 1
    assert by_name["h2"]["rejected"] == 1 and by_name["h1"]["manager"] == "ic"
    assert sum(p["count"] for p in data["peak_hours"]) == 4
    assert len(data["peak_hours"]) == 24
    assert "groups" not in data  # a manager's dashboard is just their own people


def test_a_manager_only_sees_their_own_team(world, api):
    make_flow(world)
    services.create_task(world["m2"], world["h3"], title="M2 task")
    mine = api(world["ic"]).get(SUMMARY).data
    assert mine["totals"]["assigned"] == 4 and {h["name"] for h in mine["helpers"]} == {"h1", "h2"}
    other = api(world["m2"]).get(SUMMARY).data
    assert other["totals"]["assigned"] == 1 and [h["name"] for h in other["helpers"]] == ["h3"]
    lab = api(world["ic_lab"]).get(SUMMARY).data
    assert lab["totals"]["assigned"] == 0 and [h["name"] for h in lab["helpers"]] == ["h_lab"]


def test_place_admin_sees_all_their_managers_by_manager(world, api):
    make_flow(world)
    services.create_task(world["m2"], world["h3"], title="M2 task")
    services.create_task(world["ic_lab"], world["h_lab"], title="elsewhere")
    pa = api(world["pa"])
    data = pa.get(SUMMARY).data
    assert data["totals"]["assigned"] == 5  # the lab's task is not theirs
    assert data["groups"]["kind"] == "manager"
    rows = {r["name"]: r for r in data["groups"]["rows"]}
    assert rows["ic"]["assigned"] == 4 and rows["m2"]["assigned"] == 1 and "ic_lab" not in rows
    assert data["busiest"][0]["name"] == "ic"
    assert {h["name"] for h in data["helpers"]} == {"h1", "h2", "h3"}
    one = pa.get(f"{SUMMARY}?manager={world['m2'].id}").data
    assert one["totals"]["assigned"] == 1 and "groups" not in one
    # they cannot widen their view with someone else's manager id
    assert pa.get(f"{SUMMARY}?manager={world['ic_lab'].id}").data["totals"]["assigned"] == 0


def test_dashboard_permissions(world, api):
    assert api(world["h1"]).get(SUMMARY).status_code == 403
    for who in ("admin", "pa", "ic"):
        assert api(world[who]).get(SUMMARY).status_code == 200


def test_admin_summary_by_place_and_filters(world, api):
    make_flow(world)
    services.create_task(world["ic_lab"], world["h_lab"], title="L")
    admin = api(world["admin"])
    data = admin.get(SUMMARY).data
    assert data["totals"]["assigned"] == 5
    assert data["groups"]["kind"] == "place"
    places = {r["name"]: r for r in data["groups"]["rows"]}
    assert places["Pharmacy"]["assigned"] == 4 and places["Laboratory"]["assigned"] == 1
    assert data["busiest"][0]["name"] == "Pharmacy"

    only_lab = admin.get(f"{SUMMARY}?place={world['lab'].id}").data
    assert only_lab["totals"]["assigned"] == 1
    by_manager = admin.get(f"{SUMMARY}?manager={world['ic'].id}").data
    assert by_manager["totals"]["assigned"] == 4

    today = timezone.localdate()
    future = (today + timedelta(days=5)).isoformat()
    assert admin.get(f"{SUMMARY}?from={future}&to={future}").data["totals"]["assigned"] == 0


def test_date_range_uses_assignment_time(world, api):
    make_flow(world)
    TaskAssignment.objects.update(assigned_at=timezone.now() - timedelta(days=60))
    data = api(world["admin"]).get(SUMMARY).data  # default: last 30 days
    assert data["totals"]["assigned"] == 0

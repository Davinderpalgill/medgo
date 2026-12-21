from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from notifications.models import Notification
from tasks.models import Task, TaskAssignment


def photo(api, user, task, tag):
    """What the chat does: a Start photo starts the task, an End photo completes it."""
    buf = BytesIO()
    Image.new("RGB", (20, 20), "teal").save(buf, "JPEG")
    file = SimpleUploadedFile("shot.jpg", buf.getvalue(), content_type="image/jpeg")
    return api(user).post(f"/api/tasks/{task['id']}/messages/", {"kind": "photo", "file": file, "tag": tag}, format="multipart")


def act(api, user, task, action, **body):
    return api(user).post(f"/api/tasks/{task['id']}/{action}/", body, format="json")


def test_happy_path_assigned_to_completed(world, api, task):
    h1 = world["h1"]
    assert task["status"] == "assigned"
    assert act(api, h1, task, "accept").data["status"] == "accepted"
    assert photo(api, h1, task, "start").status_code == 201
    assert Task.objects.get(pk=task["id"]).status == "in_progress"
    assert photo(api, h1, task, "end").status_code == 201
    t = Task.objects.get(pk=task["id"])
    assert t.status == "completed" and t.completed_at
    assert [e.to_status for e in t.events.all()] == [
        "assigned", "accepted", "in_progress", "completed"
    ]


def test_reject_requires_reason(world, api, task):
    assert act(api, world["h1"], task, "reject").status_code == 400
    assert act(api, world["h1"], task, "reject", reason="   ").status_code == 400
    assert Task.objects.get(pk=task["id"]).status == "assigned"
    res = act(api, world["h1"], task, "reject", reason="On another task")
    assert res.status_code == 200 and res.data["rejection_reason"] == "On another task"


def test_invalid_transitions_are_refused(world, api, task):
    h1 = world["h1"]
    assert photo(api, h1, task, "start").status_code == 400    # not accepted yet
    assert photo(api, h1, task, "end").status_code == 400
    act(api, h1, task, "accept")
    assert act(api, h1, task, "accept").status_code == 400     # twice
    assert act(api, h1, task, "reject", reason="x").status_code == 400  # already accepted
    assert photo(api, h1, task, "end").status_code == 400      # cannot end before starting


def test_only_assigned_helper_can_respond(world, api, task):
    assert act(api, world["h2"], task, "accept").status_code == 404      # cannot even see it
    assert act(api, world["ic"], task, "accept").status_code == 403
    assert act(api, world["admin"], task, "accept").status_code == 403


def test_reassign_after_rejection_keeps_history(world, api, task):
    act(api, world["h1"], task, "reject", reason="busy")
    assert act(api, world["ic"], task, "reassign", assigned_to=world["h2"].id).data["status"] == "assigned"
    assert act(api, world["h2"], task, "accept").status_code == 200
    rows = list(TaskAssignment.objects.filter(task_id=task["id"]).values_list("helper__username", "response"))
    assert rows == [("h1", "rejected"), ("h2", "accepted")]


def test_reassign_only_when_rejected_and_by_their_own_manager(world, api, task):
    body = {"assigned_to": world["h2"].id}
    assert act(api, world["ic"], task, "reassign", **body).status_code == 400  # not rejected
    act(api, world["h1"], task, "reject", reason="busy")
    assert act(api, world["h1"], task, "reassign", **body).status_code == 403
    assert act(api, world["ic_lab"], task, "reassign", **body).status_code == 404


def test_notifications_for_each_event(world, api, task):
    n = lambda user: list(  # noqa: E731
        Notification.objects.filter(recipient=user).order_by("id").values_list("type", flat=True)
    )
    assert n(world["h1"]) == ["assigned"]
    act(api, world["h1"], task, "accept")
    photo(api, world["h1"], task, "start")
    photo(api, world["h1"], task, "end")
    assert n(world["ic"]) == ["accepted", "started", "completed"]


def test_notification_endpoints(world, api, task):
    client = api(world["h1"])
    assert client.get("/api/notifications/unread-count/").data["count"] == 1
    assert client.post("/api/notifications/read-all/").data["updated"] == 1
    assert client.get("/api/notifications/unread-count/").data["count"] == 0
    # other users' notifications are not visible
    assert api(world["h2"]).get("/api/notifications/").data["results"] == []

"""End-to-end socket tests: JWT auth, access control and live pushes from the REST layer."""
import pytest
from asgiref.sync import async_to_sync, sync_to_async
from channels.testing import WebsocketCommunicator
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import User
from medgo.asgi import application
from tasks import services
from tasks.models import Location

pytestmark = pytest.mark.django_db(transaction=True)


def connect(path, user=None):
    token = f"?token={AccessToken.for_user(user)}" if user else ""
    return WebsocketCommunicator(application, f"{path}{token}")


@pytest.fixture
def people():
    pa = User.objects.create_user("pa", password="x", role="place_admin")
    other_pa = User.objects.create_user("pa2", password="x", role="place_admin")
    Location.objects.create(name="Pharmacy", admin=pa)
    Location.objects.create(name="Lab", admin=other_pa)
    ic = User.objects.create_user("ic", password="x", role="manager", parent=pa)
    other_ic = User.objects.create_user("ic2", password="x", role="manager", parent=other_pa)
    mk = lambda n, boss: User.objects.create_user(n, password="x", role="helper", parent=boss)  # noqa: E731
    return {
        "ic": ic, "h1": mk("h1", ic), "h2": mk("h2", ic), "h_lab": mk("h_lab", other_ic),
    }


def test_rejects_missing_or_bad_token(people):
    async def run():
        ok, _ = await connect("/ws/notifications/").connect()
        bad, _ = await WebsocketCommunicator(application, "/ws/notifications/?token=junk").connect()
        return ok, bad

    assert async_to_sync(run)() == (False, False)


def test_notification_pushed_on_assignment(people):
    async def run():
        comm = connect("/ws/notifications/", people["h1"])
        connected, _ = await comm.connect()
        assert connected
        await sync_to_async(services.create_task)(people["ic"], people["h1"], title="Insulin")
        msg = await comm.receive_json_from(timeout=3)
        await comm.disconnect()
        return msg

    msg = async_to_sync(run)()
    assert msg["event"] == "notification.created" and msg["data"]["type"] == "assigned"


def test_task_socket_streams_status_updates_and_blocks_outsiders(people):
    task = services.create_task(people["ic"], people["h1"], title="Insulin")

    async def run():
        helper = connect(f"/ws/tasks/{task.id}/", people["h1"])
        assert (await helper.connect())[0]
        outsider, _ = await connect(f"/ws/tasks/{task.id}/", people["h_lab"]).connect()
        other_helper, _ = await connect(f"/ws/tasks/{task.id}/", people["h2"]).connect()
        assert not outsider and not other_helper

        await sync_to_async(services.accept)(task.id, people["h1"])
        events = [await helper.receive_json_from(timeout=3) for _ in range(2)]
        await helper.disconnect()
        return events

    events = async_to_sync(run)()
    assert [e["event"] for e in events] == ["message.created", "task.updated"]
    assert events[1]["data"]["status"] == "accepted"

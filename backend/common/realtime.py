"""Helpers for pushing events to WebSocket groups from synchronous code."""
import json

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction


def task_group(task_id):
    return f"task_{task_id}"


def user_group(user_id):
    return f"user_{user_id}"


def _send(group, event_type, payload):
    layer = get_channel_layer()
    if layer is None:
        return
    # sockets carry plain JSON: turn datetimes and the like into strings here, once, for every sender
    data = json.loads(json.dumps(payload, cls=DjangoJSONEncoder))
    async_to_sync(layer.group_send)(group, {"type": "push", "event": event_type, "data": data})


def push_to_task(task_id, event_type, payload):
    """Send after the current DB transaction commits so clients never see rolled-back state."""
    transaction.on_commit(lambda: _send(task_group(task_id), event_type, payload))


def push_to_user(user_id, event_type, payload):
    transaction.on_commit(lambda: _send(user_group(user_id), event_type, payload))

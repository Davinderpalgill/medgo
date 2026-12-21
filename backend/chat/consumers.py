from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from common.realtime import task_group
from tasks.services import visible_tasks


@database_sync_to_async
def _can_access(user, task_id):
    return visible_tasks(user).filter(pk=task_id).exists()


class TaskConsumer(AsyncJsonWebsocketConsumer):
    """Streams message.created and task.updated events for one task.

    Messages are sent through the REST endpoint (it handles file uploads); the socket is
    server -> client only.
    """

    async def connect(self):
        user = self.scope["user"]
        task_id = self.scope["url_route"]["kwargs"]["task_id"]
        if not user.is_authenticated:
            await self.close(code=4401)
            return
        if not await _can_access(user, task_id):
            await self.close(code=4403)
            return
        self.group = task_group(task_id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if hasattr(self, "group"):
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def push(self, event):
        await self.send_json({"event": event["event"], "data": event["data"]})

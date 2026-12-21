from channels.generic.websocket import AsyncJsonWebsocketConsumer

from common.realtime import user_group


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    """Pushes notification.created events to one user. Server -> client only."""

    async def connect(self):
        user = self.scope["user"]
        if not user.is_authenticated:
            await self.close(code=4401)
            return
        self.group = user_group(user.id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if hasattr(self, "group"):
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def push(self, event):
        await self.send_json({"event": event["event"], "data": event["data"]})

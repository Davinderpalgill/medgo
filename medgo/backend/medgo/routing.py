from django.urls import path

from chat.consumers import TaskConsumer
from notifications.consumers import NotificationConsumer

websocket_urlpatterns = [
    path("ws/tasks/<int:task_id>/", TaskConsumer.as_asgi()),
    path("ws/notifications/", NotificationConsumer.as_asgi()),
]

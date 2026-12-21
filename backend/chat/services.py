from common.realtime import push_to_task

from .models import Message
from .serializers import MessageSerializer


def publish_message(message):
    push_to_task(message.task_id, "message.created", MessageSerializer(message).data)


def post_system_message(task, text):
    message = Message.objects.create(task=task, kind=Message.Kind.SYSTEM, body=text)
    publish_message(message)
    return message

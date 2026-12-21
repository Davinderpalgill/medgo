from common.realtime import push_to_user

from .models import Notification


def notify(recipient, type_, task, text):
    """Persist a notification and push it to the recipient's open sockets."""
    notification = Notification.objects.create(
        recipient=recipient, type=type_, task=task, text=text
    )
    push_to_user(recipient.id, "notification.created", serialize(notification))
    return notification


def serialize(notification):
    return {
        "id": notification.id,
        "type": notification.type,
        "task": notification.task_id,
        "text": notification.text,
        "is_read": notification.is_read,
        "created_at": notification.created_at.isoformat(),
    }

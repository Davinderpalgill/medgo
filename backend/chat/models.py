import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


def message_upload_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"chat/{instance.kind}/{instance.task_id}/{uuid.uuid4().hex}.{ext}"


class Message(models.Model):
    class Kind(models.TextChoices):
        TEXT = "text", "Text"
        VOICE = "voice", "Voice note"
        PHOTO = "photo", "Photo"
        SYSTEM = "system", "System"

    task = models.ForeignKey("tasks.Task", on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+",
    )
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.TEXT)
    body = models.TextField(blank=True)
    file = models.FileField(upload_to=message_upload_path, blank=True)
    duration_sec = models.PositiveIntegerField(null=True, blank=True)
    # Photos only: marks the start or end of the job. The time shown is created_at (server time).
    tag = models.CharField(max_length=5, blank=True, choices=[("start", "Start"), ("end", "End")])
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["task", "created_at"])]

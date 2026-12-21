"""Access-controlled chat media (photos and voice notes).

Files are never served from a public /media/ path. The API hands out a signed, expiring link
(/api/media/<token>/) only inside messages the caller is already allowed to see, and this view
checks the signature before serving the file. <img> and <audio> cannot send an Authorization
header, which is why the link itself carries the proof.
"""
import mimetypes

from django.conf import settings
from django.core import signing
from django.core.files.storage import FileSystemStorage
from django.http import FileResponse, Http404, HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.views import View

from .models import Message

SALT = "medgo.chat.media"


def media_link(message):
    """Relative, signed link to a message's file (None when it has none)."""
    if not message.file:
        return None
    return reverse("chat-media", args=[signing.dumps(message.pk, salt=SALT)])


class MediaView(View):
    def get(self, request, token):
        try:
            pk = signing.loads(token, salt=SALT, max_age=settings.MEDIA_URL_TTL)
            message = Message.objects.only("file").get(pk=pk)
        except (signing.BadSignature, Message.DoesNotExist):
            raise Http404
        if not message.file:
            raise Http404

        storage = message.file.storage
        if not isinstance(storage, FileSystemStorage):
            # Object storage (S3): send the browser to a short-lived presigned URL.
            return _private(HttpResponseRedirect(storage.url(message.file.name)))

        content_type = mimetypes.guess_type(message.file.name)[0] or "application/octet-stream"
        if settings.MEDIA_ACCEL_PREFIX:
            # nginx streams the file itself (with Range support) from its own read-only copy of the volume.
            response = HttpResponse(content_type=content_type)
            response["X-Accel-Redirect"] = settings.MEDIA_ACCEL_PREFIX.rstrip("/") + "/" + message.file.name
            return _private(response)
        try:
            response = FileResponse(message.file.open("rb"), content_type=content_type)
        except FileNotFoundError:
            raise Http404
        return _private(response)


def _private(response):
    response["Cache-Control"] = "private, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response

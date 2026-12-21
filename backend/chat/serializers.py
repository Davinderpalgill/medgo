import os

from django.conf import settings
from PIL import Image
from rest_framework import serializers

from accounts.serializers import HelperBriefSerializer

from .media import media_link
from .models import Message

VOICE_EXTENSIONS = {"webm", "ogg", "oga", "mp3", "m4a", "mp4", "wav", "aac"}
PHOTO_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif", "heic"}


class MessageSerializer(serializers.ModelSerializer):
    sender = HelperBriefSerializer(read_only=True)
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ["id", "task", "sender", "kind", "body", "file_url", "duration_sec", "tag", "created_at"]

    def get_file_url(self, obj):
        # Signed, expiring link (see chat.media); the frontend resolves it against the API origin.
        return media_link(obj)


class MessageCreateSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(
        choices=[Message.Kind.TEXT, Message.Kind.VOICE, Message.Kind.PHOTO]
    )
    body = serializers.CharField(required=False, allow_blank=True, max_length=4000)
    file = serializers.FileField(required=False)
    duration_sec = serializers.IntegerField(required=False, min_value=0, max_value=600)
    tag = serializers.ChoiceField(choices=["start", "end"], required=False, allow_blank=True, default="")

    def validate(self, attrs):
        kind = attrs["kind"]
        if attrs.get("tag") and kind != Message.Kind.PHOTO:
            raise serializers.ValidationError({"tag": "Only photos can be tagged Start or End."})
        file = attrs.get("file")
        body = (attrs.get("body") or "").strip()

        if kind == Message.Kind.TEXT:
            if not body:
                raise serializers.ValidationError({"body": "A text message cannot be empty."})
            attrs.pop("file", None)
            attrs["body"] = body
            return attrs

        if file is None:
            raise serializers.ValidationError({"file": f"A {kind} message needs a file."})

        ext = os.path.splitext(file.name)[1].lstrip(".").lower()
        if kind == Message.Kind.VOICE:
            if not (file.content_type or "").startswith(("audio/", "video/webm", "video/mp4")) \
                    or ext not in VOICE_EXTENSIONS:
                raise serializers.ValidationError({"file": "Unsupported audio format."})
            if file.size > settings.MAX_VOICE_BYTES:
                raise serializers.ValidationError({"file": "Voice note is too large (max 5 MB)."})
        else:
            if ext not in PHOTO_EXTENSIONS or file.size > settings.MAX_PHOTO_BYTES:
                raise serializers.ValidationError(
                    {"file": "Photo must be an image under 10 MB."}
                )
            if ext != "heic":  # Pillow cannot verify HEIC without a plugin
                try:
                    Image.open(file).verify()
                except Exception:
                    raise serializers.ValidationError({"file": "File is not a valid image."})
                finally:
                    file.seek(0)
        attrs["body"] = body
        return attrs

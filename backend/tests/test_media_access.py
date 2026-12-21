import io

import pytest
from django.core.files.storage import Storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from PIL import Image

from chat.models import Message


def url(task):
    return f"/api/tasks/{task['id']}/messages/"


def upload_photo(world, api, task):
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), "red").save(buf, "PNG")
    res = api(world["h1"]).post(
        url(task), {"kind": "photo", "file": SimpleUploadedFile("p.png", buf.getvalue(), content_type="image/png")},
        format="multipart",
    )
    assert res.status_code == 201, res.data
    return res.data["file_url"]


def test_link_serves_the_file_without_a_login(world, api, task):
    link = upload_photo(world, api, task)
    res = Client().get(link)  # an <img> tag sends no Authorization header
    assert res.status_code == 200 and res["Content-Type"] == "image/png"
    assert b"".join(res.streaming_content).startswith(b"\x89PNG")
    assert "private" in res["Cache-Control"] and res["X-Content-Type-Options"] == "nosniff"


def test_forged_or_expired_links_are_refused(world, api, task, settings):
    link = upload_photo(world, api, task)
    assert Client().get(link[:-3] + "xyz/").status_code == 404 and Client().get("/api/media/nope/").status_code == 404
    settings.MEDIA_URL_TTL = -1
    assert Client().get(link).status_code == 404


def test_no_public_media_path_and_raw_paths_are_not_exposed(world, api, task):
    link = upload_photo(world, api, task)
    assert "chat/photo" not in link  # the link does not reveal the storage path
    msg = Message.objects.get(kind="photo")
    assert Client().get("/media/" + msg.file.name).status_code == 404


def test_only_people_who_can_see_the_task_are_given_a_link(world, api, task):
    upload_photo(world, api, task)
    assert api(world["h2"]).get(url(task)).status_code == 404  # outsiders never receive file_url
    assert api(world["ic"]).get(url(task)).data[-1]["file_url"].startswith("/api/media/")


def test_nginx_hands_over_with_accel_redirect(world, api, task, settings):
    settings.MEDIA_ACCEL_PREFIX = "/protected-media/"
    link = upload_photo(world, api, task)
    res = Client().get(link)
    assert res.status_code == 200 and res.content == b""
    assert res["X-Accel-Redirect"] == "/protected-media/" + Message.objects.get(kind="photo").file.name
    assert res["Content-Type"] == "image/png"


class FakeBucket(Storage):
    def _save(self, name, content):
        return name

    def exists(self, name):
        return False

    def url(self, name):
        return f"https://bucket.example/{name}?X-Amz-Signature=abc"


def test_object_storage_redirects_to_a_presigned_url(world, api, task, settings):
    settings.STORAGES = {**settings.STORAGES, "default": {"BACKEND": f"{__name__}.FakeBucket"}}
    link = upload_photo(world, api, task)
    res = Client().get(link)
    assert res.status_code == 302 and res["Location"].startswith("https://bucket.example/chat/photo/")
    assert "private" in res["Cache-Control"]


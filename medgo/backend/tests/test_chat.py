import io

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from chat.models import Message


def url(task):
    return f"/api/tasks/{task['id']}/messages/"


def png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), "red").save(buf, "PNG")
    return buf.getvalue()


def test_text_message_and_system_message_in_thread(world, api, task):
    res = api(world["ic"]).post(url(task), {"kind": "text", "body": "Hurry please"}, format="json")
    assert res.status_code == 201 and res.data["sender"]["username"] == "ic"
    thread = api(world["h1"]).get(url(task)).data
    assert [m["kind"] for m in thread] == ["system", "text"]  # assignment note, then the text


def test_empty_text_rejected(world, api, task):
    res = api(world["ic"]).post(url(task), {"kind": "text", "body": "  "}, format="json")
    assert res.status_code == 400


def test_voice_note_upload(world, api, task):
    audio = SimpleUploadedFile("note.webm", b"\x1aE\xdf\xa3fake", content_type="audio/webm")
    res = api(world["h1"]).post(
        url(task), {"kind": "voice", "file": audio, "duration_sec": 7}, format="multipart"
    )
    assert res.status_code == 201, res.data
    assert res.data["file_url"].startswith("/api/media/") and res.data["duration_sec"] == 7


def test_voice_rejects_wrong_type_and_oversize(world, api, task, settings):
    bad = SimpleUploadedFile("x.exe", b"MZ", content_type="application/octet-stream")
    assert api(world["h1"]).post(url(task), {"kind": "voice", "file": bad}, format="multipart").status_code == 400
    settings.MAX_VOICE_BYTES = 10
    big = SimpleUploadedFile("n.webm", b"0" * 50, content_type="audio/webm")
    assert api(world["h1"]).post(url(task), {"kind": "voice", "file": big}, format="multipart").status_code == 400


def test_photo_upload_validates_real_image(world, api, task):
    ok = SimpleUploadedFile("p.png", png_bytes(), content_type="image/png")
    assert api(world["h1"]).post(url(task), {"kind": "photo", "file": ok}, format="multipart").status_code == 201
    fake = SimpleUploadedFile("p.png", b"not an image", content_type="image/png")
    assert api(world["h1"]).post(url(task), {"kind": "photo", "file": fake}, format="multipart").status_code == 400


def test_file_required_for_media_kinds(world, api, task):
    assert api(world["h1"]).post(url(task), {"kind": "photo"}, format="multipart").status_code == 400


def test_outsiders_cannot_read_or_post(world, api, task):
    assert api(world["h2"]).get(url(task)).status_code == 404
    assert api(world["ic_lab"]).post(url(task), {"kind": "text", "body": "hi"}, format="json").status_code == 404
    assert Message.objects.filter(task_id=task["id"], kind="text").count() == 0

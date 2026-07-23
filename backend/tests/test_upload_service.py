from io import BytesIO

import pytest
from fastapi import UploadFile
from PIL import Image

from app.api.errors import AppError
from app.services import upload_service


def _make_image_bytes(fmt="JPEG", size=(800, 600), mode="RGB"):
    img = Image.new(mode, size, (200, 50, 50) if mode == "RGB" else (200, 50, 50, 255))
    buf = BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_upload_file(content: bytes, filename: str = "test.jpg") -> UploadFile:
    return UploadFile(filename=filename, file=BytesIO(content))


@pytest.mark.asyncio
async def test_validate_and_save_image_resizes_and_saves(tmp_path, monkeypatch):
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))
    content = _make_image_bytes(fmt="JPEG", size=(1200, 900))
    file = _make_upload_file(content)

    url = await upload_service.validate_and_save_image(file, "photos/test-id.jpg", "JPEG")
    assert url == "/uploads/photos/test-id.jpg"

    saved = Image.open(tmp_path / "photos" / "test-id.jpg")
    assert saved.format == "JPEG"
    assert saved.width <= 400
    assert saved.height <= 400


@pytest.mark.asyncio
async def test_validate_and_save_image_does_not_upscale_small_images(tmp_path, monkeypatch):
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))
    content = _make_image_bytes(fmt="PNG", size=(100, 80), mode="RGBA")
    file = _make_upload_file(content, filename="small.png")

    await upload_service.validate_and_save_image(file, "logo.png", "PNG")

    saved = Image.open(tmp_path / "logo.png")
    assert saved.size == (100, 80)


@pytest.mark.asyncio
async def test_validate_and_save_image_rejects_oversized_file(tmp_path, monkeypatch):
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))
    oversized = b"x" * (2 * 1024 * 1024 + 1)
    file = _make_upload_file(oversized)

    with pytest.raises(AppError) as exc:
        await upload_service.validate_and_save_image(file, "photos/test-id.jpg", "JPEG")
    assert exc.value.code == "INVALID_FILE"


@pytest.mark.asyncio
async def test_validate_and_save_image_rejects_non_image_content(tmp_path, monkeypatch):
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))
    file = _make_upload_file(b"not an image, just plain text bytes")

    with pytest.raises(AppError) as exc:
        await upload_service.validate_and_save_image(file, "photos/test-id.jpg", "JPEG")
    assert exc.value.code == "INVALID_FILE"


@pytest.mark.asyncio
async def test_validate_and_save_image_converts_rgba_to_rgb_for_jpeg_output(tmp_path, monkeypatch):
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))
    content = _make_image_bytes(fmt="PNG", size=(500, 500), mode="RGBA")
    file = _make_upload_file(content, filename="logo-like.png")

    await upload_service.validate_and_save_image(file, "photos/test-id.jpg", "JPEG")

    saved = Image.open(tmp_path / "photos" / "test-id.jpg")
    assert saved.format == "JPEG"
    assert saved.mode == "RGB"

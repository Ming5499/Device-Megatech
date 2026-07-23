import os
from io import BytesIO
from typing import Literal

from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError

from app.api.errors import AppError

MAX_FILE_SIZE = 2 * 1024 * 1024  # 2MB
UPLOADS_ROOT = "uploads"


async def validate_and_save_image(file: UploadFile, relative_path: str, output_format: Literal["JPEG", "PNG"]) -> str:
    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise AppError(400, "INVALID_FILE", "Chỉ nhận jpg/png, tối đa 2MB")

    try:
        probe = Image.open(BytesIO(contents))
        probe.verify()
    except (UnidentifiedImageError, OSError):
        raise AppError(400, "INVALID_FILE", "Chỉ nhận jpg/png, tối đa 2MB")

    if probe.format not in ("JPEG", "PNG"):
        raise AppError(400, "INVALID_FILE", "Chỉ nhận jpg/png, tối đa 2MB")

    # Image.verify() leaves the image object unusable for further processing --
    # must reopen from the same bytes to actually read pixel data.
    image = Image.open(BytesIO(contents))

    if output_format == "JPEG" and image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    elif output_format == "PNG" and image.mode not in ("RGBA", "RGB", "L"):
        image = image.convert("RGBA")

    image.thumbnail((400, 400))

    full_path = os.path.join(UPLOADS_ROOT, relative_path)
    os.makedirs(os.path.dirname(full_path) or UPLOADS_ROOT, exist_ok=True)
    image.save(full_path, format=output_format)

    return f"/uploads/{relative_path}"

"""Secure clothing-image processing."""

import uuid
from io import BytesIO
from pathlib import Path

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import settings

MAX_PIXELS = 40_000_000
MAX_LONG_EDGE = 1200
THUMB_LONG_EDGE = 320


async def read_upload_limited(upload: UploadFile) -> bytes:
    """Read an upload in chunks and stop at the configured byte limit."""
    maximum = settings.max_upload_mb * 1024 * 1024
    chunks: list[bytes] = []
    received = 0
    while True:
        chunk = await upload.read(1024 * 1024)
        if not chunk:
            break
        received += len(chunk)
        if received > maximum:
            raise ValueError("UPLOAD_TOO_LARGE")
        chunks.append(chunk)
    if not chunks:
        raise ValueError("EMPTY_IMAGE")
    return b"".join(chunks)


def process_upload(user_id: int, image_bytes: bytes) -> tuple[Path, Path]:
    """Decode, sanitize and save a JPEG image plus thumbnail."""
    try:
        with Image.open(BytesIO(image_bytes)) as source:
            if source.format not in {"JPEG", "PNG", "WEBP"}:
                raise ValueError("INVALID_IMAGE")
            if source.width * source.height > MAX_PIXELS:
                raise ValueError("IMAGE_TOO_LARGE")
            source.load()
            image = ImageOps.exif_transpose(source).convert("RGB")
    except UnidentifiedImageError:
        raise ValueError("INVALID_IMAGE") from None
    except Image.DecompressionBombError:
        raise ValueError("IMAGE_TOO_LARGE") from None

    image.thumbnail((MAX_LONG_EDGE, MAX_LONG_EDGE), Image.Resampling.LANCZOS)
    thumbnail = image.copy()
    thumbnail.thumbnail((THUMB_LONG_EDGE, THUMB_LONG_EDGE), Image.Resampling.LANCZOS)

    folder = settings.storage_path / "users" / str(user_id)
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4()}.jpg"
    full_path = folder / filename
    thumb_path = folder / f"{filename[:-4]}_thumb.jpg"
    image.save(full_path, format="JPEG", quality=85, optimize=True)
    thumbnail.save(thumb_path, format="JPEG", quality=85, optimize=True)
    return full_path.resolve(), thumb_path.resolve()

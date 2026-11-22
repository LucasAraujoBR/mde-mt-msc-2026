from __future__ import annotations

import hashlib
from io import BytesIO

from PIL import Image, ImageOps


def normalized_image(path) -> tuple[bytes, str]:
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        buffer = BytesIO()
        image.save(buffer, format="JPEG", quality=90)
    data = buffer.getvalue()
    return data, hashlib.sha256(data).hexdigest()


def add_optional(left: int | None, right: int | None) -> int | None:
    if left is None and right is None:
        return None
    return int(left or 0) + int(right or 0)

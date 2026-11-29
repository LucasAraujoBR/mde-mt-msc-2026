from __future__ import annotations

import hashlib
from io import BytesIO

from PIL import Image, ImageOps


def normalized_image(path, max_side: int | None = None) -> tuple[bytes, str]:
    """Apply EXIF orientation and, when max_side is set, shrink the longest side to it."""
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        # Full-resolution photos (~9 MP) inflate visual tokens and vision-encoder memory.
        if max_side and max(image.size) > max_side:
            image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        buffer = BytesIO()
        image.save(buffer, format="JPEG", quality=90)
    data = buffer.getvalue()
    return data, hashlib.sha256(data).hexdigest()


def add_optional(left: int | None, right: int | None) -> int | None:
    if left is None and right is None:
        return None
    return int(left or 0) + int(right or 0)

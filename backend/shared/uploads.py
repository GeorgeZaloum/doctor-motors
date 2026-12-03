"""Safe image uploads. Generic: no module, no business rule.

An upload is accepted only when Pillow can decode it as JPEG / PNG / WebP within the size and pixel limits.
It is then re-encoded, which drops metadata (GPS position, camera serials) and anything hidden after the
image data. The stored name is random, so a client never chooses a path or an extension.
"""
import io
import secrets

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

from .exceptions import RuleViolation

ALLOWED_FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
MAX_PIXELS = 40_000_000
MAX_SIDE = 4096


def clean_image(upload) -> ContentFile:
    if upload is None:
        raise RuleViolation("An image file is required.")
    if upload.size > settings.MAX_IMAGE_BYTES:
        raise RuleViolation("The image is too large.", details={"max_bytes": settings.MAX_IMAGE_BYTES})
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        upload.seek(0)
        probe = Image.open(upload)
        probe.verify()
        upload.seek(0)
        image = Image.open(upload)
        image_format = image.format
        image.load()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise RuleViolation("The file is not a supported image (JPEG, PNG or WebP).") from exc
    if image_format not in ALLOWED_FORMATS:
        raise RuleViolation("The file is not a supported image (JPEG, PNG or WebP).")
    image = ImageOps.exif_transpose(image)
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    if image_format == "JPEG" and image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    out = io.BytesIO()
    image.save(out, format=image_format, quality=88) if image_format != "PNG" else image.save(out, format="PNG")
    return ContentFile(out.getvalue(), name=f"{secrets.token_hex(16)}.{ALLOWED_FORMATS[image_format]}")

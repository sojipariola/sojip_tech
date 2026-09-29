"""
Avatar image handling.

Validates that an upload is genuinely a decodable image (not just that
its filename or Content-Type header claims to be one — either can be
spoofed by the client), then normalizes it: EXIF stripped (a photo's
EXIF block can carry the exact GPS coordinates it was taken at — never
acceptable to store or serve back), rotated upright first so stripping
the orientation tag doesn't leave it sideways, center-cropped to
square, capped at MAX_DIMENSION, and re-encoded as WebP. The output
file contains only pixel data the code itself produced — no leftover
metadata from the original upload survives.
"""
import io
from pathlib import Path
from uuid import UUID

from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import settings

MEDIA_ROOT = Path(__file__).resolve().parent.parent.parent / "media"
AVATARS_DIR = MEDIA_ROOT / "avatars"

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5MB
MAX_DIMENSION = 512  # px — output is always this size or smaller, always square


class AvatarError(Exception):
    """Raised when an uploaded file can't be used as an avatar. The
    message is written to be shown to the end user directly."""


def avatar_url(avatar_path: str | None) -> str | None:
    """Turn a stored relative path (e.g. "avatars/<uuid>.webp") into a
    fetchable URL. None in, None out — never invent a default image
    URL here; the frontend's own initials-based placeholder handles
    the no-avatar case."""
    if not avatar_path:
        return None
    return f"{settings.api_base_url}/media/{avatar_path}"


def save_avatar(user_id: UUID, raw_bytes: bytes) -> str:
    """
    Validates, normalizes, and saves an uploaded avatar image to disk.
    Returns the relative path (e.g. "avatars/<uuid>.webp") to store on
    the user record — never a full URL, since the media root's base
    URL can differ between environments.
    """
    if len(raw_bytes) == 0:
        raise AvatarError("The uploaded file is empty.")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise AvatarError(f"Image is too large — max {MAX_UPLOAD_BYTES // (1024 * 1024)}MB.")

    try:
        probe = Image.open(io.BytesIO(raw_bytes))
        probe.verify()  # confirms this decodes as a real image, not just a matching extension
    except (UnidentifiedImageError, OSError) as e:
        raise AvatarError("That doesn't look like a valid image file.") from e

    # verify() leaves the image object unusable for further operations —
    # re-open fresh from the same bytes to actually process it.
    image = Image.open(io.BytesIO(raw_bytes))
    image = ImageOps.exif_transpose(image)  # bake in rotation before the EXIF block is discarded
    image = image.convert("RGB")

    width, height = image.size
    side = min(width, height)
    left = (width - side) // 2
    top = (height - side) // 2
    image = image.crop((left, top, left + side, top + side))
    if side > MAX_DIMENSION:
        image = image.resize((MAX_DIMENSION, MAX_DIMENSION), Image.LANCZOS)

    AVATARS_DIR.mkdir(parents=True, exist_ok=True)
    relative_path = f"avatars/{user_id}.webp"
    full_path = MEDIA_ROOT / relative_path
    # No exif= argument — the saved file carries only the pixel data
    # PIL just produced, nothing from the original upload.
    image.save(full_path, format="WEBP", quality=85)

    return relative_path


def delete_avatar(relative_path: str | None) -> None:
    if not relative_path:
        return
    full_path = MEDIA_ROOT / relative_path
    full_path.unlink(missing_ok=True)

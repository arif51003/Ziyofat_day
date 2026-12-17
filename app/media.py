import os
import uuid

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Media

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB


def safe_ext(filename: str | None) -> str:
    _, ext = os.path.splitext(filename or "")
    return ext.lower()


def save_image(session: Session, filename: str | None, content: bytes) -> Media:
    """Validate an uploaded image, write it under MEDIA_PATH and return a
    flushed Media row whose url is served by the /static mount."""
    ext = safe_ext(filename)
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Ruxsat etilmagan fayl turi")
    if len(content) > MAX_IMAGE_SIZE:
        raise HTTPException(status_code=400, detail="Fayl hajmi 5MB dan katta")

    os.makedirs(settings.MEDIA_PATH, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ext}"
    with open(os.path.join(settings.MEDIA_PATH, name), "wb") as f:
        f.write(content)

    media = Media(url=f"/static/{name}")
    session.add(media)
    session.flush([media])
    return media

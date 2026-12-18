"""Sessiya xavfsizligi: qurilma tokenlari, token versiyasi va kirishlar jurnali."""

import secrets
from datetime import datetime

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, Device, User
from app.utils import has_active_subscription, token_fingerprint

DEVICE_HEADER = "X-Device-Token"
DEVICE_REVOKED = "Bu qurilma faolsizlantirilgan. Admin qurilmani qayta faollashtirishi kerak"


def is_staff(user: User) -> bool:
    """Xodimlar faqat faollashtirilgan qurilmadan ishlaydi; admin va platforma
    egasi esa istalgan joydan (telefon, uy) boshqaruvga kira oladi."""
    return not (user.is_admin or user.is_platform_owner)


def new_device_token() -> str:
    return secrets.token_urlsafe(32)


def find_device(session: Session, raw_token: str | None) -> Device | None:
    if not raw_token:
        return None
    return session.scalar(select(Device).where(Device.token_hash == token_fingerprint(raw_token)))


def device_from_request(session: Session, request: Request) -> Device | None:
    """Header'dagi qurilma tokeni bo'yicha faol qurilmani qaytaradi.
    Token berilgan-u, lekin yaroqsiz yoki o'chirilgan bo'lsa - 401."""
    raw = request.headers.get(DEVICE_HEADER)
    if not raw:
        return None
    device = find_device(session, raw)
    if not device or not device.is_active:
        raise HTTPException(status_code=401, detail=DEVICE_REVOKED)
    return device


def ensure_session_valid(session: Session, user: User | None, payload: dict) -> User:
    """Access/refresh token egasi hali ham shu sessiyaga haqli ekanini tekshiradi.
    Har so'rovda, token yangilashda va admin panelda chaqiriladi."""
    if not user or user.is_deleted:
        raise HTTPException(status_code=401, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=401, detail="Foydalanuvchi faol emas")
    if payload.get("ver", 0) != (user.token_version or 0):
        raise HTTPException(status_code=401, detail="Parol o'zgargan. Iltimos qayta kiring")
    if not has_active_subscription(user.restaurant):
        raise HTTPException(status_code=403, detail="Restoran obunasi faol emas")

    if is_staff(user):
        device_id = payload.get("dev")
        device = session.get(Device, device_id) if device_id is not None else None
        if device is None or not device.is_active or device.restaurant_id != user.restaurant_id:
            raise HTTPException(status_code=401, detail=DEVICE_REVOKED)

    return user


def client_ip(request: Request | None) -> str | None:
    if request is None or request.client is None:
        return None
    return request.client.host


def log_event(
    session: Session,
    user: User,
    action: str,
    request: Request | None = None,
    **meta,
) -> None:
    """audit_log'ga yozadi (restoranga tegishli bo'lmagan platforma egasi bundan mustasno)."""
    if user.restaurant_id is None:
        return
    session.add(
        AuditLog(
            restaurant_id=user.restaurant_id,
            user_id=user.id,
            entity="User",
            entity_id=user.id,
            action=action,
            meta={"ip": client_ip(request), "at": datetime.now().isoformat(), **meta},
        )
    )

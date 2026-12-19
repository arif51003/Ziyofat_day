from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.admin.auth import PLATFORM_COOKIE, RESTAURANT_COOKIE
from app.config import settings
from app.database import db_dep
from app.dependencies import admin_user
from app.models import Device, Restaurant, User
from app.roles import ALL_ROLES, OWNER, is_management_role, manageable_roles
from app.schemas import RefreshTokenRequest
from app.security import (
    DEVICE_HEADER,
    device_from_request,
    ensure_session_valid,
    is_staff,
    log_event,
    new_device_token,
)
from app.utils import (
    blacklist_token,
    decode_jwt_token,
    generate_jwt_tokens,
    has_active_subscription,
    hash_password,
    is_token_blacklisted,
    token_fingerprint,
    verify_password,
)

MIN_PASSWORD_LENGTH = 6
INVALID_LOGIN = "Login yoki parol noto'g'ri"
STAFF_NEEDS_DEVICE = (
    "Xodimlar faqat restoranning faollashtirilgan qurilmasidan kira oladi. "
    "Admin bu qurilmani faollashtirsin"
)


def _normalize_code(code: str | None) -> str:
    return (code or "").strip().lower()


def _validate_password(password: str) -> str:
    if len(password or "") < MIN_PASSWORD_LENGTH:
        raise HTTPException(
            status_code=400,
            detail=f"Parol kamida {MIN_PASSWORD_LENGTH} ta belgidan iborat bo'lishi kerak",
        )
    return password


def _validate_credentials_input(username: str, password: str) -> tuple[str, str]:
    username = (username or "").strip()
    if not username:
        raise HTTPException(status_code=400, detail="Username bo'sh bo'lmasligi kerak")
    return username, _validate_password(password)


router = APIRouter(prefix="/auth", tags=["Auth"])


def _restaurant_out(restaurant: Restaurant | None) -> dict | None:
    if not restaurant:
        return None
    return {"id": restaurant.id, "name": restaurant.name, "code": restaurant.code}


def _user_out(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "is_admin": user.is_admin,
        "is_platform_owner": user.is_platform_owner,
        "restaurant": _restaurant_out(user.restaurant),
        # Maxfiy platforma paneli manzili faqat platforma egasining o'ziga beriladi
        "admin_url": f"{settings.PLATFORM_ADMIN_PATH}/" if user.is_platform_owner else "/admin/",
    }


def _device_out(device: Device) -> dict:
    return {
        "id": device.id,
        "name": device.name,
        "restaurant": _restaurant_out(device.restaurant),
    }


def issue_tokens(user: User, device: Device | None) -> tuple[str, str]:
    return generate_jwt_tokens(
        user.id,
        token_version=user.token_version or 0,
        device_id=device.id if device else None,
    )


def set_admin_cookie(request: Request, response: Response, user: User, access_token: str):
    """SPA orqali kirgan boshqaruvchi o'z admin paneliga qayta login qilmasdan o'tadi:
    platforma egasi - maxfiy platforma paneliga, restoran egasi/admini - /admin ga."""
    if user.is_platform_owner:
        key, path = PLATFORM_COOKIE, settings.PLATFORM_ADMIN_PATH
    elif user.is_admin:
        key, path = RESTAURANT_COOKIE, "/"
    else:
        return
    response.set_cookie(
        key=key,
        value=access_token,
        httponly=True,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path=path,
        secure=request.url.scheme == "https",
        samesite="lax",
    )


def _create_device(db, restaurant: Restaurant, admin: User, name: str) -> tuple[Device, str]:
    raw = new_device_token()
    device = Device(
        restaurant_id=restaurant.id,
        name=(name or "").strip()[:50] or "Qurilma",
        token_hash=token_fingerprint(raw),
        is_active=True,
        activated_by=admin.id,
        last_used_at=datetime.now(),
    )
    db.add(device)
    db.flush()
    device.restaurant = restaurant
    return device, raw


@router.get("/public-config")
def public_config():
    """Login sahifasi uchun ochiq sozlamalar."""
    return {"allow_registration": settings.ALLOW_PUBLIC_REGISTRATION}


@router.post("/device/activate", status_code=201)
def activate_device(
    request: Request,
    db: db_dep,
    restaurant_code: str = Form(...),
    username: str = Form(...),
    password: str = Form(...),
    device_name: str = Form("Qurilma"),
):
    """Restoran admini qurilmani (planshet/kassa) bir marta faollashtiradi.
    Javobdagi device_token faqat bir marta ko'rsatiladi - qurilma uni saqlab,
    har so'rovda X-Device-Token header'ida yuboradi."""
    restaurant = db.scalar(
        select(Restaurant).where(Restaurant.code == _normalize_code(restaurant_code))
    )
    user = (
        db.scalar(
            select(User).where(
                User.username == (username or "").strip(),
                User.restaurant_id == restaurant.id,
            )
        )
        if restaurant
        else None
    )
    if (
        not user
        or user.is_deleted
        or not password
        or not verify_password(password, user.password_hash)
    ):
        raise HTTPException(status_code=401, detail="Restoran kodi, login yoki parol noto'g'ri")
    if not user.is_admin:
        raise HTTPException(
            status_code=403, detail="Qurilmani faqat restoran admini faollashtiradi"
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Foydalanuvchi faol emas")
    if not has_active_subscription(restaurant):
        raise HTTPException(status_code=403, detail="Restoran obunasi faol emas")

    device, raw = _create_device(db, restaurant, user, device_name)
    log_event(db, user, "device_activated", request, device_id=device.id, device_name=device.name)
    db.commit()

    return {"device_token": raw, "device": _device_out(device)}


@router.get("/device/info")
def device_info(request: Request, db: db_dep):
    """Login ekranida restoran nomini ko'rsatish va qurilma hali faolligini tekshirish uchun."""
    device = device_from_request(db, request)
    if not device:
        raise HTTPException(status_code=400, detail=f"{DEVICE_HEADER} header berilmagan")
    return _device_out(device)


@router.post("/login/")
def login(
    request: Request,
    response: Response,
    db: db_dep,
    username: str | None = Form(None),
    password: str | None = Form(None),
    restaurant_code: str | None = Form(None),
):
    """Kirish uch xil:
    - faollashtirilgan qurilmadan (X-Device-Token): restoran qurilmadan olinadi,
      xodim faqat username + parol kiritadi;
    - restoran kodi bilan: faqat restoran admini (masalan telefondan, uydan);
    - kodsiz va qurilmasiz: platforma egasi.
    """
    username = (username or "").strip()
    if not username or not password:
        raise HTTPException(status_code=400, detail="Username va parol kiritilishi shart")

    device = device_from_request(db, request)
    stmt = select(User).options(joinedload(User.restaurant)).where(User.username == username)

    if device:
        stmt = stmt.where(User.restaurant_id == device.restaurant_id)
    elif code := _normalize_code(restaurant_code):
        restaurant = db.scalar(select(Restaurant).where(Restaurant.code == code))
        if not restaurant:
            raise HTTPException(status_code=401, detail=INVALID_LOGIN)
        stmt = stmt.where(User.restaurant_id == restaurant.id)
    else:
        stmt = stmt.where(User.restaurant_id.is_(None))

    user = db.execute(stmt).scalars().first()
    # Bir xil javob: foydalanuvchi bor-yo'qligini oshkor qilmaymiz
    if not user or user.is_deleted or not verify_password(password, user.password_hash):
        if user and not user.is_deleted:
            log_event(db, user, "login_failed", request, device_id=device.id if device else None)
            db.commit()
        raise HTTPException(status_code=401, detail=INVALID_LOGIN)
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Foydalanuvchi faol emas")
    if not has_active_subscription(user.restaurant):
        raise HTTPException(status_code=403, detail="Restoran obunasi faol emas")
    if is_staff(user) and not device:
        raise HTTPException(status_code=403, detail=STAFF_NEEDS_DEVICE)

    now = datetime.now()
    user.last_login_at = now
    if device:
        device.last_used_at = now
    log_event(db, user, "login", request, device_id=device.id if device else None)
    db.commit()

    access_token, refresh_token = issue_tokens(user, device)
    set_admin_cookie(request, response, user, access_token)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": _user_out(user),
    }


@router.post("/register-restaurant", status_code=201)
def register_restaurant(
    request: Request,
    db: db_dep,
    restaurant_name: str = Form(...),
    restaurant_code: str = Form(...),
    phone: str | None = Form(None),
    username: str = Form(...),
    password: str = Form(...),
    first_name: str | None = Form(None),
    last_name: str | None = Form(None),
    device_name: str = Form("Asosiy qurilma"),
):
    """Ochiq ro'yxatdan o'tish: yangi restoran + uning birinchi admin hisobini
    yaratadi (trial) va shu qurilmani darhol faollashtiradi. Faqat
    ALLOW_PUBLIC_REGISTRATION=true bo'lsa ishlaydi."""
    if not settings.ALLOW_PUBLIC_REGISTRATION:
        raise HTTPException(
            status_code=403,
            detail="Yangi restoranlarni faqat platforma administratori qo'shadi. Biz bilan bog'laning",
        )
    restaurant_code = _normalize_code(restaurant_code)
    restaurant_name = restaurant_name.strip()
    username, password = _validate_credentials_input(username, password)

    if not restaurant_name:
        raise HTTPException(status_code=400, detail="Restoran nomi bo'sh bo'lmasligi kerak")

    if (
        not restaurant_code
        or len(restaurant_code) > 30
        or not restaurant_code.replace("-", "").isascii()
        or not restaurant_code.replace("-", "").isalnum()
    ):
        raise HTTPException(
            status_code=400,
            detail="Restoran kodi faqat harf, raqam va '-' belgisidan iborat bo'lishi kerak",
        )

    existing = db.scalar(select(Restaurant).where(Restaurant.code == restaurant_code))
    if existing:
        raise HTTPException(status_code=400, detail="Bu restoran kodi band")

    restaurant = Restaurant(
        name=restaurant_name,
        code=restaurant_code,
        phone=phone,
        subscription_status="trial",
        trial_ends_at=datetime.now() + timedelta(days=14),
        is_active=True,
    )
    db.add(restaurant)
    try:
        db.flush()  # restaurant.id kerak
    except IntegrityError:
        # Ikki so'rov bir vaqtda bir xil kodni olsa
        db.rollback()
        raise HTTPException(status_code=400, detail="Bu restoran kodi band") from None

    admin_user_obj = User(
        restaurant_id=restaurant.id,
        username=username,
        password_hash=hash_password(password),
        role=OWNER,
        first_name=first_name,
        last_name=last_name,
        is_admin=True,
        token_version=0,
        last_login_at=datetime.now(),
    )
    db.add(admin_user_obj)
    db.flush()

    device, raw_device_token = _create_device(db, restaurant, admin_user_obj, device_name)
    log_event(db, admin_user_obj, "restaurant_registered", request, device_id=device.id)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Bu restoran kodi band") from None
    db.refresh(admin_user_obj)
    admin_user_obj.restaurant = restaurant

    access_token, refresh_token = issue_tokens(admin_user_obj, device)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": _user_out(admin_user_obj),
        "device_token": raw_device_token,
        "device": _device_out(device),
    }


@router.post("/refresh/")
def refresh(db: db_dep, data: RefreshTokenRequest):
    decoded_data = decode_jwt_token(data.refresh_token, expected_type="refresh")

    if is_token_blacklisted(db, data.refresh_token):
        raise HTTPException(status_code=401, detail="Refresh token bekor qilingan")

    user = db.scalar(
        select(User).where(User.id == decoded_data["sub"]).options(joinedload(User.restaurant))
    )
    # parol o'zgarmagan, foydalanuvchi faol, qurilma (xodim uchun) hali faol
    ensure_session_valid(db, user, decoded_data)

    access_token = generate_jwt_tokens(
        user.id,
        is_access_only=True,
        token_version=user.token_version or 0,
        device_id=decoded_data.get("dev"),
    )

    return {
        "access_token": access_token,
    }


jwt_security = HTTPBearer(auto_error=False)


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


@router.post("/logout", status_code=200)
def logout(
    session: db_dep,
    response: Response,
    data: LogoutRequest | None = None,
    credentials: HTTPAuthorizationCredentials = Depends(jwt_security),
):
    if not credentials:
        raise HTTPException(status_code=401, detail="Invalid token")

    # Faqat haqiqiy (imzosi to'g'ri) tokenlarni blacklist'ga yozamiz
    decode_jwt_token(credentials.credentials, expected_type="access")
    blacklist_token(session, credentials.credentials)

    if data and data.refresh_token:
        try:
            decode_jwt_token(data.refresh_token, expected_type="refresh")
            blacklist_token(session, data.refresh_token)
        except HTTPException:
            pass  # muddati o'tgan/noto'g'ri refresh token - baribir ishlamaydi

    session.commit()
    response.delete_cookie(RESTAURANT_COOKIE)
    response.delete_cookie(PLATFORM_COOKIE, path=settings.PLATFORM_ADMIN_PATH)

    return {"detail": "Logout successfully"}


@router.post("/user-create", status_code=201)
def create_user(
    db: db_dep,
    admin: admin_user,
    username: str = Form(...),
    password: str = Form(...),
    role: str = Form(...),
    first_name: str | None = Form(None),
    last_name: str | None = Form(None),
):
    """Restoran egasi admin va xodim qo'shadi, admin esa faqat xodim
    (ofitsiant, oshxona, kassir) qo'shadi."""
    username, password = _validate_credentials_input(username, password)

    allowed = manageable_roles(admin)
    if role not in allowed:
        raise HTTPException(
            status_code=403 if role in ALL_ROLES else 400,
            detail=f"Siz qo'sha oladigan rollar: {', '.join(allowed)}",
        )

    stmt = select(User).where(User.username == username, User.restaurant_id == admin.restaurant_id)
    if db.execute(stmt).scalars().first():
        raise HTTPException(status_code=400, detail="Username already exists")

    new_user = User(
        restaurant_id=admin.restaurant_id,
        username=username,
        password_hash=hash_password(password),
        role=role,
        first_name=first_name,
        last_name=last_name,
        is_admin=is_management_role(role),
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "id": new_user.id,
        "username": new_user.username,
        "role": new_user.role,
        "first_name": new_user.first_name,
        "last_name": new_user.last_name,
        "is_admin": new_user.is_admin,
    }

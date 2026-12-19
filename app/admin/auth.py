"""Ikki alohida admin panel uchun autentifikatsiya.

- /admin                     - restoran egasi va adminlari (restoran kodi + login + parol);
- settings.PLATFORM_ADMIN_PATH - faqat platforma egasi (login + parol), restoranlar va obuna.

Har panelning o'z cookie'si bor, shuning uchun bitta brauzerda ikkalasiga ham
kirib turish mumkin va biri ikkinchisining sessiyasini almashtirib yubormaydi.
"""

from datetime import datetime, timedelta

from fastapi import HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette_admin.auth import AuthProvider
from starlette_admin.exceptions import LoginFailed

from app.config import settings
from app.database import get_db
from app.models import Restaurant, User
from app.security import ensure_session_valid, log_event
from app.utils import (
    blacklist_token,
    decode_jwt_token,
    generate_jwt_tokens,
    has_active_subscription,
    is_token_blacklisted,
    verify_password,
)

RESTAURANT_COOKIE = "access_token"
PLATFORM_COOKIE = "platform_token"

INVALID_LOGIN = "Login yoki parol noto'g'ri."


def _check_restaurant_user(code: str, username: str, password: str, request: Request):
    db = next(get_db())
    try:
        restaurant = db.query(Restaurant).filter(Restaurant.code == code).first()
        if not restaurant:
            raise LoginFailed("Restoran kodi, login yoki parol noto'g'ri.")
        user = (
            db.query(User)
            .filter(User.username == username, User.restaurant_id == restaurant.id)
            .first()
        )
        if not user or user.is_deleted or not verify_password(password, user.password_hash):
            raise LoginFailed("Restoran kodi, login yoki parol noto'g'ri.")
        if not user.is_admin:
            raise LoginFailed("Bu panelga faqat restoran egasi va admin kira oladi.")
        if not user.is_active:
            raise LoginFailed("Foydalanuvchi faol emas.")
        if not has_active_subscription(restaurant):
            raise LoginFailed("Restoran obunasi faol emas.")

        user.last_login_at = datetime.now()
        log_event(db, user, "admin_panel_login", request)
        db.commit()
        return user.id, user.token_version or 0
    finally:
        db.close()


def _check_platform_owner(username: str, password: str, request: Request):
    db = next(get_db())
    try:
        user = (
            db.query(User).filter(User.username == username, User.restaurant_id.is_(None)).first()
        )
        if (
            not user
            or user.is_deleted
            or not user.is_platform_owner
            or not verify_password(password, user.password_hash)
        ):
            raise LoginFailed(INVALID_LOGIN)
        if not user.is_active:
            raise LoginFailed("Foydalanuvchi faol emas.")

        user.last_login_at = datetime.now()
        db.commit()
        return user.id, user.token_version or 0
    finally:
        db.close()


def _load_session_user(token: str, payload: dict, platform: bool) -> User | None:
    db = next(get_db())
    try:
        if is_token_blacklisted(db, token):
            return None

        user = db.query(User).filter(User.id == payload["sub"]).first()
        if user is None:
            return None
        if platform:
            if not user.is_platform_owner:
                return None
        elif user.is_platform_owner or user.restaurant_id is None or not user.is_admin:
            return None

        try:
            # faol, o'chirilmagan, parol o'zgarmagan (token_version), obuna faol
            ensure_session_valid(db, user, payload)
        except HTTPException:
            return None

        return user
    finally:
        db.close()


def _blacklist(token: str) -> None:
    db = next(get_db())
    try:
        decode_jwt_token(token, expected_type="access")
        blacklist_token(db, token)
        db.commit()
    except HTTPException:
        pass
    finally:
        db.close()


class _CookieJWTAuthProvider(AuthProvider):
    """Umumiy qism: cookie'dagi access JWT bilan sessiya.

    starlette-admin bu metodlarni async kutadi, lekin ichida sinxron DB va argon2
    bor: ular threadpool'da ishlaydi, aks holda event loop (butun server) to'xtab qoladi.
    """

    cookie_name: str
    cookie_path: str = "/"
    is_platform: bool

    async def _check(self, username: str, password: str, request: Request) -> tuple[int, int]:
        raise NotImplementedError

    async def login(
        self,
        username: str,
        password: str,
        remember_me: bool,
        request: Request,
        response: Response,
    ):
        username = (username or "").strip()
        if not username or not password:
            raise LoginFailed(INVALID_LOGIN)

        user_id, token_version = await self._check(username, password, request)

        # Cookie'da doim access token turadi; remember_me faqat uning muddatini
        # refresh token muddatigacha uzaytiradi.
        expire_delta = (
            settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
            if remember_me
            else settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
        token = generate_jwt_tokens(
            user_id,
            is_access_only=True,
            access_expires_delta=timedelta(seconds=expire_delta) if remember_me else None,
            token_version=token_version,
        )
        response.set_cookie(
            key=self.cookie_name,
            value=token,
            httponly=True,
            max_age=expire_delta,
            path=self.cookie_path,
            secure=request.url.scheme == "https",
            samesite="lax",
        )
        return response

    async def is_authenticated(self, request: Request) -> User | None:
        token = request.cookies.get(self.cookie_name)
        if not token:
            return None

        try:
            payload = decode_jwt_token(token, expected_type="access")
        except HTTPException:
            return None  # imzo noto'g'ri yoki muddati o'tgan

        if payload.get("sub") is None:
            return None

        user = await run_in_threadpool(_load_session_user, token, payload, self.is_platform)
        if user is None:
            return None

        # Tenant-scoped ModelViews read this to filter rows to the
        # logged-in admin's own restaurant (see app/admin/views.py).
        request.state.user = user
        return user

    async def logout(self, request: Request, response: Response) -> Response:
        token = request.cookies.get(self.cookie_name)
        if token:
            await run_in_threadpool(_blacklist, token)
        response.delete_cookie(self.cookie_name, path=self.cookie_path)
        return response


class RestaurantAuthProvider(_CookieJWTAuthProvider):
    """/admin: login formasida alohida "Restoran kodi" maydoni bor
    (app/admin/templates/restaurant/login.html)."""

    cookie_name = RESTAURANT_COOKIE
    is_platform = False

    async def render_login(self, request: Request, admin) -> Response:
        if request.method == "POST":
            # Starlette formani keshlaydi: super() uni qayta o'qiganda ham shu qiymat
            form = await request.form()
            request.state.restaurant_code = form.get("restaurant_code") or ""
        return await super().render_login(request, admin)

    async def _check(self, username: str, password: str, request: Request):
        code = str(getattr(request.state, "restaurant_code", "") or "").strip().lower()
        if not code and "/" in username:
            # Eski usul ham ishlayveradi: "restoran-kodi/login"
            code, username = (part.strip() for part in username.split("/", 1))
            code = code.lower()
        if not code:
            raise LoginFailed("Restoran kodini kiriting.")
        return await run_in_threadpool(_check_restaurant_user, code, username, password, request)


class PlatformAuthProvider(_CookieJWTAuthProvider):
    """Platforma egasining paneli: cookie faqat shu panel yo'liga yuboriladi."""

    cookie_name = PLATFORM_COOKIE
    cookie_path = settings.PLATFORM_ADMIN_PATH
    is_platform = True

    async def _check(self, username: str, password: str, request: Request):
        return await run_in_threadpool(_check_platform_owner, username, password, request)

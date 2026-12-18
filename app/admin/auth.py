from datetime import datetime, timedelta

from fastapi import HTTPException, Request, Response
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


class JSONAuthProvider(AuthProvider):
    async def login(
        self,
        username: str,
        password: str,
        remember_me: bool,
        request: Request,
        response: Response,
    ):
        # The stock login template only has one "Username" field, so a
        # restaurant admin types "restoran-kodi/username"; a bare username
        # (no "/") is treated as a platform-owner login (restaurant_id NULL).
        db = next(get_db())
        try:
            if "/" in username:
                code, uname = username.split("/", 1)
                restaurant = (
                    db.query(Restaurant).filter(Restaurant.code == code.strip().lower()).first()
                )
                if not restaurant:
                    raise LoginFailed("Restoran topilmadi.")
                user = (
                    db.query(User)
                    .filter(
                        User.username == uname.strip(),
                        User.restaurant_id == restaurant.id,
                    )
                    .first()
                )
            else:
                user = (
                    db.query(User)
                    .filter(User.username == username, User.restaurant_id.is_(None))
                    .first()
                )

            if (
                not user
                or user.is_deleted
                or not password
                or not verify_password(password, user.password_hash)
            ):
                raise LoginFailed("Login yoki parol noto'g'ri.")

            if not (user.is_admin or user.is_platform_owner):
                raise LoginFailed("Faqat admin kira oladi.")

            if not user.is_active:
                raise LoginFailed("Foydalanuvchi faol emas.")

            if not has_active_subscription(user.restaurant):
                raise LoginFailed("Restoran obunasi faol emas.")

            user.last_login_at = datetime.now()
            log_event(db, user, "admin_panel_login", request)
            db.commit()
            token_version = user.token_version or 0
            user_id = user.id
        finally:
            db.close()

        # The admin cookie always carries an access-type token (is_authenticated
        # only accepts type="access"); remember_me just extends its lifetime to
        # match the refresh-token window instead of swapping in a refresh token.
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
            key="access_token",
            value=token,
            httponly=True,
            max_age=expire_delta,
            secure=request.url.scheme == "https",
            samesite="lax",
        )

        return response

    async def is_authenticated(self, request: Request) -> User | None:
        token = request.cookies.get("access_token")

        if not token:
            return None

        try:
            payload = decode_jwt_token(token, expected_type="access")
        except HTTPException:
            return None  # imzo noto'g'ri yoki muddati o'tgan

        user_id: str = payload.get("sub")
        if user_id is None:
            return None

        db = next(get_db())
        try:
            if is_token_blacklisted(db, token):
                return None

            user = db.query(User).filter(User.id == user_id).first()

            if user is None or not (user.is_admin or user.is_platform_owner):
                return None

            try:
                # faol, o'chirilmagan, parol o'zgarmagan (token_version), obuna faol
                ensure_session_valid(db, user, payload)
            except HTTPException:
                return None

            # Tenant-scoped ModelViews read this to filter rows to the
            # logged-in admin's own restaurant (see app/admin/views.py).
            request.state.user = user

            return user
        finally:
            db.close()

    async def logout(self, request: Request, response: Response) -> Response:
        token = request.cookies.get("access_token")
        if token:
            db = next(get_db())
            try:
                decode_jwt_token(token, expected_type="access")
                blacklist_token(db, token)
                db.commit()
            except HTTPException:
                pass
            finally:
                db.close()
        response.delete_cookie("access_token")
        return response

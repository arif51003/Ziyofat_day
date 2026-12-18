from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.database import db_dep
from app.models import User
from app.roles import OWNER
from app.security import ensure_session_valid
from app.utils import decode_jwt_token, is_token_blacklisted

jwt_security = HTTPBearer(auto_error=False)


def get_current_user_jwt(
    session: db_dep, credentials: HTTPAuthorizationCredentials = Depends(jwt_security)
):
    if not credentials:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = credentials.credentials
    decoded = decode_jwt_token(token, expected_type="access")  # imzo va muddat

    if is_token_blacklisted(session, token):
        raise HTTPException(status_code=401, detail="Token in blacklist")

    stmt = (
        select(User)
        .where(User.id == decoded["sub"])
        .options(joinedload(User.avatar), joinedload(User.restaurant))
    )
    user = session.execute(stmt).scalars().first()

    # faol/o'chirilmagan, parol o'zgarmagan, obuna, xodim bo'lsa - qurilma faol
    return ensure_session_valid(session, user, decoded)


# Role-based dependencies
def require_waiter(user: Annotated[User, Depends(get_current_user_jwt)]) -> User:
    """Ensure user has waiter role"""
    if user.role != "waiter":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faqat waiter uchun",
        )
    return user


def require_kitchen(user: Annotated[User, Depends(get_current_user_jwt)]) -> User:
    """Ensure user has kitchen role"""
    if user.role != "kitchen":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faqat kitchen uchun",
        )
    return user


def require_cashier(user: Annotated[User, Depends(get_current_user_jwt)]) -> User:
    """Ensure user has cashier role"""
    if user.role != "cashier":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faqat cashier uchun",
        )
    return user


def require_admin(user: Annotated[User, Depends(get_current_user_jwt)]) -> User:
    """Restoran boshqaruvi: restoran egasi yoki admin (menejer)"""
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faqat admin uchun",
        )
    return user


def require_owner(user: Annotated[User, Depends(get_current_user_jwt)]) -> User:
    """Restoran egasi (har restoranda bitta). Foyda hisoboti va adminlarni boshqarish."""
    if user.role != OWNER or user.is_platform_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faqat restoran egasi uchun",
        )
    return user


def require_platform_owner(
    user: Annotated[User, Depends(get_current_user_jwt)],
) -> User:
    """Ensure user is the platform owner (manages restaurants/subscriptions, not tied to any one restaurant)"""
    if not user.is_platform_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faqat platforma egasi uchun",
        )
    return user


# For brevity in routers
current_user = Annotated[User, Depends(get_current_user_jwt)]
waiter_user = Annotated[User, Depends(require_waiter)]
kitchen_user = Annotated[User, Depends(require_kitchen)]
cashier_user = Annotated[User, Depends(require_cashier)]
admin_user = Annotated[User, Depends(require_admin)]
owner_user = Annotated[User, Depends(require_owner)]
platform_owner_user = Annotated[User, Depends(require_platform_owner)]

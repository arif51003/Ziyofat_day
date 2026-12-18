import hashlib
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select

from app.config import settings

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def generate_slug(title):
    return title.lower().replace(" ", "-")


def hash_password(password: str):
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str):
    return pwd_context.verify(plain_password, hashed_password)


def generate_jwt_tokens(
    user_id: int,
    is_access_only: bool = False,
    access_expires_delta: timedelta | None = None,
    *,
    token_version: int = 0,
    device_id: int | None = None,
):
    """ver = foydalanuvchining token_version'i (parol almashsa eski tokenlar o'ladi),
    dev = xodim kirgan qurilma id'si (qurilma o'chirilsa sessiya ham o'ladi)."""
    base_claims = {"sub": str(user_id), "ver": token_version}
    if device_id is not None:
        base_claims["dev"] = device_id

    access_token = jwt.encode(
        algorithm=settings.ALGORITHM,
        key=settings.SECRET_KEY,
        claims={
            **base_claims,
            "type": "access",
            "exp": datetime.now(UTC)
            + (access_expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)),
        },
    )

    if is_access_only:
        return access_token

    refresh_token = jwt.encode(
        algorithm=settings.ALGORITHM,
        key=settings.SECRET_KEY,
        claims={
            **base_claims,
            "type": "refresh",
            "exp": datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        },
    )

    return access_token, refresh_token


def decode_jwt_token(token: str, expected_type: str | None = None):
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {e}") from e

    if expected_type is not None and payload.get("type") != expected_type:
        raise HTTPException(status_code=401, detail="Invalid token type")

    return payload


def has_active_subscription(restaurant) -> bool:
    """Platform owners (restaurant is None) always pass. Otherwise the
    restaurant must be active and its trial/subscription window not expired.
    """
    if restaurant is None:
        return True

    if not restaurant.is_active:
        return False

    now = datetime.now()

    if restaurant.subscription_status == "trial":
        return restaurant.trial_ends_at is None or restaurant.trial_ends_at > now

    if restaurant.subscription_status == "active":
        return restaurant.subscription_ends_at is None or restaurant.subscription_ends_at > now

    return False


def token_fingerprint(token: str) -> str:
    """Blacklist rows store a SHA-256 of the token: fixed length (fits the
    String(200) column whatever the JWT size) and no live tokens at rest."""
    return hashlib.sha256(token.encode()).hexdigest()


def is_token_blacklisted(session, token: str) -> bool:
    from app.models import TokenBlacklist

    return (
        session.scalar(
            select(TokenBlacklist).where(TokenBlacklist.token == token_fingerprint(token))
        )
        is not None
    )


def blacklist_token(session, token: str) -> None:
    from app.models import TokenBlacklist

    if not is_token_blacklisted(session, token):
        session.add(TokenBlacklist(token=token_fingerprint(token)))

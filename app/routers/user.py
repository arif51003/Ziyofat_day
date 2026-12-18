from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel

from app.database import db_dep
from app.dependencies import current_user, jwt_security
from app.media import save_image
from app.routers.auth import set_admin_cookie
from app.schemas import UserProfileResponse
from app.security import log_event
from app.utils import decode_jwt_token, generate_jwt_tokens, hash_password, verify_password

MIN_PASSWORD_LENGTH = 6

router = APIRouter(prefix="/user", tags=["User"])


def _to_profile_response(user) -> UserProfileResponse:
    return UserProfileResponse(
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        avatar_url=user.avatar.url if user.avatar else None,
    )


@router.get("/profile/", response_model=UserProfileResponse)
async def me(current_user: current_user):
    return _to_profile_response(current_user)


@router.patch("/profile/update", response_model=UserProfileResponse)
async def update_me(
    session: db_dep,
    current_user: current_user,
    first_name: str | None = Form(None),
    last_name: str | None = Form(None),
    avatar: UploadFile | None = File(None),
):
    if first_name is not None:
        current_user.first_name = first_name
    if last_name is not None:
        current_user.last_name = last_name

    if avatar:
        media = save_image(session, avatar.filename, await avatar.read())
        current_user.avatar_id = media.id

    session.commit()
    session.refresh(current_user)

    return _to_profile_response(current_user)


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str


@router.post("/change-password")
async def change_password(
    request: Request,
    response: Response,
    session: db_dep,
    current_user: current_user,
    data: ChangePasswordRequest,
    credentials: HTTPAuthorizationCredentials = Depends(jwt_security),
):
    """Xodim o'z parolini almashtiradi. token_version oshiriladi - shu foydalanuvchining
    boshqa barcha qurilmalardagi sessiyalari darhol bekor bo'ladi; joriy qurilmaga
    yangi tokenlar qaytariladi."""
    if not verify_password(data.old_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Joriy parol noto'g'ri")
    if len(data.new_password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(
            status_code=400,
            detail=f"Yangi parol kamida {MIN_PASSWORD_LENGTH} ta belgidan iborat bo'lishi kerak",
        )
    if data.new_password == data.old_password:
        raise HTTPException(status_code=400, detail="Yangi parol eskisidan farq qilishi kerak")

    current_user.password_hash = hash_password(data.new_password)
    current_user.token_version = (current_user.token_version or 0) + 1
    log_event(session, current_user, "password_changed", request)
    session.commit()

    device_id = decode_jwt_token(credentials.credentials, expected_type="access").get("dev")
    access_token, refresh_token = generate_jwt_tokens(
        current_user.id, token_version=current_user.token_version, device_id=device_id
    )
    # Admin bo'lsa /admin panel cookie'sini ham yangilaymiz (eskisi endi yaroqsiz)
    set_admin_cookie(request, response, current_user, access_token)
    return {"access_token": access_token, "refresh_token": refresh_token}

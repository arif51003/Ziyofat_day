from fastapi import APIRouter, File, Form, UploadFile

from app.database import db_dep
from app.dependencies import current_user
from app.media import save_image
from app.schemas import UserProfileResponse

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

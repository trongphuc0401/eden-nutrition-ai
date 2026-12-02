from __future__ import annotations

from typing import Annotated, Any

from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse, Response
from pydantic import AliasChoices, BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.services.auth_service import (
    AuthError,
    authenticate_user,
    change_user_password,
    get_user_profile,
    register_user,
    update_user_account,
    upsert_google_user,
    upsert_user_profile,
)


router = APIRouter(prefix="/v1/auth", tags=["auth"])

# Used when Google sign-in is not configured on a local machine, so the
# report flow stays usable without OAuth credentials. Never active in production.
LOCAL_DEV_USER = {
    "id": "local-dev",
    "username": None,
    "email": None,
    "name": "Local developer",
    "avatar_url": None,
    "has_password": False,
}

oauth = OAuth()
if settings.google_auth_enabled:
    oauth.register(
        name="google",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile"},
    )


class RegisterRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    username: str | None = Field(default=None, max_length=64)
    email: str | None = Field(default=None, max_length=255)
    password: str = Field(min_length=1, max_length=128)
    name: Annotated[
        str | None,
        Field(validation_alias=AliasChoices("name", "display_name"), max_length=255),
    ] = None


class LoginRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    account: Annotated[
        str,
        Field(validation_alias=AliasChoices("account", "username", "email"), min_length=1, max_length=255),
    ]
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str | None = Field(default=None, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)


class UpdateAccountRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: Annotated[
        str | None,
        Field(validation_alias=AliasChoices("name", "display_name"), max_length=255),
    ] = None
    email: str | None = Field(default=None, max_length=255)


class UserProfilePayload(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    age: int = Field(ge=18, le=100)
    gender: str = Field(min_length=1, max_length=50)
    heightCm: int = Field(validation_alias=AliasChoices("heightCm", "height_cm"), ge=100, le=250)
    weightKg: float = Field(validation_alias=AliasChoices("weightKg", "weight_kg"), gt=25, le=300)
    hometown: str = Field(default="", max_length=255)
    allergies: list[str] = Field(default_factory=list)
    dislikes: list[str] = Field(default_factory=list)
    preferences: list[str] = Field(default_factory=list)
    notes: str = Field(default="", max_length=500)
    activityLevel: str = Field(default="light", max_length=50)
    healthRestrictionStatus: str = Field(default="unknown", max_length=20)


def _raise_auth_http(error: AuthError) -> HTTPException:
    return HTTPException(
        status_code=error.status_code,
        detail={"code": error.code, "message": error.message},
    )


def _set_session_user(request: Request, user: dict[str, Any]) -> None:
    request.session.clear()
    request.session["user"] = user


def current_user(request: Request) -> dict[str, Any] | None:
    session_user = request.session.get("user")
    if session_user:
        return session_user
    if not settings.google_auth_enabled and not settings.is_production:
        return LOCAL_DEV_USER
    return None


def require_user(request: Request) -> dict[str, Any]:
    user = current_user(request)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "unauthenticated", "message": "Vui lòng đăng nhập để tiếp tục."},
        )
    return user


@router.get("/configuration")
def auth_configuration() -> dict[str, bool | str]:
    """Expose only public readiness, never OAuth secrets."""
    ready = settings.google_auth_enabled
    return {
        "google_enabled": ready,
        "password_enabled": True,
        "redirect_uri": settings.google_redirect_uri,
        "message": "Google OAuth is ready." if ready else "Google OAuth needs GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and SESSION_SECRET.",
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request) -> dict[str, Any]:
    try:
        user = register_user(
            username=payload.username,
            email=payload.email,
            password=payload.password,
            name=payload.name,
        )
    except AuthError as error:
        raise _raise_auth_http(error) from error
    _set_session_user(request, user)
    return {"user": user}


@router.post("/login")
def login(payload: LoginRequest, request: Request) -> dict[str, Any]:
    try:
        user = authenticate_user(account=payload.account, password=payload.password)
    except AuthError as error:
        raise _raise_auth_http(error) from error
    _set_session_user(request, user)
    return {"user": user}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    user: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    try:
        updated = change_user_password(
            user_id=user["id"],
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
    except AuthError as error:
        raise _raise_auth_http(error) from error
    _set_session_user(request, updated)
    return {"message": "Đã cập nhật mật khẩu.", "user": updated}


@router.patch("/me")
def update_me(
    payload: UpdateAccountRequest,
    request: Request,
    user: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    try:
        updated = update_user_account(
            user_id=user["id"],
            name=payload.name,
            email=payload.email,
        )
    except AuthError as error:
        raise _raise_auth_http(error) from error
    _set_session_user(request, updated)
    return {"user": updated}


@router.get("/google/login")
async def google_login(request: Request):
    if not settings.google_auth_enabled:
        raise HTTPException(status_code=503, detail="Google OAuth chưa được cấu hình.")
    return await oauth.google.authorize_redirect(request, settings.google_redirect_uri)


@router.get("/google/callback")
async def google_callback(request: Request) -> RedirectResponse:
    if not settings.google_auth_enabled:
        raise HTTPException(status_code=503, detail="Google OAuth chưa được cấu hình.")
    try:
        token = await oauth.google.authorize_access_token(request)
    except OAuthError:
        return RedirectResponse(f"{settings.frontend_url}/?auth_error=oauth", status_code=302)
    userinfo = token.get("userinfo") or {}
    if not userinfo.get("sub"):
        return RedirectResponse(f"{settings.frontend_url}/?auth_error=userinfo", status_code=302)
    try:
        user = upsert_google_user(userinfo)
    except SQLAlchemyError:
        return RedirectResponse(f"{settings.frontend_url}/?auth_error=database", status_code=302)
    _set_session_user(request, user)
    return RedirectResponse(f"{settings.frontend_url}/", status_code=302)


@router.get("/me")
def me(request: Request) -> dict[str, Any]:
    user = require_user(request)
    return {
        "user": user,
        "google_enabled": settings.google_auth_enabled,
        "password_enabled": True,
    }


@router.get("/profile")
def get_profile(user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    try:
        stored = get_user_profile(user["id"])
    except AuthError as error:
        raise _raise_auth_http(error) from error
    if stored is None:
        return {"completed": False, "profile": None}
    return stored


@router.put("/profile")
def save_profile(
    payload: UserProfilePayload,
    user: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    try:
        return upsert_user_profile(user_id=user["id"], data=payload.model_dump())
    except AuthError as error:
        raise _raise_auth_http(error) from error


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def logout(request: Request) -> Response:
    request.session.clear()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

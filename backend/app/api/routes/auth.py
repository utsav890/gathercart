from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit_action
from app.core.config import get_settings
from app.core.database import get_db
from app.core.redis_client import cache_store
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_reset_token,
    hash_password,
    verify_password,
)
from app.models.user import User, UserProfile
from app.schemas.auth import (
    AuthUserOut,
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserProfileUpdate,
)
from app.services.serializers import build_auth_user

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()
bearer_scheme = HTTPBearer(auto_error=False)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("auth_register", limit=20, window_seconds=60)),
):
    email_lower = payload.email.lower().strip()
    username_clean = payload.username.strip()

    existing_email = db.scalar(
        select(User).where(func.lower(User.email) == email_lower)
    )
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already registered. Please sign in instead or use a different email.",
        )

    existing_username = db.scalar(
        select(User).where(User.username.ilike(username_clean))
    )
    if existing_username:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This username is already taken. Please choose a different username.",
        )

    user = User(
        email=email_lower,
        username=username_clean,
        password_hash=hash_password(payload.password),
        role="user",
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        display_name=(payload.display_name or username_clean).strip(),
    )
    db.add(profile)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email or username is already registered.",
        ) from exc
    db.refresh(user)
    db.refresh(profile)

    access_token = create_access_token(user.id, user.role)
    refresh_token = create_refresh_token(user.id)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=build_auth_user(user, profile),
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("auth_login", limit=30, window_seconds=60)),
):
    ident = payload.identifier.strip()
    user = db.scalar(
        select(User).where(or_(User.email == ident.lower(), User.username.ilike(ident)))
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password.",
        )

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive.")

    if user.is_suspended:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is suspended.")

    profile = db.get(UserProfile, user.id)
    return TokenResponse(
        access_token=create_access_token(user.id, user.role),
        refresh_token=create_refresh_token(user.id),
        user=build_auth_user(user, profile),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token)
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token.") from exc

    if decoded.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type.")

    jti = decoded.get("jti")
    if jti and cache_store.exists(f"revoked_token:{jti}"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token has been revoked.")

    user = db.get(User, decoded.get("sub"))
    if not user or not user.is_active or user.is_suspended:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User unavailable.")

    profile = db.get(UserProfile, user.id)
    return TokenResponse(
        access_token=create_access_token(user.id, user.role),
        refresh_token=create_refresh_token(user.id),
        user=build_auth_user(user, profile),
    )


@router.post("/logout")
def logout(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
):
    if credentials and credentials.credentials:
        try:
            decoded = decode_token(credentials.credentials)
            jti = decoded.get("jti")
            if jti:
                cache_store.set_with_ttl(
                    f"revoked_token:{jti}",
                    current_user.id,
                    settings.access_token_expire_minutes * 60,
                )
        except jwt.PyJWTError:
            pass
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=AuthUserOut)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.get(UserProfile, current_user.id)
    return build_auth_user(current_user, profile)


@router.patch("/me/profile", response_model=AuthUserOut)
def update_my_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.get(UserProfile, current_user.id)
    if not profile:
        profile = UserProfile(user_id=current_user.id, display_name=current_user.username)
        db.add(profile)

    if payload.display_name is not None:
        profile.display_name = payload.display_name.strip()
    if payload.bio is not None:
        profile.bio = payload.bio.strip() or None
    if payload.avatar_url is not None:
        profile.avatar_url = payload.avatar_url.strip() or None
    if payload.location is not None:
        profile.location = payload.location.strip() or None
    if payload.is_private is not None:
        profile.is_private = payload.is_private

    db.commit()
    db.refresh(profile)
    return build_auth_user(current_user, profile)


@router.post("/password-reset/request")
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower().strip()))
    if not user:
        # Avoid account enumeration
        return {"message": "If an account exists for that email, a reset token has been generated."}

    token = generate_reset_token()
    user.reset_token = token
    user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
    db.commit()

    response = {"message": "If an account exists for that email, a reset token has been generated."}
    if settings.environment in {"development", "test"}:
        response["dev_reset_token"] = token
    return response


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirm, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.reset_token == payload.token))
    if not user or not user.reset_token_expires_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token.")

    expires_at = user.reset_token_expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if datetime.now(timezone.utc) > expires_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token has expired.")

    user.password_hash = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires_at = None
    db.commit()
    return {"message": "Password has been reset successfully."}

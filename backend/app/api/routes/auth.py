import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select

from app.api.dependencies import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models import Organization, User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _authenticate(db, email: str, password: str) -> User:
    user = db.execute(select(User).where(func.lower(User.email) == email.lower())).scalars().first()
    if not user or not verify_password(password, user.hashed_password) or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    return user


def _token(user: User) -> TokenResponse:
    settings = get_settings()
    return TokenResponse(access_token=create_access_token(str(user.id), user.role),
                         expires_in=settings.access_token_expire_minutes * 60, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: DbSession) -> TokenResponse:
    return _token(_authenticate(db, body.email, body.password))


@router.post("/token", response_model=TokenResponse, include_in_schema=True, summary="OAuth2 password flow (Swagger UI)")
def token(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession) -> TokenResponse:
    return _token(_authenticate(db, form.username, form.password))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: DbSession) -> TokenResponse:
    """Self-registration creates a read-only *viewer* account in the demo organization."""
    if not get_settings().allow_registration:
        raise HTTPException(status_code=403, detail="Registration is disabled")
    if not re.search(r"[A-Za-z]", body.password) or not re.search(r"\d", body.password):
        raise HTTPException(status_code=422, detail="Password must contain letters and numbers")
    if db.execute(select(User.id).where(func.lower(User.email) == body.email.lower())).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    org = db.execute(select(Organization).order_by(Organization.id)).scalars().first()
    if not org:
        raise HTTPException(status_code=503, detail="Demo organization not initialised; run the seed script")
    user = User(organization_id=org.id, email=body.email.lower(), full_name=body.full_name,
                hashed_password=hash_password(body.password), role="viewer")
    db.add(user)
    db.commit()
    return _token(user)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user

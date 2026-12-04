"""Shared FastAPI dependencies: DB session, authentication, authorization and analytics filters."""
from collections.abc import Callable
from datetime import date
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models import User
from app.services.analytics.filters import AnalyticsFilter, resolve_filter

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token", auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(db: DbSession, token: Annotated[str | None, Depends(oauth2_scheme)]) -> User:
    unauthorized = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated",
                                 headers={"WWW-Authenticate": "Bearer"})
    if not token:
        raise unauthorized
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Session expired", headers={"WWW-Authenticate": "Bearer"}) from None
    except jwt.PyJWTError:
        raise unauthorized from None
    user = db.get(User, int(payload.get("sub", 0)))
    if not user or not user.is_active:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: str) -> Callable[[User], User]:
    def checker(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions for this action")
        return user
    return checker


def analytics_filter(
    db: DbSession,
    start: Annotated[date | None, Query(description="Start date (inclusive). Defaults to 30 days before end.")] = None,
    end: Annotated[date | None, Query(description="End date (inclusive). Defaults to the latest date with data.")] = None,
    line_id: Annotated[int | None, Query()] = None,
    machine_id: Annotated[int | None, Query()] = None,
    shift: Annotated[int | None, Query(ge=1, le=3)] = None,
    category: Annotated[str | None, Query(max_length=60)] = None,
) -> AnalyticsFilter:
    return resolve_filter(db, start, end, line_id=line_id, machine_id=machine_id, shift=shift, category=category)


Filter = Annotated[AnalyticsFilter, Depends(analytics_filter)]


def filter_echo(f: AnalyticsFilter) -> dict:
    return {"start": f.start.isoformat(), "end": f.end.isoformat(), "line_id": f.line_id, "machine_id": f.machine_id,
            "shift": f.shift, "category": f.category, "days": f.days}


def date_filter(
    db: DbSession,
    start: Annotated[date | None, Query()] = None,
    end: Annotated[date | None, Query()] = None,
    shift: Annotated[int | None, Query(ge=1, le=3)] = None,
) -> AnalyticsFilter:
    """Date-only filter for routes that already identify a machine in the path."""
    return resolve_filter(db, start, end, shift=shift)


DateFilter = Annotated[AnalyticsFilter, Depends(date_filter)]

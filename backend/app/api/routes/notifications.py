from fastapi import APIRouter, HTTPException
from sqlalchemy import or_, select, update

from app.api.dependencies import CurrentUser, DbSession
from app.models import Notification

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _visible(user):
    return (Notification.organization_id == user.organization_id) & or_(Notification.user_id.is_(None), Notification.user_id == user.id)


@router.get("")
def list_notifications(db: DbSession, user: CurrentUser, unread_only: bool = False) -> dict:
    stmt = select(Notification).where(_visible(user))
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    rows = db.execute(stmt.order_by(Notification.is_read, Notification.id.desc()).limit(50)).scalars().all()
    unread = sum(1 for r in db.execute(select(Notification.id).where(_visible(user), Notification.is_read.is_(False))))
    return {"unread": unread, "rows": [{"id": n.id, "severity": n.severity, "title": n.title, "message": n.message, "link": n.link,
                                        "is_read": n.is_read, "created_at": n.created_at.isoformat()} for n in rows]}


@router.post("/{notification_id}/read")
def mark_read(notification_id: int, db: DbSession, user: CurrentUser) -> dict:
    n = db.execute(select(Notification).where(Notification.id == notification_id, _visible(user))).scalars().first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/read-all")
def mark_all_read(db: DbSession, user: CurrentUser) -> dict:
    result = db.execute(update(Notification).where(_visible(user), Notification.is_read.is_(False)).values(is_read=True))
    db.commit()
    return {"updated": result.rowcount}

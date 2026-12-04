"""Common analytical filter and date-range resolution."""
from dataclasses import dataclass, replace
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ProductionRecord


@dataclass(frozen=True)
class AnalyticsFilter:
    start: date
    end: date
    line_id: int | None = None
    machine_id: int | None = None
    shift: int | None = None
    category: str | None = None

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    def previous(self) -> "AnalyticsFilter":
        """Same-length window immediately before this one."""
        return replace(self, start=self.start - timedelta(days=self.days), end=self.start - timedelta(days=1))


def data_range(db: Session) -> tuple[date | None, date | None]:
    return db.execute(select(func.min(ProductionRecord.production_date), func.max(ProductionRecord.production_date))).one()


def resolve_filter(db: Session, start: date | None, end: date | None, **kwargs) -> AnalyticsFilter:
    lo, hi = data_range(db)
    hi = hi or date.today()
    lo = lo or hi
    end = end or hi
    start = start or max(lo, end - timedelta(days=29))
    if start > end:
        start, end = end, start
    return AnalyticsFilter(start=start, end=end, **{k: v for k, v in kwargs.items() if v not in (None, "")})

"""Page-based pagination used by every list endpoint.

Request:  GET /api/v1/projects?page=2&size=20
Response: {"items": [...], "total": 57, "page": 2, "size": 20, "pages": 3}
"""

import math
from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session


class PageParams(BaseModel):
    page: int = Field(1, ge=1, description="1-based page number")
    size: int = Field(20, ge=1, le=100, description="Items per page (max 100)")


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    size: int
    pages: int


def paginate(db: Session, stmt: Select[Any], params: PageParams) -> tuple[Sequence[Any], int]:
    """Run `stmt` for one page. Returns (rows, total_count).

    `stmt` must already include ordering, so pages are stable.
    """
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.scalars(stmt.limit(params.size).offset((params.page - 1) * params.size)).all()
    return rows, total


def build_page[T](items: list[T], total: int, params: PageParams) -> Page[T]:
    return Page[T](
        items=items,
        total=total,
        page=params.page,
        size=params.size,
        pages=math.ceil(total / params.size) if total else 0,
    )

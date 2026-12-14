"""Wear-history endpoints."""

from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.deps_items import get_owned_history_or_404
from app.models import Item, Outfit, User, WearLog, WearLogItem
from app.schemas.history import WearRequest

router = APIRouter(prefix="/history", tags=["history"])


@router.post("/wear", status_code=201)
def wear(
    payload: WearRequest,
    request_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Record one wear event using only owned items and outfits."""
    items = db.execute(
        select(Item).where(
            Item.user_id == request_user.id,
            Item.id.in_(payload.item_ids),
        )
    ).scalars().all()
    if {item.id for item in items} != set(payload.item_ids):
        raise HTTPException(status_code=404, detail="NOT_FOUND")

    if payload.outfit_id is not None:
        outfit = db.execute(
            select(Outfit).where(
                Outfit.id == payload.outfit_id,
                Outfit.user_id == request_user.id,
            )
        ).scalar_one_or_none()
        if outfit is None:
            raise HTTPException(status_code=404, detail="NOT_FOUND")
    else:
        outfit = None

    worn_on = payload.worn_on or datetime.now(UTC).date()
    if worn_on > datetime.now(UTC).date():
        raise HTTPException(status_code=422, detail="FUTURE_WEAR_DATE")
    log = WearLog(
        user_id=request_user.id,
        outfit_id=outfit.id if outfit else None,
        worn_on=worn_on,
    )
    db.add(log)
    db.flush()
    for item_id in dict.fromkeys(payload.item_ids):
        db.add(WearLogItem(wear_log_id=log.id, item_id=item_id))
    db.commit()
    db.refresh(log)
    return {
        "id": log.id,
        "user_id": log.user_id,
        "outfit_id": log.outfit_id,
        "item_ids": payload.item_ids,
        "worn_on": log.worn_on,
        "created_at": log.created_at,
    }


@router.get("")
def list_history(
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: Annotated[date | None, Query(alias="to")] = None,
    limit: int = 50,
    offset: int = 0,
    request_user: Annotated[User, Depends(get_current_user)] = None,
    db: Annotated[Session, Depends(get_db)] = None,
) -> dict:
    """Return newest-first owned wear history."""
    limit = min(max(limit, 1), 100)
    offset = max(offset, 0)
    statement = (
        select(WearLog)
        .where(WearLog.user_id == request_user.id)
        .order_by(WearLog.worn_on.desc(), WearLog.created_at.desc())
    )
    if from_ is not None:
        statement = statement.where(WearLog.worn_on >= from_)
    if to is not None:
        statement = statement.where(WearLog.worn_on <= to)
    total = len(db.execute(statement).scalars().all())
    logs = db.execute(statement.limit(limit).offset(offset)).scalars().all()
    result = []
    for log in logs:
        rows = db.execute(
            select(WearLogItem.item_id).where(WearLogItem.wear_log_id == log.id)
        ).all()
        result.append({
            "id": log.id,
            "outfit_id": log.outfit_id,
            "item_ids": [row.item_id for row in rows],
            "worn_on": log.worn_on,
            "created_at": log.created_at,
        })
    return {"history": result, "total": total, "limit": limit, "offset": offset}


@router.delete("/{history_id}", status_code=204)
def delete_history(
    history_id: int,
    request_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete one owned wear-history entry."""
    log = get_owned_history_or_404(db, request_user.id, history_id)
    db.delete(log)
    db.commit()

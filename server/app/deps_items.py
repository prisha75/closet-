"""Owned-resource lookup helpers."""

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Item, Outfit, WearLog


def get_owned_item_or_404(db: Session, user_id: int, item_id: int) -> Item:
    """Return only an item owned by the current user."""
    item = db.execute(
        select(Item).where(Item.id == item_id, Item.user_id == user_id)
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    return item


def get_owned_outfit_or_404(db: Session, user_id: int, outfit_id: int) -> Outfit:
    """Return only an outfit owned by the current user."""
    outfit = db.execute(
        select(Outfit).where(Outfit.id == outfit_id, Outfit.user_id == user_id)
    ).scalar_one_or_none()
    if outfit is None:
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    return outfit


def get_owned_history_or_404(db: Session, user_id: int, log_id: int) -> WearLog:
    """Return only a wear log owned by the current user."""
    log = db.execute(
        select(WearLog).where(WearLog.id == log_id, WearLog.user_id == user_id)
    ).scalar_one_or_none()
    if log is None:
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    return log

"""Account export and deletion endpoints."""

import json
import shutil
import tempfile
import zipfile
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.models import (
    Item,
    Outfit,
    OutfitItem,
    Preference,
    User,
    WearLog,
    WearLogItem,
)
from app.schemas.account import DeleteAccountRequest
from app.security import verify_password

router = APIRouter(prefix="/account", tags=["account"])


@router.get("/export")
def export_account(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> StreamingResponse:
    """Return a private ZIP containing account JSON and user images."""
    items = db.execute(select(Item).where(Item.user_id == user.id)).scalars().all()
    outfits = db.execute(select(Outfit).where(Outfit.user_id == user.id)).scalars().all()
    wear_logs = db.execute(select(WearLog).where(WearLog.user_id == user.id)).scalars().all()
    preference = db.execute(
        select(Preference).where(Preference.user_id == user.id)
    ).scalar_one_or_none()

    outfit_ids = [outfit.id for outfit in outfits]
    wear_ids = [wear_log.id for wear_log in wear_logs]
    outfit_items = (
        db.execute(select(OutfitItem).where(OutfitItem.outfit_id.in_(outfit_ids))).scalars().all()
        if outfit_ids
        else []
    )
    wear_items = (
        db.execute(select(WearLogItem).where(WearLogItem.wear_log_id.in_(wear_ids))).scalars().all()
        if wear_ids
        else []
    )

    data = {
        "user": {
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
            "created_at": user.created_at.isoformat(),
        },
        "preferences": preference.data if preference else None,
        "items": [
            {
                "id": item.id,
                "client_ref": item.client_ref,
                "category": item.category,
                "sub_type": item.sub_type,
                "main_colour": item.main_colour,
                "secondary_colour": item.secondary_colour,
                "pattern": item.pattern,
                "formality": item.formality,
                "season": item.season,
                "warmth": item.warmth,
                "waterproof": item.waterproof,
                "metal_tone": item.metal_tone,
                "in_laundry": item.in_laundry,
                "notes": item.notes,
            }
            for item in items
        ],
        "outfits": [
            {
                "id": outfit.id,
                "name": outfit.name,
                "occasion": outfit.occasion,
                "weather_snapshot": outfit.weather_snapshot,
                "score": outfit.score,
                "explanation": outfit.explanation,
                "created_at": outfit.created_at.isoformat(),
            }
            for outfit in outfits
        ],
        "outfit_items": [
            {"outfit_id": row.outfit_id, "item_id": row.item_id, "slot": row.slot}
            for row in outfit_items
        ],
        "wear_logs": [
            {
                "id": row.id,
                "outfit_id": row.outfit_id,
                "worn_on": row.worn_on.isoformat(),
                "created_at": row.created_at.isoformat(),
            }
            for row in wear_logs
        ],
        "wear_log_items": [
            {"wear_log_id": row.wear_log_id, "item_id": row.item_id}
            for row in wear_items
        ],
    }

    spool = tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024, mode="w+b")
    with zipfile.ZipFile(spool, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("data.json", json.dumps(data, ensure_ascii=False, indent=2))
        for item in items:
            image_path = settings.storage_path / item.image_path
            if image_path.is_file():
                archive.write(image_path, f"images/{item.id}.jpg")
            thumb_path = settings.storage_path / item.thumb_path
            if thumb_path.is_file():
                archive.write(thumb_path, f"images/{item.id}_thumb.jpg")
    spool.seek(0)

    return StreamingResponse(
        spool,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename=closetmuse-{user.id}.zip"},
    )


@router.delete("", status_code=204)
def delete_account(
    payload: DeleteAccountRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete the account, all database rows and private image files."""
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="INVALID_CREDENTIALS")

    user_folder = settings.storage_path / "users" / str(user.id)
    db.delete(user)
    db.commit()
    if user_folder.exists():
        shutil.rmtree(user_folder)

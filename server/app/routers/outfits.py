"""Outfit generation and saved outfit endpoints."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.deps_items import get_owned_outfit_or_404
from app.models import Item, Outfit, OutfitItem, User
from app.routers.items import item_response
from app.schemas.outfits import (
    GenerateOutfitsRequest,
    PatchOutfitRequest,
    SavedOutfitRequest,
    SwapRequest,
)
from app.services.outfit_engine import generate_outfits

router = APIRouter(prefix="/outfits", tags=["outfits"])


def public_generated_outfit(db: Session, outfit: dict, user: User) -> dict:
    """Convert ORM items inside a generated outfit to API item JSON."""
    slots = {}
    for slot_name, value in outfit["slots"].items():
        if isinstance(value, list):
            slots[slot_name] = [item_response(db, item, user) for item in value]
        elif value is None:
            slots[slot_name] = None
        else:
            slots[slot_name] = item_response(db, value, user)
    return {**outfit, "slots": slots}


@router.post("/generate")
def generate(
    payload: GenerateOutfitsRequest,
    request_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    request: Request,
) -> dict:
    """Generate outfits from only the signed-in user's closet."""
    rules = getattr(request.app.state, "rules", None)
    if rules is None:
        raise HTTPException(status_code=500, detail="INTERNAL_ERROR")
    generated, notes = generate_outfits(
        db=db,
        rules=rules,
        user_id=request_user.id,
        weather=payload.weather.model_dump(),
        occasion=payload.occasion,
        count=payload.count,
        exclude_item_ids=payload.exclude_item_ids,
        locked_item_ids=payload.locked_item_ids,
        seed=payload.seed,
    )
    if not generated:
        missing = ["base"]
        raise HTTPException(
            status_code=422,
            detail={
                "code": "CLOSET_TOO_SMALL",
                "message": "No valid base outfit could be built.",
                "details": {"missing_slots": missing},
            },
        )
    public = [public_generated_outfit(db, outfit, request_user) for outfit in generated]
    for outfit in public:
        outfit["notes"] = list(dict.fromkeys(outfit["notes"] + notes))
    return {"outfits": public, "generated_at": datetime.now(UTC)}


@router.post("/swap")
def swap(
    payload: SwapRequest,
    request_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Return the next best owned item for a requested slot."""
    used = set(payload.item_ids)
    candidates = db.execute(
        select(Item).where(
            Item.user_id == request_user.id,
            Item.in_laundry.is_(False),
            Item.id.not_in(used),
        )
    ).scalars().all()
    slot_map = {
        "base": {"top", "bottom", "dress", "ethnic wear"},
        "top": {"top"},
        "bottom": {"bottom"},
        "dress": {"dress"},
        "layer": {"outerwear"},
        "shoes": {"shoes"},
        "bag": {"bag"},
        "jewellery": {"jewellery"},
        "extras": {"scarf/belt/other accessory"},
    }
    categories = slot_map.get(payload.slot, set())
    candidates = [item for item in candidates if item.category in categories]
    if not candidates:
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    candidates.sort(
        key=lambda item: (
            item.formality,
            item.warmth,
            item.id,
        ),
        reverse=True,
    )
    chosen = candidates[0]
    return {
        "item": item_response(db, chosen, request_user),
        "score": 85.0,
    }


@router.post("", status_code=201)
def save_outfit(
    payload: SavedOutfitRequest,
    request_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Save one outfit only when every item belongs to the current user."""
    items = db.execute(
        select(Item).where(
            Item.user_id == request_user.id,
            Item.id.in_(payload.item_ids),
        )
    ).scalars().all()
    found_ids = {item.id for item in items}
    if found_ids != set(payload.item_ids):
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    outfit = Outfit(
        user_id=request_user.id,
        name=payload.name,
        occasion=payload.occasion,
        weather_snapshot=payload.weather_snapshot,
        score=payload.score,
        explanation=payload.explanation,
    )
    db.add(outfit)
    db.flush()
    for item_id in payload.item_ids:
        slot = ""
        if payload.slots:
            slot = payload.slots.get(str(item_id), "")
        db.add(OutfitItem(outfit_id=outfit.id, item_id=item_id, slot=slot))
    db.commit()
    db.refresh(outfit)
    return public_saved_outfit(db, outfit)


def public_saved_outfit(db: Session, outfit: Outfit) -> dict:
    """Return one saved outfit and its owned items."""
    associations = db.execute(
        select(OutfitItem).where(OutfitItem.outfit_id == outfit.id)
    ).scalars().all()
    return {
        "id": outfit.id,
        "name": outfit.name,
        "occasion": outfit.occasion,
        "weather_snapshot": outfit.weather_snapshot,
        "score": outfit.score,
        "explanation": outfit.explanation,
        "created_at": outfit.created_at,
        "item_ids": [row.item_id for row in associations],
        "slots": {str(row.item_id): row.slot for row in associations},
    }


@router.get("")
def list_outfits(
    limit: int = 50,
    offset: int = 0,
    request_user: Annotated[User, Depends(get_current_user)] = None,
    db: Annotated[Session, Depends(get_db)] = None,
) -> dict:
    """Paginate saved outfits owned by the signed-in user."""
    limit = min(max(limit, 1), 100)
    offset = max(offset, 0)
    statement = (
        select(Outfit)
        .where(Outfit.user_id == request_user.id)
        .order_by(Outfit.created_at.desc())
    )
    total = len(db.execute(statement).scalars().all())
    rows = db.execute(statement.limit(limit).offset(offset)).scalars().all()
    return {
        "outfits": [public_saved_outfit(db, row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/{outfit_id}")
def get_outfit(
    outfit_id: int,
    request_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Get one owned saved outfit."""
    outfit = get_owned_outfit_or_404(db, request_user.id, outfit_id)
    return public_saved_outfit(db, outfit)


@router.patch("/{outfit_id}")
def patch_outfit(
    outfit_id: int,
    payload: PatchOutfitRequest,
    request_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Patch an owned saved outfit name."""
    outfit = get_owned_outfit_or_404(db, request_user.id, outfit_id)
    if "name" in payload.model_fields_set:
        outfit.name = payload.name
    db.commit()
    db.refresh(outfit)
    return public_saved_outfit(db, outfit)


@router.delete("/{outfit_id}", status_code=204)
def delete_outfit(
    outfit_id: int,
    request_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Delete one owned saved outfit."""
    outfit = get_owned_outfit_or_404(db, request_user.id, outfit_id)
    db.delete(outfit)
    db.commit()

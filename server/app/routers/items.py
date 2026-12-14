"""Clothing item and private image endpoints."""

from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.deps_items import get_owned_item_or_404
from app.models import Item, Outfit, OutfitItem, User
from app.schemas.items import (
    CATEGORIES,
    COLOURS,
    METALS,
    PATTERNS,
    SEASONS,
    SUB_TYPES,
    ItemPatch,
    ItemResponse,
    ItemTags,
)
from app.security import create_image_token, decode_image_token
from app.services.image_service import process_upload, read_upload_limited

router = APIRouter(prefix="/items", tags=["items"])


def item_response(db: Session, item: Item, user: User) -> dict[str, object]:
    """Build a public item response and signed image URLs."""
    full_token = create_image_token(user.id, item.id)
    thumb_token = create_image_token(user.id, item.id)
    base = settings.public_base_url.rstrip("/")
    return {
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
        "created_at": item.created_at,
        "updated_at": item.updated_at,
        "image_url": f"{base}/api/v1/items/{item.id}/image?t={full_token}&size=full",
        "thumb_url": f"{base}/api/v1/items/{item.id}/image?t={thumb_token}&size=thumb",
    }


@router.post("", status_code=201, response_model=ItemResponse)
async def upload_item(
    image: Annotated[UploadFile, File()],
    tags: Annotated[str, Form()],
    client_ref: Annotated[str | None, Form()] = None,
    db: Annotated[Session, Depends(get_db)] = None,
    user: Annotated[User, Depends(get_current_user)] = None,
) -> dict[str, object]:
    """Validate tags, process an image and create or return an owned item."""
    if client_ref is not None:
        client_ref = client_ref.strip()[:64] or None
        if client_ref:
            existing = db.execute(
                select(Item).where(
                    Item.user_id == user.id,
                    Item.client_ref == client_ref,
                )
            ).scalar_one_or_none()
            if existing is not None:
                return item_response(db, existing, user)

    try:
        parsed = ItemTags.model_validate_json(tags)
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "VALIDATION_ERROR", "message": str(exc)},
        ) from None

    try:
        image_bytes = await read_upload_limited(image)
        full_path, thumb_path = process_upload(user.id, image_bytes)
    except ValueError as exc:
        codes = {
            "UPLOAD_TOO_LARGE": ("UPLOAD_TOO_LARGE", "The uploaded file is too large."),
            "EMPTY_IMAGE": ("EMPTY_IMAGE", "No image bytes were received."),
            "INVALID_IMAGE": ("INVALID_IMAGE", "The file is not a real JPEG, PNG or WebP."),
            "IMAGE_TOO_LARGE": ("IMAGE_TOO_LARGE", "The image dimensions exceed the allowed size."),
        }
        code, message = codes.get(str(exc), ("INVALID_IMAGE", "The image could not be processed."))
        raise HTTPException(
            status_code=422 if code != "UPLOAD_TOO_LARGE" else 413,
            detail=message,
        ) from None

    storage_root = settings.storage_path
    item = Item(
        user_id=user.id,
        client_ref=client_ref,
        image_path=str(full_path.relative_to(storage_root).as_posix()),
        thumb_path=str(thumb_path.relative_to(storage_root).as_posix()),
        category=parsed.category,
        sub_type=parsed.sub_type,
        main_colour=parsed.main_colour,
        secondary_colour=parsed.secondary_colour,
        pattern=parsed.pattern,
        formality=parsed.formality,
        season=parsed.season,
        warmth=parsed.warmth,
        waterproof=parsed.waterproof,
        metal_tone=parsed.metal_tone,
        in_laundry=parsed.in_laundry,
        notes=parsed.notes,
    )
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        full_path.unlink(missing_ok=True)
        thumb_path.unlink(missing_ok=True)
        raise HTTPException(status_code=409, detail="CONFLICT") from None
    db.refresh(item)
    return item_response(db, item, user)


@router.get("", response_model=dict)
def list_items(
    category: str | None = None,
    sub_type: str | None = None,
    colour: str | None = None,
    season: str | None = None,
    pattern: str | None = None,
    formality_min: int | None = Query(default=None, ge=1, le=5),
    formality_max: int | None = Query(default=None, ge=1, le=5),
    in_laundry: bool | None = None,
    q: str | None = None,
    sort: str = "created_desc",
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Annotated[Session, Depends(get_db)] = None,
    user: Annotated[User, Depends(get_current_user)] = None,
) -> dict[str, object]:
    """List only the signed-in user's items with optional filters."""
    statement = select(Item).where(Item.user_id == user.id)
    if category:
        statement = statement.where(Item.category == category)
    if sub_type:
        statement = statement.where(Item.sub_type == sub_type)
    if colour:
        statement = statement.where(
            (Item.main_colour == colour) | (Item.secondary_colour == colour)
        )
    if season:
        statement = statement.where(Item.season.contains(season))
    if pattern:
        statement = statement.where(Item.pattern == pattern)
    if formality_min is not None:
        statement = statement.where(Item.formality >= formality_min)
    if formality_max is not None:
        statement = statement.where(Item.formality <= formality_max)
    if in_laundry is not None:
        statement = statement.where(Item.in_laundry == in_laundry)
    if q:
        search = f"%{q.lower()}%"
        statement = statement.where(
            (Item.notes.ilike(search))
            | (Item.category.ilike(search))
            | (Item.sub_type.ilike(search))
        )
    if sort == "created_asc":
        statement = statement.order_by(Item.created_at.asc())
    elif sort == "category":
        statement = statement.order_by(Item.category.asc(), Item.created_at.desc())
    else:
        statement = statement.order_by(Item.created_at.desc())

    total = len(db.execute(statement).scalars().all())
    rows = db.execute(statement.limit(limit).offset(offset)).scalars().all()
    return {
        "items": [item_response(db, item, user) for item in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/{item_id}", response_model=ItemResponse)
def get_item(
    item_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> dict[str, object]:
    """Get one owned item."""
    item = get_owned_item_or_404(db, user.id, item_id)
    return item_response(db, item, user)


@router.patch("/{item_id}", response_model=ItemResponse)
def patch_item(
    item_id: int,
    payload: ItemPatch,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> dict[str, object]:
    """Patch allowed tag fields on one owned item."""
    item = get_owned_item_or_404(db, user.id, item_id)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if field == "category" and value not in CATEGORIES:
            raise HTTPException(status_code=422, detail="Unknown category")
        if field == "sub_type" and value not in SUB_TYPES:
            raise HTTPException(status_code=422, detail="Unknown sub_type")
        if field == "main_colour" and value not in COLOURS:
            raise HTTPException(status_code=422, detail="Unknown colour")
        if field == "secondary_colour" and value not in COLOURS:
            raise HTTPException(status_code=422, detail="Unknown colour")
        if field == "pattern" and value not in PATTERNS:
            raise HTTPException(status_code=422, detail="Unknown pattern")
        if field == "season" and any(season not in SEASONS for season in value):
            raise HTTPException(status_code=422, detail="Unknown season")
        if field == "metal_tone" and value not in METALS:
            raise HTTPException(status_code=422, detail="Unknown metal_tone")
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return item_response(db, item, user)


@router.delete("/{item_id}", status_code=204)
def delete_item(
    item_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> None:
    """Delete an owned item and prune saved outfits left without items."""
    item = get_owned_item_or_404(db, user.id, item_id)
    full_path = settings.storage_path / item.image_path
    thumb_path = settings.storage_path / item.thumb_path
    db.delete(item)
    db.commit()

    empty_ids = [
        outfit.id
        for outfit in db.execute(
            select(Outfit).where(Outfit.user_id == user.id)
        ).scalars()
        if db.execute(
            select(OutfitItem).where(OutfitItem.outfit_id == outfit.id)
        ).first() is None
    ]
    for outfit_id in empty_ids:
        empty = db.get(Outfit, outfit_id)
        if empty is not None:
            db.delete(empty)
    db.commit()

    full_path.unlink(missing_ok=True)
    thumb_path.unlink(missing_ok=True)
    return None


@router.get("/{item_id}/image")
def get_item_image(
    item_id: int,
    t: str,
    size: str = "full",
    db: Annotated[Session, Depends(get_db)] = None,
) -> FileResponse:
    """Serve one private image using only the signed URL token."""
    if size not in {"full", "thumb"}:
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    try:
        payload = jwt.decode(
            t,
            settings.secret_key,
            algorithms=["HS256"],
            options={"require": ["typ", "uid", "iid", "exp"]},
        )
        if payload.get("typ") != "img":
            raise jwt.InvalidTokenError("Wrong token type")
        user_id = int(str(payload["uid"]))
        decode_image_token(t, item_id, user_id)
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="INVALID_IMAGE_TOKEN") from None
    except (KeyError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="INVALID_IMAGE_TOKEN") from None
    item = get_owned_item_or_404(db, user_id, item_id)

    relative = item.thumb_path if size == "thumb" else item.image_path
    path = settings.storage_path / relative
    if not path.is_file():
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=300"},
    )

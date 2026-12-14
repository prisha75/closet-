"""Per-account style preferences."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import Preference, User
from app.schemas.preferences import Preferences

router = APIRouter(prefix="/preferences", tags=["preferences"])


DEFAULT_PREFERENCES = {
    "favourite_colours": [],
    "avoid_colours": [],
    "styles": [],
    "comfort": {
        "loose_fits": False,
        "modest_coverage": False,
        "no_heels": False,
        "comfortable_shoes": False,
        "light_layers": False,
    },
    "metal_tone": "none",
    "units": "metric",
    "default_location": None,
}


@router.get("")
def get_preferences(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    """Return saved preferences or non-persisted defaults."""
    preference = db.execute(
        select(Preference).where(Preference.user_id == user.id)
    ).scalar_one_or_none()
    if preference is None:
        Preferences.model_validate(DEFAULT_PREFERENCES)
        return {"data": DEFAULT_PREFERENCES, "updated_at": None}
    Preferences.model_validate(preference.data)
    return {"data": preference.data, "updated_at": preference.updated_at}


@router.put("")
def put_preferences(
    payload: Preferences,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    """Replace validated preferences for the signed-in user."""
    preference = db.execute(
        select(Preference).where(Preference.user_id == user.id)
    ).scalar_one_or_none()
    data = payload.model_dump(mode="json")
    if preference is None:
        preference = Preference(user_id=user.id, data=data)
        db.add(preference)
    else:
        preference.data = data
        preference.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(preference)
    return {"data": preference.data, "updated_at": preference.updated_at}

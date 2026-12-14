"""Pydantic schemas for wear history."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class WearRequest(BaseModel):
    """Record an outfit or clothing-item wear event."""

    model_config = ConfigDict(extra="forbid")

    item_ids: list[int] = Field(min_length=1)
    outfit_id: int | None = None
    worn_on: date | None = None

"""Pydantic schemas for generated and saved outfits."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class WeatherProfile(BaseModel):
    """Weather values used for outfit generation."""

    model_config = ConfigDict(extra="forbid")

    temp_c: float = Field(ge=-100, le=100)
    feels_like_c: float = Field(ge=-100, le=100)
    condition: str = Field(max_length=120)
    rain_chance_pct: float = Field(ge=0, le=100)
    wind_kmh: float = Field(ge=0, le=400)
    uv_index: float = Field(ge=0, le=20)
    humidity_pct: float = Field(ge=0, le=100)


class GenerateOutfitsRequest(BaseModel):
    """Server outfit generation request."""

    model_config = ConfigDict(extra="forbid")

    weather: WeatherProfile
    occasion: str
    time_of_day: str | None = None
    count: int = Field(default=3, ge=1, le=5)
    exclude_item_ids: list[int] = Field(default_factory=list)
    locked_item_ids: list[int] = Field(default_factory=list)
    seed: int | None = None


class SwapRequest(BaseModel):
    """Request the next best item for one outfit slot."""

    model_config = ConfigDict(extra="forbid")

    item_ids: list[int]
    slot: str
    occasion: str
    weather: WeatherProfile
    seed: int | None = None


class SavedOutfitRequest(BaseModel):
    """Save a generated outfit."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=80)
    occasion: str
    item_ids: list[int] = Field(min_length=1)
    slots: dict[str, str] | None = None
    score: float | None = Field(default=None, ge=0, le=100)
    explanation: str | None = None
    weather_snapshot: dict[str, object] | None = None


class PatchOutfitRequest(BaseModel):
    """Patch the editable fields of a saved outfit."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=80)


class GeneratedOutfit(BaseModel):
    """One generated outfit."""

    temp_id: str
    score: float
    breakdown: dict[str, float]
    slots: dict[str, object]
    explanation: str
    notes: list[str]


class GenerateOutfitsResponse(BaseModel):
    """Generated outfit collection."""

    outfits: list[GeneratedOutfit]
    generated_at: datetime

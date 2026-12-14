"""Strict Pydantic schemas for saved style preferences."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import ORMModel

COLOURS = {
    "black", "white", "cream", "beige", "brown", "grey", "navy", "blue",
    "green", "sage", "red", "pink", "blush", "orange", "yellow", "purple",
    "multi",
}
STYLES = {
    "casual", "classy", "minimal", "streetwear", "ethnic/traditional",
    "sporty", "boho",
}
COMFORT_FLAGS = {
    "loose fits", "modest coverage", "no heels", "comfortable shoes",
    "light layers",
}
METALS = {"gold", "silver", "rose gold", "none"}


class DefaultLocation(BaseModel):
    """A user-saved default location."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Comfort(BaseModel):
    """Comfort preference flags."""

    model_config = ConfigDict(extra="forbid")

    loose_fits: bool = False
    modest_coverage: bool = False
    no_heels: bool = False
    comfortable_shoes: bool = False
    light_layers: bool = False


class Preferences(BaseModel):
    """Validated full preference document."""

    model_config = ConfigDict(extra="forbid")

    favourite_colours: list[str] = Field(default_factory=list)
    avoid_colours: list[str] = Field(default_factory=list)
    styles: list[str] = Field(default_factory=list)
    comfort: Comfort = Field(default_factory=Comfort)
    metal_tone: str = "none"
    units: str = "metric"
    default_location: DefaultLocation | None = None

    @field_validator("favourite_colours", "avoid_colours")
    @classmethod
    def validate_colours(cls, value: list[str]) -> list[str]:
        """Reject unknown colour names and duplicates."""
        if any(colour not in COLOURS for colour in value):
            raise ValueError("Unknown favourite or avoid colour")
        if len(value) != len(set(value)):
            raise ValueError("Colours must not contain duplicates")
        return value

    @field_validator("styles")
    @classmethod
    def validate_styles(cls, value: list[str]) -> list[str]:
        """Reject unknown styles and duplicates."""
        if any(style not in STYLES for style in value):
            raise ValueError("Unknown style")
        if len(value) != len(set(value)):
            raise ValueError("Styles must not contain duplicates")
        return value

    @field_validator("metal_tone")
    @classmethod
    def validate_metal(cls, value: str) -> str:
        """Reject unknown metal-tone values."""
        if value not in METALS:
            raise ValueError("Unknown metal tone")
        return value

    @field_validator("units")
    @classmethod
    def validate_units(cls, value: str) -> str:
        """Allow only metric or imperial units."""
        if value not in {"metric", "imperial"}:
            raise ValueError("units must be metric or imperial")
        return value


class PreferenceResponse(ORMModel):
    """Saved preference record."""

    data: dict[str, object]
    updated_at: datetime

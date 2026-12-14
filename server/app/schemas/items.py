"""Pydantic schemas for clothing items."""

from datetime import datetime

from pydantic import ConfigDict, Field, field_validator

from app.schemas.common import ORMModel

SUB_TYPES = {
    "t-shirt", "shirt", "blouse", "sweater", "jeans", "trousers", "skirt",
    "dress", "kurta", "ethnic set", "jacket", "coat", "raincoat",
    "sneakers", "flats", "heels", "boots", "sandals", "tote", "handbag",
    "backpack", "earrings", "necklace", "bracelet", "ring", "scarf", "belt",
    "other", "small hoops", "stud earrings", "simple chain",
}
CATEGORIES = {
    "top", "bottom", "dress", "ethnic wear", "outerwear", "shoes", "bag",
    "jewellery", "scarf/belt/other accessory",
}
COLOURS = {
    "black", "white", "cream", "beige", "brown", "grey", "navy", "blue",
    "green", "sage", "red", "pink", "blush", "orange", "yellow", "purple",
    "multi",
}
PATTERNS = {"solid", "striped", "floral", "checked", "printed"}
SEASONS = {"summer", "monsoon", "winter", "all"}
METALS = {"gold", "silver", "rose gold", "none"}


class ItemTags(ORMModel):
    """Validated clothing tags sent by the client."""

    model_config = ConfigDict(extra="forbid", from_attributes=True, populate_by_name=True)

    category: str
    sub_type: str = Field(alias="subType")
    main_colour: str = Field(alias="color")
    secondary_colour: str | None = Field(default=None, alias="secondaryColor")
    pattern: str
    formality: int = Field(ge=1, le=5)
    season: list[str] | str
    warmth: int = Field(ge=1, le=5)
    waterproof: bool
    metal_tone: str | None = Field(default=None, alias="metalTone")
    in_laundry: bool = Field(default=False, alias="laundry")
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        """Validate an exact category enum value."""
        if value not in CATEGORIES:
            raise ValueError("Unknown category")
        return value

    @field_validator("sub_type")
    @classmethod
    def validate_sub_type(cls, value: str) -> str:
        """Validate an exact sub-type enum value."""
        if value not in SUB_TYPES:
            raise ValueError("Unknown sub_type")
        return value

    @field_validator("main_colour", "secondary_colour")
    @classmethod
    def validate_colour(cls, value: str | None) -> str | None:
        """Validate exact colour enum values."""
        if value is not None and value not in COLOURS:
            raise ValueError("Unknown colour")
        return value or None

    @field_validator("pattern")
    @classmethod
    def validate_pattern(cls, value: str) -> str:
        """Validate an exact pattern enum value."""
        if value not in PATTERNS:
            raise ValueError("Unknown pattern")
        return value

    @field_validator("season")
    @classmethod
    def validate_season(cls, value: list[str] | str) -> list[str]:
        """Normalize season strings and validate every season."""
        values = [value] if isinstance(value, str) else value
        if not values or any(season not in SEASONS for season in values):
            raise ValueError("Unknown season")
        return list(dict.fromkeys(values))

    @field_validator("metal_tone")
    @classmethod
    def validate_metal(cls, value: str | None) -> str | None:
        """Validate an exact metal-tone enum value."""
        if value is not None and value not in METALS:
            raise ValueError("Unknown metal_tone")
        return value


class ItemPatch(ORMModel):
    """Optional item tag fields that may be changed."""

    model_config = ConfigDict(extra="forbid")

    category: str | None = None
    sub_type: str | None = None
    main_colour: str | None = None
    secondary_colour: str | None = None
    pattern: str | None = None
    formality: int | None = Field(default=None, ge=1, le=5)
    season: list[str] | None = None
    warmth: int | None = Field(default=None, ge=1, le=5)
    waterproof: bool | None = None
    metal_tone: str | None = None
    in_laundry: bool | None = None
    notes: str | None = Field(default=None, max_length=500)


class ItemResponse(ORMModel):
    """Public item response with signed image URLs."""

    id: int
    client_ref: str | None
    category: str
    sub_type: str
    main_colour: str
    secondary_colour: str | None
    pattern: str
    formality: int
    season: list[str]
    warmth: int
    waterproof: bool
    metal_tone: str | None
    in_laundry: bool
    notes: str | None
    created_at: datetime
    updated_at: datetime
    image_url: str
    thumb_url: str

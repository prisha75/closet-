"""Load and validate the shared outfit rules file once at startup."""

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TemperatureBand(BaseModel):
    """One weather temperature band."""

    key: str
    min_c: float
    max_c: float
    target_warmth: list[float]
    needs_layer: bool


class OccasionRules(BaseModel):
    """Rules for one occasion."""

    label: str = ""
    formality: list[int]
    bag_sub_types: list[str] = Field(default_factory=list)
    shoe_sub_types_allowed: list[str] = Field(default_factory=list)

    @field_validator("formality")
    @classmethod
    def validate_formality(cls, value: list[int]) -> list[int]:
        """Require a two-value formality range from 1 through 5."""
        if len(value) != 2 or not all(1 <= number <= 5 for number in value):
            raise ValueError("formality must contain two values from 1 through 5")
        return value


class Rules(BaseModel):
    """Validated shared outfit rules."""

    model_config = ConfigDict(extra="allow")

    temperature_bands: list[TemperatureBand]
    occasions: dict[str, OccasionRules]
    colour_palette: dict[str, dict[str, Any]]
    weights: dict[str, float]
    slot_map: dict[str, str]
    style_profiles: dict[str, dict[str, list[str]]] = Field(default_factory=dict)
    comfort_flags: dict[str, dict[str, list[str]]] = Field(default_factory=dict)
    rain_unsuitable_sub_types: list[str] = Field(default_factory=list)
    wind_sensitive_sub_types: list[str] = Field(default_factory=list)
    weather_extras: dict[str, list[str]] = Field(default_factory=dict)
    jewellery_statement_by_sub_type: dict[str, int] = Field(default_factory=dict)
    variety: dict[str, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_weights(self) -> "Rules":
        """Require exactly 100 total scoring weight."""
        if round(sum(self.weights.values()), 6) != 100:
            raise ValueError("weights must sum to 100")
        return self


def load_rules(path: Path) -> Rules:
    """Load JSON rules and report the exact invalid key."""
    try:
        with path.open("r", encoding="utf-8") as rules_file:
            payload = json.load(rules_file)
        return Rules.model_validate(payload)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid rules.json JSON at line {exc.lineno}: {exc.msg}") from exc
    except Exception as exc:
        raise RuntimeError(f"Invalid rules.json: {exc}") from exc

"""Shared Pydantic schemas."""

from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    """Base model for converting SQLAlchemy objects."""

    model_config = ConfigDict(from_attributes=True)

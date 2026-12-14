"""Pydantic schemas for account operations."""

from pydantic import BaseModel, ConfigDict


class DeleteAccountRequest(BaseModel):
    """Password confirmation required to delete an account."""

    model_config = ConfigDict(extra="forbid")

    password: str

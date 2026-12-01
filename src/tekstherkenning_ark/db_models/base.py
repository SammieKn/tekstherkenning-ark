from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel as PydanticBaseModel
from sqlalchemy import JSON
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.types import TypeDecorator


class Base(DeclarativeBase):
    """Declarative base shared by all database models."""


class JSONValue(TypeDecorator[Any]):
    """JSON storage type that normalizes enums and Pydantic models."""

    impl = JSON
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Dialect) -> Any:
        """Convert nested enums and Pydantic models to JSON-compatible values."""
        if isinstance(value, Enum):
            return self.process_bind_param(value.value, dialect)
        if isinstance(value, PydanticBaseModel):
            return self.process_bind_param(value.model_dump(mode="json"), dialect)
        if isinstance(value, dict):
            return {key: self.process_bind_param(item, dialect) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [self.process_bind_param(item, dialect) for item in value]
        return value

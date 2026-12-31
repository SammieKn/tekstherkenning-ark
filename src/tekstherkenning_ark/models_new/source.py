from pydantic import BaseModel, ConfigDict, Field


class SourceModel(BaseModel):
    """A flat record with its owning rak and optional rakdeel identifier."""

    model_config = ConfigDict(extra="allow")

    rak_id: str = Field(min_length=1)
    rakdeel_name: str | None = None

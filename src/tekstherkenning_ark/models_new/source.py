from pydantic import BaseModel, ConfigDict, Field, model_validator


def without_computed_values(model: type[BaseModel], data: object) -> object:
    """Drop serialized computed values so they are not stored as extra fields.

    Parameters
    ----------
    model : type[BaseModel]
        Model being validated.
    data : object
        Validation input.

    Returns
    -------
    object
        The input without computed field names.
    """
    if not isinstance(data, dict):
        return data
    return {key: value for key, value in data.items() if key not in model.model_computed_fields}


class SourceModel(BaseModel):
    """A flat record with its owning rak and optional rakdeel identifier."""

    model_config = ConfigDict(extra="allow")

    rak_id: str = Field(min_length=1)
    rakdeel_name: str | None = None

    @model_validator(mode="before")
    @classmethod
    def drop_computed_values(cls, data: object) -> object:
        """Ignore computed values from serialized input."""
        return without_computed_values(cls, data)

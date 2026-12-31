"""Back-reference from records to their Rak, used by computed fields."""

from typing import TYPE_CHECKING, TypeVar

from pydantic import PrivateAttr

from tekstherkenning_ark.models_new.base import RakBaseModel
from tekstherkenning_ark.models_new.source import SourceModel

if TYPE_CHECKING:
    from tekstherkenning_ark.models_new.gebrek import Gebrek
    from tekstherkenning_ark.models_new.rak import Rak

TRecord = TypeVar("TRecord", bound=SourceModel)


class RakLink:
    """Hold a record's Rak without making it part of the record's value.

    All links compare equal and copies are empty, so the link does not cause
    recursion when records are compared or copied. A copied Rak links its records again.

    Parameters
    ----------
    rak : Rak | None, default=None
        Owning rak.
    """

    def __init__(self, rak: "Rak | None" = None) -> None:
        self.rak = rak

    def __eq__(self, other: object) -> bool:
        """Compare equal to every other link."""
        return isinstance(other, RakLink)

    def __deepcopy__(self, memo: dict[int, object]) -> "RakLink":
        """Return an empty link."""
        return RakLink()

    def __reduce__(self) -> tuple[type["RakLink"], tuple[()]]:
        """Pickle as an empty link."""
        return RakLink, ()


class LinkedRecord(RakBaseModel):
    """A record whose computed fields use other records of its rakdeel."""

    _rak_link: RakLink = PrivateAttr(default_factory=RakLink)

    def link_rak(self, rak: "Rak") -> None:
        """Set the Rak that computed fields read from.

        Parameters
        ----------
        rak : Rak
            Owning rak.
        """
        self._rak_link = RakLink(rak)

    @property
    def _rak(self) -> "Rak | None":
        """Return the linked Rak, or None if related records cannot be determined."""
        return self._rak_link.rak if self.rakdeel_name is not None else None

    def _on_rakdeel(self, records: list[TRecord]) -> list[TRecord]:
        """Select the records belonging to the same rakdeel as this record."""
        return [record for record in records if record.rakdeel_name == self.rakdeel_name]

    def _gebreken_at(self, model_pad: str) -> list["Gebrek"]:
        """Return this rakdeel's defects that refer to a model path."""
        if self._rak is None:
            return []
        return [
            gebrek
            for gebrek in self._on_rakdeel(self._rak.gebreken)
            if (gebrek.model_pad or "").strip().lower().strip("/") == model_pad
        ]

    def _is_beschadigd(self, model_pad: str, onderdeel_groep: str) -> bool | None:
        """Check a component's defects and condition records, or return None if not linked to a rak."""
        if self._rak is None:
            return None
        return bool(self._gebreken_at(model_pad)) or any(
            toestand.onderdeel_groep == onderdeel_groep and bool(toestand.aangetast)
            for toestand in self._on_rakdeel(self._rak.toestand_onderdelen)
        )

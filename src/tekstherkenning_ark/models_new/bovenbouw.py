from typing import TypeVar

from pydantic import computed_field

from tekstherkenning_ark.enums import MateriaalBovenbouw, NietBeschikbaar
from tekstherkenning_ark.logger import get_logger
from tekstherkenning_ark.models_new.gebrek import (
    BuikInWand,
    Gebrek,
    GrondVoerendGat,
    LokaalVerdwenenMetselwerk,
    Scheefstand,
    Scheur,
)
from tekstherkenning_ark.models_new.linked import LinkedRecord
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat

logger = get_logger(__name__)
TGebrek = TypeVar("TGebrek", bound=Gebrek)


def _met_scheur(
    gebreken: list[tuple[TGebrek, float | NietBeschikbaar, float | NietBeschikbaar]], scheuren: list[Scheur]
) -> list[tuple[TGebrek, Scheur]]:
    """Pair wall defects with cracks having the same coding or lying within their extent."""
    return [
        (gebrek, scheur)
        for gebrek, start, eind in gebreken
        for scheur in scheuren
        if gebrek.codering == scheur.codering
        or (
            isinstance(start, float)
            and isinstance(eind, float)
            and isinstance(scheur.afstand_van_startrak_m, float)
            and start <= scheur.afstand_van_startrak_m <= eind
        )
    ]


class Bovenbouw(LinkedRecord):
    """Information about a bovenbouw.

    Computed fields are None if the bovenbouw is not linked to a rak.
    """

    materiaal: MateriaalBovenbouw | NietBeschikbaar | OnverwachtResultaat = NietBeschikbaar.LEEG
    bovenkant_deksteen_cm_tov_nap: float | None | OnverwachtResultaat = None

    @property
    def gebreken(self) -> list[Gebrek]:
        """Return the rakdeel's bovenbouw defects."""
        return self._gebreken_at("bovenbouw")

    @property
    def scheuren(self) -> list[Scheur]:
        """Return the rakdeel's bovenbouw cracks."""
        return [gebrek for gebrek in self.gebreken if isinstance(gebrek, Scheur)]

    def _bevat(self, gebrek_type: type[Gebrek]) -> bool | None:
        """Check whether a defect type is present."""
        if self._rak is None:
            return None
        return any(isinstance(gebrek, gebrek_type) for gebrek in self.gebreken)

    @computed_field
    @property
    def maximaal_aantal_scheuren_per_10_m(self) -> int | None:
        """Return the maximum number of cracks within any 10 meter window."""
        if self._rak is None:
            return None
        scheuren = self.scheuren
        afstanden = sorted(
            s.afstand_van_startrak_m for s in scheuren if isinstance(s.afstand_van_startrak_m, (int, float))
        )
        if len(afstanden) != len(scheuren):
            logger.warning(
                f"Ignoring {len(scheuren) - len(afstanden)} / {len(scheuren)} bovenbouw scheuren without a valid"
                " afstand_van_startrak_m in maximaal_aantal_scheuren_per_10_m"
            )
        return max((sum(start <= other < start + 10 for other in afstanden) for start in afstanden), default=0)

    @computed_field
    @property
    def totaal_aantal_scheuren(self) -> int | None:
        """Return the number of cracks."""
        return None if self._rak is None else len(self.scheuren)

    @computed_field
    @property
    def maximale_scheurwijdte_mm(self) -> float | None:
        """Return the largest crack width."""
        return max(
            (float(s.scheurwijdte_mm) for s in self.scheuren if isinstance(s.scheurwijdte_mm, (int, float))),
            default=None,
        )

    @computed_field
    @property
    def is_buik_in_wand_aanwezig(self) -> bool | None:
        """Return whether a bulge is present."""
        return self._bevat(BuikInWand)

    @computed_field
    @property
    def is_grondvoerend_gat_aanwezig(self) -> bool | None:
        """Return whether a soil-conveying hole is present."""
        return self._bevat(GrondVoerendGat)

    @computed_field
    @property
    def is_lokaal_verdwenen_metselwerk(self) -> bool | None:
        """Return whether masonry is locally missing."""
        return self._bevat(LokaalVerdwenenMetselwerk)

    @property
    def is_scheefstand_aanwezig(self) -> bool | None:
        """Return whether a lean is present."""
        return self._bevat(Scheefstand)

    @computed_field
    @property
    def is_scheefstand_met_scheur_aanwezig(self) -> bool | None:
        """Return whether a lean can be associated with a crack."""
        return None if self._rak is None else bool(self.scheefstand_met_scheur_in_wand)

    @computed_field
    @property
    def scheefstand_met_scheur_in_wand(self) -> list[tuple[Scheefstand, Scheur]] | None:
        """Return pairs of leans and associated cracks."""
        if self._rak is None:
            return None
        scheefstanden = [
            (g, g.start_scheefstand_van_startrak_m, g.eind_scheefstand_van_startrak_m)
            for g in self.gebreken
            if isinstance(g, Scheefstand)
        ]
        return _met_scheur(scheefstanden, self.scheuren)

    @computed_field
    @property
    def is_buik_met_scheur_aanwezig(self) -> bool | None:
        """Return whether a bulge can be associated with a crack."""
        return None if self._rak is None else bool(self.buik_met_scheur_in_wand)

    @computed_field
    @property
    def buik_met_scheur_in_wand(self) -> list[tuple[BuikInWand, Scheur]] | None:
        """Return pairs of bulges and associated cracks."""
        if self._rak is None:
            return None
        buiken = [
            (g, g.start_buik_van_startrak_m, g.eind_buik_van_startrak_m)
            for g in self.gebreken
            if isinstance(g, BuikInWand)
        ]
        return _met_scheur(buiken, self.scheuren)

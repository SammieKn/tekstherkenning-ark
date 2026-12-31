from collections import Counter
from collections.abc import Callable

from pydantic import computed_field

from tekstherkenning_ark.constants import GEM_PAAL_HOH_AFSTAND
from tekstherkenning_ark.enums import (
    AansluitingStatus,
    MateriaalFundering,
    MateriaalOnderbouw,
    NietBeschikbaar,
    OnverwachtResultaatType,
)
from tekstherkenning_ark.models_new.kesp import Kesp
from tekstherkenning_ark.models_new.linked import LinkedRecord
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat
from tekstherkenning_ark.models_new.paal import Paal


def _data_fout(rak_id: str, rakdeel_name: str | None, details: str, waarde: object = None) -> OnverwachtResultaat:
    """Describe inconsistent source data."""
    return OnverwachtResultaat(
        rak_id=rak_id,
        rakdeel_name=rakdeel_name,
        waarde=waarde,
        onverwacht_resultaat_type=OnverwachtResultaatType.ONDERLIGGENDE_DATA_INCORRECT,
        details=details,
    )


def _eerste_rij(palen: list[Paal]) -> list[Paal]:
    """Return the first pile of every row, ordered by row number."""
    return sorted((p for p in palen if p.paal_nummer_main == 1), key=lambda p: p.paalrij_nummer or 0)


def consecutive_palen(palen: list[Paal]) -> list[Paal] | OnverwachtResultaat:
    """Order the first piles of each row by their hoh_paalnummer references.

    Parameters
    ----------
    palen : list[Paal]
        Piles of one rakdeel.

    Returns
    -------
    list[Paal] | OnverwachtResultaat
        The ordered piles, or an unexpected result for missing distances and
        cyclic, ambiguous or missing references.
    """
    eerste_rij = _eerste_rij(palen)
    if not eerste_rij:
        return []
    paal: Paal | None = eerste_rij[0]
    result: list[Paal] = []
    while paal is not None:
        if paal in result:
            details = (
                f"Cyclische paalreferenties gedetecteerd bij Rakdeel: paal {paal.paal_nummer} verwijst terug naar "
                "een eerder verwerkte paal."
            )
            return _data_fout(paal.rak_id, paal.rakdeel_name, details)
        if not isinstance(paal.hoh_afstand_cm, int) or not paal.hoh_afstand_cm:
            details = f"Ontbrekende hoh_afstand_cm voor paal {paal.paal_nummer} in Rakdeel"
            return _data_fout(paal.rak_id, paal.rakdeel_name, details)
        result.append(paal)
        volgende = [p for p in eerste_rij if p.hoh_paalnummer == paal.paal_nummer]
        if len(volgende) > 1:
            details = f"Meerdere palen verwijzen naar hetzelfde hoh_paalnummer {paal.paal_nummer}"
            return _data_fout(paal.rak_id, paal.rakdeel_name, details)
        paal = volgende[0] if volgende else None

    if len(result) != len(eerste_rij):
        details = (
            f"Ontbrekende palen in hoh_paalnummer verwijzingen: {len(result)} van {len(eerste_rij)} palen verwerkt."
        )
        return _data_fout(result[0].rak_id, result[0].rakdeel_name, details)
    return result


def _percentage(aantal: int, totaal: int) -> float | None:
    """Return a rounded percentage, or None without a total."""
    return round((aantal / totaal) * 100, 2) if totaal else None


def _heeft_vijf_op_rij(palen: list[Paal], statussen: list[AansluitingStatus], onverwacht: bool) -> Paal | None:
    """Return the pile completing the first series of five matching connections."""
    aantal = 0
    for paal in palen:
        status = paal.aansluiting_status
        if status in statussen or (onverwacht and isinstance(status, OnverwachtResultaat)):
            aantal += 1
            if aantal >= 5:
                return paal
        else:
            aantal = 0
    return None


class Onderbouw(LinkedRecord):
    """Information about an onderbouw.

    Computed fields are None if the onderbouw is not linked to a rak.
    """

    materiaal: MateriaalOnderbouw | NietBeschikbaar | OnverwachtResultaat = NietBeschikbaar.LEEG
    materiaal_fundering: MateriaalFundering | NietBeschikbaar | OnverwachtResultaat = NietBeschikbaar.LEEG

    @property
    def palen(self) -> list[Paal]:
        """Return the rakdeel's piles."""
        return [] if self._rak is None else self._on_rakdeel(self._rak.palen)

    @property
    def kespen(self) -> list[Kesp]:
        """Return the rakdeel's kespen."""
        return [] if self._rak is None else self._on_rakdeel(self._rak.kespen)

    def _tel_palen(self, voorwaarde: Callable[[Paal], object]) -> int | None:
        """Count the piles matching a condition."""
        return None if self._rak is None else sum(bool(voorwaarde(paal)) for paal in self.palen)

    @computed_field
    @property
    def aantal_onderzochte_paalrijen(self) -> int | None:
        """Return the number of examined pile rows."""
        return None if self._rak is None else len(self.aantal_palen_per_rij)

    @computed_field
    @property
    def aantal_palen_per_rij(self) -> dict[int, int] | None:
        """Return the number of piles by paalrij_nummer."""
        if self._rak is None:
            return None
        return dict(Counter(p.paalrij_nummer for p in self.palen if p.paalrij_nummer is not None))

    @computed_field
    @property
    def max_aantal_palen_per_rij(self) -> int | None:
        """Return the largest number of piles in one row."""
        per_rij = self.aantal_palen_per_rij
        return max(per_rij.values()) if per_rij else None

    @computed_field
    @property
    def aantal_rijen_onderzocht(self) -> int | None:
        """Return the number of examined pile rows."""
        return self.aantal_onderzochte_paalrijen

    @computed_field
    @property
    def aantal_palen_dwars(self) -> int | None:
        """Return the number of piles in a cross section."""
        if self._rak is None:
            return None
        return max((paal.paal_nummer_main or 0 for paal in self.palen), default=0)

    @computed_field
    @property
    def aantal_aansluitingen(self) -> int | None:
        """Return the number of assessed pile connections."""
        return self._tel_palen(lambda p: p.aansluiting_status in [AansluitingStatus.GOED, AansluitingStatus.SLECHT])

    @computed_field
    @property
    def aantal_slechte_aansluitingen(self) -> int | None:
        """Return the number of bad pile connections."""
        return self._tel_palen(lambda p: p.aansluiting_status is AansluitingStatus.SLECHT)

    @computed_field
    @property
    def ingeschat_aantal_paalrijen(self) -> int | OnverwachtResultaat | None:
        """Estimate the number of pile rows, including unexamined rows implied by large distances."""
        if self._rak is None:
            return None
        eerste_rij = consecutive_palen(self.palen)
        if isinstance(eerste_rij, OnverwachtResultaat):
            return eerste_rij
        return len(eerste_rij) + sum(
            int(paal.hoh_afstand_cm / GEM_PAAL_HOH_AFSTAND) - 1
            for paal in eerste_rij
            if paal.hoh_afstand_cm > GEM_PAAL_HOH_AFSTAND * 2
        )

    @computed_field
    @property
    def is_vijf_aansluitende_slechte_paal_kesp_verbinding_in_rij(self) -> bool | OnverwachtResultaat | None:
        """Return whether five consecutive first-row connections are bad."""
        if self._rak is None:
            return None
        eerste_rij = _eerste_rij(self.palen)
        if _heeft_vijf_op_rij(eerste_rij, [AansluitingStatus.SLECHT], False):
            return True
        paal = _heeft_vijf_op_rij(eerste_rij, [AansluitingStatus.SLECHT, AansluitingStatus.NIET_MEETBAAR], True)
        if paal is None:
            return False
        details = (
            f"Onverwacht resultaat bij aansluiting van paal {paal.paal_nummer} in rij {paal.paalrij_nummer}. "
            "Dit kan duiden op onvolledige data of een fout in de data-extractie."
        )
        return _data_fout(self.rak_id, self.rakdeel_name, details, waarde=True)

    @computed_field
    @property
    def aantal_onderzochte_palen(self) -> int | None:
        """Return the number of examined piles."""
        return None if self._rak is None else len(self.palen)

    @computed_field
    @property
    def aantal_ongewenst_schoor(self) -> int | None:
        """Return the number of first piles with a negative batter."""
        return self._tel_palen(lambda p: p.is_ongewenste_schoorstand and p.paal_nummer_main == 1)

    @computed_field
    @property
    def percentage_ongewenste_schoorstand(self) -> float | None:
        """Return the percentage of piles with an unwanted batter."""
        return _percentage(self.aantal_ongewenst_schoor or 0, len(self.palen))

    @computed_field
    @property
    def aantal_palen_met_scheefstand(self) -> int | None:
        """Return the number of leaning piles."""
        return self._tel_palen(lambda p: p.is_scheefstand)

    @computed_field
    @property
    def is_schoorpalen_in_een_richting(self) -> bool | NietBeschikbaar | None:
        """Return whether all battered piles lean in the same direction."""
        if self._rak is None:
            return None
        richtingen = {paal.schoor_richting for paal in self.palen if paal.is_schoorpaal}
        return len(richtingen) <= 1 if richtingen else NietBeschikbaar.NIET_VAN_TOEPASSING

    @computed_field
    @property
    def aantal_schoorpalen(self) -> int | None:
        """Return the number of battered piles."""
        return self._tel_palen(lambda p: p.is_schoorpaal)

    @computed_field
    @property
    def aantal_palen_met_paalbreuk(self) -> int | None:
        """Return the number of broken piles."""
        return self._tel_palen(lambda p: p.is_paalbreuk)

    @computed_field
    @property
    def totaal_aantal_kespen(self) -> int | None:
        """Return the number of kespen."""
        return None if self._rak is None else len(self.kespen)

    @computed_field
    @property
    def aantal_beschadigde_kespen(self) -> int | None:
        """Return the number of deformed or affected kespen."""
        if self._rak is None:
            return None
        return sum(bool(kesp.is_vervormd or kesp.is_aangetast) for kesp in self.kespen)

    @computed_field
    @property
    def percentage_beschadigde_kespen(self) -> float | None:
        """Return the percentage of deformed or affected kespen."""
        return _percentage(self.aantal_beschadigde_kespen or 0, len(self.kespen))

    @computed_field
    @property
    def percentage_vervormde_kespen(self) -> float | None:
        """Return the percentage of deformed kespen."""
        return _percentage(sum(bool(kesp.is_vervormd) for kesp in self.kespen), len(self.kespen))

    @computed_field
    @property
    def percentage_beschadigde_verbinding(self) -> float | None:
        """Return the percentage of piles with a bad connection."""
        return _percentage(self.aantal_slechte_aansluitingen or 0, len(self.palen))

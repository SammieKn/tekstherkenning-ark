import pickle

from tekstherkenning_ark import models_new
from tekstherkenning_ark.enums import AansluitingStatus, NietBeschikbaar, SchoorStand

IDS = {"rak_id": "R1", "rakdeel_name": "D1"}
LEEG = NietBeschikbaar.LEEG


def _paal(nummer: str, hoh_paalnummer: str, hoh_afstand_cm: int = 100, **updates: object) -> models_new.Paal:
    values = dict(
        **IDS,
        paal_nummer=nummer,
        diameter_haaks=LEEG,
        diameter_parallel=LEEG,
        diameter_gemiddeld=LEEG,
        hoh_afstand_cm=hoh_afstand_cm,
        hoh_paalnummer=hoh_paalnummer,
        schoor_graden=LEEG,
        schoor_richting=SchoorStand.NEGATIEF,
        afstand_frontwand_cm=LEEG,
        is_scheefstand=False,
        is_paalbreuk=False,
        is_aantasting=False,
        aansluiting_status=AansluitingStatus.SLECHT,
        positionering_aansluiting_cm=LEEG,
    )
    values.update(updates)
    return models_new.Paal(**values)


def _rak() -> models_new.Rak:
    return models_new.Rak(
        raknaam="R1",
        totale_lengte_m=10.0,
        nomic_aantal_rakdelen=5,
        rakdelen=[models_new.Rakdeel(**IDS)],
        bovenbouwen=[models_new.Bovenbouw(**IDS)],
        onderbouwen=[models_new.Onderbouw(**IDS)],
        vloeren=[models_new.Vloer(**IDS, materiaal=LEEG)],
        palen=[_paal("P1.1", ""), _paal("P1.2", "P1.1", aansluiting_status=AansluitingStatus.GOED)],
        gebreken=[
            models_new.Scheur(**IDS, model_pad="bovenbouw", codering="A", afstand_van_startrak_m=3.0),
            models_new.BuikInWand(
                **IDS,
                model_pad="bovenbouw",
                codering="B",
                start_buik_van_startrak_m_ingevuld=2.0,
                lengte_buik_m_ingevuld=4.0,
            ),
            models_new.Scheur(**IDS, model_pad="onderbouw/palen", codering="P1.2 scheur"),
        ],
        toestand_onderdelen=[
            models_new.ToestandOnderdeel(
                **IDS, onderdeel="vloer", constructie_onderdeel="vloer", aangetast=True, model_pad=""
            )
        ],
    )


def test_computed_fields_use_records_of_the_same_rakdeel() -> None:
    rak = _rak()
    bovenbouw, onderbouw, rakdeel = rak.bovenbouwen[0], rak.onderbouwen[0], rak.rakdelen[0]

    assert (rak.aantal_rakdelen, rak.nomic_aantal_rakdelen) == (1, 5)
    assert bovenbouw.totaal_aantal_scheuren == 1
    assert bovenbouw.maximaal_aantal_scheuren_per_10_m == 1
    assert [(buik.codering, scheur.codering) for buik, scheur in bovenbouw.buik_met_scheur_in_wand] == [("B", "A")]
    assert [paal.n_scheuren for paal in rak.palen] == [0, 1]
    assert onderbouw.aantal_palen_per_rij == {1: 1, 2: 1}
    assert onderbouw.percentage_beschadigde_verbinding == 50.0
    assert rakdeel.lengte_m == 2.0
    assert rakdeel.aantal_scheuren_per_meter == 0.5
    assert rak.vloeren[0].is_beschadigd is True

    rak.palen = []
    assert onderbouw.aantal_onderzochte_palen == 0


def test_missing_hoh_distance_gives_unexpected_result() -> None:
    rak = _rak()
    rak.palen[0].hoh_afstand_cm = NietBeschikbaar.LEEG

    result = rak.onderbouwen[0].ingeschat_aantal_paalrijen

    assert isinstance(result, models_new.OnverwachtResultaat)
    assert (result.rak_id, result.rakdeel_name) == ("R1", "D1")


def test_unlinked_record_has_no_related_values() -> None:
    assert models_new.Bovenbouw(**IDS).totaal_aantal_scheuren is None
    assert models_new.Onderbouw(**IDS).aantal_onderzochte_palen is None
    assert models_new.Vloer(**IDS, materiaal=LEEG).is_beschadigd is None


def test_dumps_and_copies_keep_computed_fields_without_storing_them() -> None:
    rak = _rak()

    restored = models_new.Rak.model_validate(rak.model_dump())
    copied = rak.model_copy(deep=True)
    unpickled = pickle.loads(pickle.dumps(rak))
    copied.gebreken = []

    for other in (restored, unpickled):
        assert "aantal_rakdelen" not in other.model_extra
        assert "totaal_aantal_scheuren" not in other.bovenbouwen[0].model_extra
        assert other.bovenbouwen[0].totaal_aantal_scheuren == 1
    assert copied.bovenbouwen[0].totaal_aantal_scheuren == 0
    assert rak.bovenbouwen[0].totaal_aantal_scheuren == 1
    assert rak.bovenbouwen[0] == models_new.Bovenbouw(**IDS)

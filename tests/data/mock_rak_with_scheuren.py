"""Mock Rak object met ScheurHout gebreken voor het testen van scheur berekeningen."""

from tekstherkenning_ark.models.bovenbouw import Bovenbouw
from tekstherkenning_ark.models.gebrek import Scheur, ScheurHout
from tekstherkenning_ark.models.gebrek_omschrijving import GebrekOmschrijving, GebrekVariant
from tekstherkenning_ark.models.gekoppeld_gebrek import GekoppeldGebrek
from tekstherkenning_ark.models.onderbouw import Onderbouw
from tekstherkenning_ark.models.paal import Paal
from tekstherkenning_ark.models.rak import Rak
from tekstherkenning_ark.models.rakdeel import Rakdeel
from tekstherkenning_ark.models.vloer import Vloer


def _classified_description(
    codering: str,
    omschrijving: str,
    figuurnummer: str,
    gebrek: GebrekVariant,
) -> GekoppeldGebrek:
    """Create one source description with its extracted defect for fixtures."""
    source = GebrekOmschrijving(
        codering=codering,
        omschrijving=omschrijving,
        figuurnummer=figuurnummer,
        extracted_gebreken=[gebrek],
    )
    return GekoppeldGebrek(omschrijving=source, gebrek=gebrek)


def create_mock_rak_with_scheuren() -> Rak:
    """Maak een mock Rak object voor het testen van maximaal_aantal_scheuren_per_10_m.

    Returns
    -------
    Rak
        Mock Rak object met meerdere palen met ScheurHout gebreken.
    """
    rak = Rak(
        raknaam="Test Rak Maximaal Scheuren",
        totale_lengte_m=30.0,
        rakdelen=[
            Rakdeel(
                rakdeel_id="Constructie A",
                omschrijving="Houten paalfundering met meerdere scheuren in verschillende palen",
                lengte_m_omschrijving=20.0,
                bovenbouw=Bovenbouw(
                    materiaal="Metselwerk",
                    gekoppelde_gebreken=[
                        _classified_description(
                            "S1",
                            "Scheur in metselwerk",
                            "",
                            Scheur(
                                afstand_van_startrak_m=0,
                            ),
                        ),
                        _classified_description(
                            "S2",
                            "Scheur in metselwerk",
                            "",
                            Scheur(
                                afstand_van_startrak_m=2,
                            ),
                        ),
                        _classified_description(
                            "S3",
                            "Scheur in metselwerk",
                            "",
                            Scheur(
                                afstand_van_startrak_m=5,
                            ),
                        ),
                        _classified_description(
                            "S4",
                            "Scheur in metselwerk",
                            "",
                            Scheur(
                                afstand_van_startrak_m=12,
                            ),
                        ),
                        _classified_description(
                            "S5",
                            "Scheur in metselwerk",
                            "",
                            Scheur(
                                afstand_van_startrak_m=18,
                            ),
                        ),
                        _classified_description(
                            "S5",
                            "Scheur in metselwerk",
                            "",
                            Scheur(
                                afstand_van_startrak_m=19,
                            ),
                        ),
                        _classified_description(
                            "S5",
                            "Scheur in metselwerk",
                            "",
                            Scheur(
                                afstand_van_startrak_m=20,
                            ),
                        ),
                        _classified_description(
                            "S5",
                            "Scheur in metselwerk",
                            "",
                            Scheur(
                                afstand_van_startrak_m=21,
                            ),
                        ),
                        _classified_description(
                            "S5",
                            "Scheur in metselwerk",
                            "",
                            Scheur(
                                afstand_van_startrak_m=40,
                            ),
                        ),
                        _classified_description(
                            "S5",
                            "Scheur in metselwerk",
                            "",
                            Scheur(
                                afstand_van_startrak_m=56,
                            ),
                        ),
                    ],
                ),
                onderbouw=Onderbouw(
                    palen=[
                        # Paalrij 1: P1.1 (3 ScheurHout), P1.2 (1 ScheurHout), P1.3 (0), P1.4 (3 ScheurHout), P1.5 (0)
                        # Paalrij 2: P2.1 (1 ScheurHout), P2.2 (2 ScheurHout), P2.3 (0), P2.4 (1 ScheurHout), P2.5 (0)
                        Paal(
                            paal_nummer="P1.1",
                            diameter_haaks=150,
                            diameter_parallel=150,
                            diameter_gemiddeld=150,
                            hoh_afstand_cm=300,
                            hoh_paalnummer="",
                            schoor_graden=5,
                            schoor_richting="PNV",
                            afstand_frontwand_cm=25,
                            is_scheefstand=False,
                            is_paalbreuk=False,
                            is_aantasting=False,
                            aansluiting_status="G",
                            positionering_aansluiting_cm="0",
                            gekoppelde_gebreken=[
                                _classified_description(
                                    "SH1.1.1",
                                    "Scheur in hout verticaal",
                                    "F1",
                                    ScheurHout(
                                        lengte_cm=10.0,
                                        scheurwijdte_mm=20.0,
                                        diepte_cm=5.0,
                                        orientatie="verticaal",
                                    ),
                                ),
                                _classified_description(
                                    "SH1.1.2",
                                    "Scheur in hout horizontaal",
                                    "F2",
                                    ScheurHout(
                                        lengte_cm=8.0,
                                        scheurwijdte_mm=15.0,
                                        diepte_cm=3.0,
                                        orientatie="horizontaal",
                                    ),
                                ),
                            ],
                        ),
                        Paal(
                            paal_nummer="P2.1",
                            diameter_haaks=150,
                            diameter_parallel=150,
                            diameter_gemiddeld=150,
                            hoh_afstand_cm=300,
                            hoh_paalnummer="",
                            schoor_graden=5,
                            schoor_richting="PNV",
                            afstand_frontwand_cm=25,
                            is_scheefstand=False,
                            is_paalbreuk=False,
                            is_aantasting=False,
                            aansluiting_status="G",
                            positionering_aansluiting_cm="0",
                            gekoppelde_gebreken=[
                                _classified_description(
                                    "SH2.1.1",
                                    "Scheur in hout horizontaal",
                                    "F4",
                                    ScheurHout(
                                        lengte_cm=6.0,
                                        scheurwijdte_mm=10.0,
                                        diepte_cm=4.0,
                                        orientatie="horizontaal",
                                    ),
                                ),
                            ],
                        ),
                        Paal(
                            paal_nummer="P1.2",
                            diameter_haaks=150,
                            diameter_parallel=150,
                            diameter_gemiddeld=150,
                            hoh_afstand_cm=400,
                            hoh_paalnummer="P1.1",
                            schoor_graden=5,
                            schoor_richting="PNV",
                            afstand_frontwand_cm=25,
                            is_scheefstand=False,
                            is_paalbreuk=False,
                            is_aantasting=False,
                            aansluiting_status="G",
                            positionering_aansluiting_cm="0",
                            gekoppelde_gebreken=[
                                _classified_description(
                                    "SH1.2.1",
                                    "Scheur in hout verticaal",
                                    "F5",
                                    ScheurHout(
                                        lengte_cm=12.0,
                                        scheurwijdte_mm=25.0,
                                        diepte_cm=8.0,
                                        orientatie="verticaal",
                                    ),
                                ),
                            ],
                        ),
                        Paal(
                            paal_nummer="P1.3",
                            diameter_haaks=150,
                            diameter_parallel=150,
                            diameter_gemiddeld=150,
                            hoh_afstand_cm=500,
                            hoh_paalnummer="P1.2",
                            schoor_graden=5,
                            schoor_richting="PNV",
                            afstand_frontwand_cm=25,
                            is_scheefstand=False,
                            is_paalbreuk=False,
                            is_aantasting=False,
                            aansluiting_status="G",
                            positionering_aansluiting_cm="0",
                            gekoppelde_gebreken=[],
                        ),
                        Paal(
                            paal_nummer="P2.3",
                            diameter_haaks=150,
                            diameter_parallel=150,
                            diameter_gemiddeld=150,
                            hoh_afstand_cm=500,
                            hoh_paalnummer="P2.2",
                            schoor_graden=5,
                            schoor_richting="PNV",
                            afstand_frontwand_cm=25,
                            is_scheefstand=False,
                            is_paalbreuk=False,
                            is_aantasting=False,
                            aansluiting_status="G",
                            positionering_aansluiting_cm="0",
                            gekoppelde_gebreken=[],
                        ),
                        Paal(
                            paal_nummer="P1.4",
                            diameter_haaks=150,
                            diameter_parallel=150,
                            diameter_gemiddeld=150,
                            hoh_afstand_cm=400,
                            hoh_paalnummer="P1.3",
                            schoor_graden=5,
                            schoor_richting="PNV",
                            afstand_frontwand_cm=25,
                            is_scheefstand=False,
                            is_paalbreuk=False,
                            is_aantasting=False,
                            aansluiting_status="G",
                            positionering_aansluiting_cm="0",
                            gekoppelde_gebreken=[],
                        ),
                        Paal(
                            paal_nummer="P2.4",
                            diameter_haaks=150,
                            diameter_parallel=150,
                            diameter_gemiddeld=150,
                            hoh_afstand_cm=400,
                            hoh_paalnummer="P2.3",
                            schoor_graden=5,
                            schoor_richting="PNV",
                            afstand_frontwand_cm=25,
                            is_scheefstand=False,
                            is_paalbreuk=False,
                            is_aantasting=False,
                            aansluiting_status="G",
                            positionering_aansluiting_cm="0",
                            gekoppelde_gebreken=[
                                _classified_description(
                                    "SH2.4.1",
                                    "Scheur in hout verticaal",
                                    "F11",
                                    ScheurHout(
                                        lengte_cm=20.0,
                                        scheurwijdte_mm=50.0,
                                        diepte_cm=15.0,
                                        orientatie="verticaal",
                                    ),
                                ),
                            ],
                        ),
                        Paal(
                            paal_nummer="P1.5",
                            diameter_haaks=150,
                            diameter_parallel=150,
                            diameter_gemiddeld=150,
                            hoh_afstand_cm=300,
                            hoh_paalnummer="P1.4",
                            schoor_graden=5,
                            schoor_richting="PNV",
                            afstand_frontwand_cm=25,
                            is_scheefstand=False,
                            is_paalbreuk=False,
                            is_aantasting=False,
                            aansluiting_status="G",
                            positionering_aansluiting_cm="0",
                            gekoppelde_gebreken=[],
                        ),
                    ],
                    kespen=[],
                    vloer=Vloer(
                        materiaal="Hout",
                        bovenkant_vloer_cm_tov_nap=-120.5,
                    ),
                ),
                gebreksomschrijvingen=[],
            ),
        ],
    )
    for rakdeel in rak.rakdelen:
        rakdeel.gebreksomschrijvingen = [gekoppeld.omschrijving for _, gekoppeld in rakdeel.alle_gekoppelde_gebreken]
    return rak

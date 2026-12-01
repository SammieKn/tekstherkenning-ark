"""
test fixtures for module tests

tests work only local -with data dir for now- what do we want?
"""

import pytest
from copy import deepcopy
from pathlib import Path

from tekstherkenning_ark.models.onderbouw import Onderbouw
from tekstherkenning_ark.models.paal import Paal
from tekstherkenning_ark.models.rak import Rak
from tekstherkenning_ark.models.rakdeel import Rakdeel
from tekstherkenning_ark.models.onverwacht_resultaat import OnverwachtResultaat
from tekstherkenning_ark.enums import AansluitingStatus


# Import mock data creators
from data.mock_rak_with_gebreken import create_mock_rak_with_gebreken
from data.mock_rak_with_onverwachte_resultaten import create_mock_rak_with_onverwachte_resultaten
from data.mock_rak_with_scheuren import create_mock_rak_with_scheuren
from data.mock_paal import MOCK_PAAL_RIJ_1_BASIS

# Test directory constants
TEST_DIR = Path(__file__).parent
TEST_DATA_DIR = TEST_DIR / "data"

@pytest.fixture()
def mock_rak_with_gebreken() -> Rak:
    """Fixture to provide a complete mock Rak object with gebreken at various levels."""

    return create_mock_rak_with_gebreken()


@pytest.fixture()
def mock_rak_with_onverwachte_resultaten() -> Rak:
    """Fixture to provide a complete mock Rak object with OnverwachtResultaat at various levels."""

    return create_mock_rak_with_onverwachte_resultaten()


@pytest.fixture()
def mock_rak_with_scheuren() -> Rak:
    """Fixture to provide a mock Rak object for testing scheur calculations."""

    return create_mock_rak_with_scheuren()


@pytest.fixture()
def mock_rakdeel(mock_rak_with_gebreken: Rak) -> Rakdeel:
    """Fixture to provide a single Rakdeel from the mock Rak with gebreken."""
    return mock_rak_with_gebreken.rakdelen[0]


@pytest.fixture()
def mock_onderbouw(mock_rakdeel: Rakdeel) -> Onderbouw:
    """Fixture to provide the Onderbouw from the mock Rakdeel with gebreken."""
    return mock_rakdeel.onderbouw


@pytest.fixture()
def mock_rakdeel_with_scheuren(mock_rak_with_scheuren: Rak) -> Rakdeel:
    """Fixture to provide a single Rakdeel for testing maximaal_aantal_scheuren_per_10_m."""
    return mock_rak_with_scheuren.rakdelen[0]


@pytest.fixture()
def mock_palen(mock_rak_with_gebreken: Rak) -> list[Paal]:
    """Fixture to provide a list of Palen from the first Rakdeel of the mock Rak with gebreken."""
    return mock_rak_with_gebreken.rakdelen[0].onderbouw.palen


@pytest.fixture()
def mock_rak_with_scheuren_json() -> str:
    """Fixture to provide a JSON string of a mock Rak with scheuren for testing JSON serialization."""

    mock_rak_with_scheuren_json_path = TEST_DATA_DIR / "mock_rak_with_scheuren.json"
    return mock_rak_with_scheuren_json_path.read_text()


@pytest.fixture()
def maak_paal_rij_1():
    """Maak een standaard paal in rij 1 met overschreven paalnummer en aansluitingsstatus.

    Returns
    -------
    Callable
        Functie die een ``Paal`` opbouwt uit vaste mock data en opgegeven overrides.
    """

    def maak(paal_nummer: str, aansluiting_status: AansluitingStatus | OnverwachtResultaat) -> Paal:
        paal_data = deepcopy(MOCK_PAAL_RIJ_1_BASIS)
        paal_data["paal_nummer"] = paal_nummer
        paal_data["aansluiting_status"] = aansluiting_status
        return Paal(**paal_data)

    return maak

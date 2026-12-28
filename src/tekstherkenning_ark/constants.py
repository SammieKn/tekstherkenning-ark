"""
Constants
"""

from pathlib import Path

ROOT_DIR = Path(__file__).parent.parent.parent
DATA_DIR = ROOT_DIR / "data"
CACHE_DIR = DATA_DIR / ".cache"
NOMIC_DIR = DATA_DIR / "nomic"
DEFAULT_DATABASE_FILE = DATA_DIR / "tekstherkenning_ark.sqlite3"
RAK_CSV_FNAME = "rakken.csv"
RAKDEEL_CSV_FNAME = "constructieomschrijvingen.csv"
PAAL_CSV_FNAME = "palen.csv"
KESP_CSV_FNAME = "kespen.csv"
GEBREK_OMSCHRIJVING_CSV_FNAME = "gebrekomschrijvingen.csv"
TOESTAND_ONDERDEEL_CSV_FNAME = "toestandsbepalingen.csv"
HOUTMONSTER_CSV_FNAME = "houtmonsters.csv"
BOORWEERSTANDSMETING_CSV_FNAME = "boorweerstandsmetingen.csv"
NOMIC_DOCUMENT_CSV_FNAME = "document.csv"
NOMIC_SAMENVATTING_CSV_FNAME = "samenvatting.csv"
NOMIC_WIJZIGING_CSV_FNAME = "wijzigingen.csv"

CACHE_DIR.mkdir(parents=True, exist_ok=True)
NOMIC_DIR.mkdir(parents=True, exist_ok=True)

NAP_CM_HOOGTE_WATERLIJN = 40
# Constructieonderdeel mapping
CONSTRUCTIE_ONDERDELEN_VLOER = ["vloer"]
CONSTRUCTIE_ONDERDELEN_ONDERBOUW = [
    "ligger",
    "planken",
    "kesp",
    "deksloof",
    "watersloof",
    "paal",
    "palen",
    "schuifhout",
    "opsluitklos",
    "grondkerend",
]
CONSTRUCTIE_ONDERDELEN_BOVENBOUW = [
    "metsel",
    "deksteen",
    "natuursteen",
    "wand",
]
CONSTRUCTIE_ONDERDELEN_ONDERLOOPSHEIDSCHERM = ["onderloop"]

ONBEKEND_RAK_NAAM = "Onbekend Rak"

GEM_PAAL_HOH_AFSTAND = 120


# LLM
MAX_RETRIES = 5
MAX_VALIDATION_RETRIES = 6
MAX_CONCURRENT_THREADS = 4

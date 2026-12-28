"""
Constants
"""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent.parent.parent
load_dotenv(ROOT_DIR / ".env")

DATA_DIR = ROOT_DIR / "data"
CACHE_DIR = DATA_DIR / ".cache"
NOMIC_DIR = DATA_DIR / "nomic"
DEFAULT_DATABASE_FILE = DATA_DIR / "tekstherkenning_ark.sqlite3"


def _read_bool_environment(name: str, default: str) -> bool:
    """Read a boolean environment setting.

    Parameters
    ----------
    name : str
        Environment variable name.
    default : str
        Value used when the variable is unset.

    Returns
    -------
    bool
        Parsed boolean setting.

    Raises
    ------
    ValueError
        If the value is not a recognized boolean.
    """
    value = os.environ.get(name, default).strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be a boolean value.")


USE_LOCAL_DB = _read_bool_environment("USE_LOCAL_DB", "true")
_local_db_path = os.environ.get("LOCAL_DB_FILE", "").strip()
LOCAL_DB_FILE = Path(_local_db_path).expanduser() if _local_db_path else DEFAULT_DATABASE_FILE
if not LOCAL_DB_FILE.is_absolute():
    LOCAL_DB_FILE = Path.cwd() / LOCAL_DB_FILE
LOCAL_DB_FILE = LOCAL_DB_FILE.resolve()
if LOCAL_DB_FILE.is_dir():
    raise ValueError("LOCAL_DB_FILE must point to a SQLite file, not a directory.")

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip() or None
DB_SERVER_NAME = os.environ.get("DB_SERVER_NAME", "").strip() or None
DB_NAME = os.environ.get("DB_NAME", "").strip() or None
DB_USER = os.environ.get("DB_USER", "").strip() or None
DB_PASSWORD = os.environ.get("DB_PASSWORD", "").strip() or None
try:
    DB_PORT = int(os.environ.get("DB_PORT", "5432"))
except ValueError as error:
    raise ValueError("DB_PORT must be an integer.") from error
ECHO = _read_bool_environment("ECHO", "false")

AZURE_OPENAI_ENDPOINT = os.environ.get("AZURE_OPENAI_ENDPOINT", "")
AZURE_OPENAI_KEY = os.environ.get("AZURE_OPENAI_KEY", "")
AZURE_MODEL_NAME = os.environ.get("AZURE_MODEL_NAME", "")
AZURE_OPENAI_API_VERSION = os.environ.get("AZURE_OPENAI_API_VERSION", "")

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

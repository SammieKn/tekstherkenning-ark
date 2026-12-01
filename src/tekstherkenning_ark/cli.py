"""Import and classify a Nomic CSV directory, then export the Rak as JSON."""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from datetime import datetime
from pathlib import Path

from tekstherkenning_ark.llm.nomic_classification import classify_nomic_defects
from tekstherkenning_ark.logger import get_logger
from tekstherkenning_ark.models.rak import Rak

logger = get_logger(__name__)


def process_nomic_directory(input_dir: Path, output_dir: Path) -> Path:
    """Load Nomic CSV files, classify their defect descriptions and export JSON.

    Parameters
    ----------
    input_dir : Path
        Directory containing the Nomic CSV files for one Rak.
    output_dir : Path
        Directory in which the JSON export will be created.

    Returns
    -------
    Path
        Path to the generated JSON file.
    """
    if not input_dir.is_dir():
        raise ValueError(f"Nomic CSV directory does not exist: {input_dir}")
    rak = Rak.from_nomic_csvs(input_dir)
    asyncio.run(classify_nomic_defects(rak))
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", rak.raknaam).strip("_")
    if not name:
        raise ValueError("Rak name cannot be used to create an output filename")
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    output_path = output_dir / f"{name}_{timestamp}.json"
    with output_path.open("x", encoding="utf-8") as output:
        output.write(rak.model_dump_json(indent=2))
    return output_path


def main() -> None:
    """Parse command-line arguments and report processing failures."""
    parser = argparse.ArgumentParser(prog="tekstherkenning-ark", description="Verwerk Nomic CSV-bestanden naar JSON.")
    parser.add_argument("-i", "--input", required=True, type=Path, help="Map met Nomic CSV-bestanden voor een Rak")
    parser.add_argument("-o", "--output", type=Path, default=Path("."), help="Uitvoermap voor JSON")
    args = parser.parse_args()
    try:
        output_path = process_nomic_directory(args.input, args.output)
    except Exception as exc:
        logger.exception("Verwerking van Nomic CSV-bestanden mislukt")
        print(f"Fout tijdens verwerking: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print(f"Verwerking voltooid: {output_path}")


if __name__ == "__main__":
    main()

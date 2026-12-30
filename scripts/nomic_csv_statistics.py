"""Load a flat Rak from a Nomic CSV folder and print source-record counts."""

import argparse
from pathlib import Path

from tekstherkenning_ark.models.nomic import Nomic
from tekstherkenning_ark.models_new.rak import Rak


def main() -> None:
    """Load a Rak from the supplied folder and print its statistics."""
    parser = argparse.ArgumentParser(description="Load a Rak from Nomic CSVs and print source-record counts.")
    parser.add_argument("csv_dir", type=Path, help="Nomic CSV directory for one rak.")
    args = parser.parse_args()

    nomic = Nomic.from_csvs(args.csv_dir)
    rak = Rak.from_nomic(nomic)
    print(f"Rak: {rak.raknaam}")
    print(f"Rakdelen: {len(rak.rakdelen)}")
    print(f"Palen: {len(rak.palen)}")
    print(f"Kespen: {len(rak.kespen)}")
    print(f"Houtmonsters: {len(rak.houtmonsters)}")
    print(f"Boorweerstandsmetingen: {len(rak.boorweerstandsmetingen)}")
    print(f"Gebreksomschrijvingen: {len(rak.gebreksomschrijvingen)}")
    print(f"Toestandsbepalingen: {len(rak.toestand_onderdelen)}")


if __name__ == "__main__":
    main()

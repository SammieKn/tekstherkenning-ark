"""Load and classify a flat Rak from a Nomic CSV folder and print statistics."""

import argparse
from pathlib import Path

from tekstherkenning_ark.models_new.rak import Rak
from tekstherkenning_ark.nomic import Nomic


def main() -> None:
    """Load and classify a Rak from the supplied folder and print its statistics."""
    parser = argparse.ArgumentParser(description="Load and classify a Rak from Nomic CSVs and print statistics.")
    parser.add_argument("csv_dir", type=Path, help="Nomic CSV directory for one rak.")
    args = parser.parse_args()

    nomic = Nomic.from_csvs(args.csv_dir)
    rak = Rak.from_nomic(nomic)
    rak.extract_rakdelen_info()
    rak.classify_gebreken()
    print(f"Rak: {rak.raknaam}")
    print(f"Rakdelen: {len(rak.rakdelen)}")
    print(f"Rakdeelinfo: {len(rak.rakdeel_infos)}")
    print(f"Palen: {len(rak.palen)}")
    print(f"Kespen: {len(rak.kespen)}")
    print(f"Houtmonsters: {len(rak.houtmonsters)}")
    print(f"Boorweerstandsmetingen: {len(rak.boorweerstandsmetingen)}")
    print(f"Gebreksomschrijvingen: {len(rak.gebreksomschrijvingen)}")
    print(f"Gebreken: {len(rak.gebreken)}")
    print(f"Toestandsbepalingen: {len(rak.toestand_onderdelen)}")


if __name__ == "__main__":
    main()

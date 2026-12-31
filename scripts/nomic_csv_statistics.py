"""Load, classify and store a flat Rak from a Nomic CSV folder."""

import argparse
from pathlib import Path

from tekstherkenning_ark.models_new.rak import Rak
from tekstherkenning_ark.nomic import Nomic


def main() -> None:
    """Load, classify and store a Rak from the supplied folder and print its statistics."""
    parser = argparse.ArgumentParser(description="Load, classify and store a Rak from Nomic CSVs.")
    parser.add_argument("csv_dir", type=Path, help="Nomic CSV directory for one rak.")
    args = parser.parse_args()

    nomic = Nomic.from_csvs(args.csv_dir)
    rak = Rak.from_nomic(nomic)
    rak.extract_rakdelen_info()
    rak.classify_gebreken()
    rak.generate_structural_components()
    rak.to_db()
    print(f"Rak: {rak.raknaam}")
    print(f"Rakdelen: {len(rak.rakdelen)}")
    print(f"Rakdeelinfo: {len(rak.rakdeel_infos)}")
    print(f"Bovenbouwen: {len(rak.bovenbouwen)}")
    print(f"Onderbouwen: {len(rak.onderbouwen)}")
    print(f"Vloeren: {len(rak.vloeren)}")
    print(f"Onderloopsheidschermen: {len(rak.onderloopsheidschermen)}")
    print(f"Palen: {len(rak.palen)}")
    print(f"Kespen: {len(rak.kespen)}")
    print(f"Houtmonsters: {len(rak.houtmonsters)}")
    print(f"Boorweerstandsmetingen: {len(rak.boorweerstandsmetingen)}")
    print(f"Gebreksomschrijvingen: {len(rak.gebreksomschrijvingen)}")
    print(f"Gebreken: {len(rak.gebreken)}")
    print(f"Toestandsbepalingen: {len(rak.toestand_onderdelen)}")
    print("Rak opgeslagen in de database.")


if __name__ == "__main__":
    main()

# Tekstherkenning ARK - Projectarchitectuur

## Overzicht

Het project leest Nomic CSV-exports voor een rak en bouwt hieruit Pydantic-modellen.
Het resultaat kan worden verrijkt met Azure OpenAI en geëxporteerd naar JSON of Excel.
Directe verwerking van PDF's wordt niet ondersteund.

## Procesflow

1. `Rak.from_nomic_csvs` leest de CSV-bestanden en bouwt de hiërarchie zonder LLM-aanroepen.
2. De oorspronkelijke gebrekomschrijvingen blijven beschikbaar op hun onderdelen.
3. De Nomic CLI classificeert deze omschrijvingen met de bestaande LLM-classifier en
   schrijft het resultaat als JSON. Het Excel-script verrijkt daarnaast de constructieomschrijvingen.
4. `Rak.to_excel` en `scripts/nomic_csv_to_excel.py` bieden Excel-exports;
   `scripts/compare_excel_exports.py` vergelijkt bestaande exports.

## Modellen

```text
Rak
├── Rakdeel[]
│   ├── Bovenbouw
│   ├── Onderbouw
│   │   ├── Paal[] → Houtmonster[]
│   │   ├── Kesp[]
│   │   ├── Vloer
│   │   └── Onderloopsheidscherm
│   └── Gebrek[]
├── unassigned_palen[]
├── unassigned_kespen[]
└── unassigned_houtmonsters[]
```

`RakBaseModel` ondersteunt hiërarchische traversal, onverwachte resultaten,
bronbeschrijvingen en het recursief wissen van geclassificeerde gebreken.
`GebrekOmschrijving` bewaart de bronvelden en aanvullende Nomic-kolommen.

## Classificatie

`LLMClassifier` gebruikt momenteel de bestaande asynchrone Azure OpenAI
Chat Completions-workflow. De classificatieresultaten worden lokaal als pickle
gecached in `data/.cache/`; behandel die bestanden als vertrouwelijke brondata.
Het Nomic Excel-script gebruikt ook `RakdeelOmschrijving` voor constructiegegevens.

De huidige configuratie gebruikt `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_KEY`,
`AZURE_OPENAI_API_VERSION`, `AZURE_OPENAI_ENCODING_NAME` en `AZURE_MODEL_NAME`.

## Code en tests

- `src/tekstherkenning_ark/models/`: modellen en Nomic-parsers.
- `src/tekstherkenning_ark/llm/`: LLM-client en classifiers.
- `src/tekstherkenning_ark/cli.py`: Nomic CSV-naar-JSON CLI.
- `scripts/nomic_csv_to_excel.py`: Nomic-verwerking naar Excel.
- `tests/`: offline model-, Nomic-, export- en classificatietests.

Zie [README.md](../README.md) voor gebruik en [testing.md](../docs/testing.md)
voor de testaanpak.

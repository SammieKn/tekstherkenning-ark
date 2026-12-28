# Testbenadering

De tests gebruiken pytest en kleine, synthetische fixtures in `tests/data/`.
Nomic-importtests maken CSV-bestanden in tijdelijke mappen; LLM-aanroepen worden
gemockt, zodat er geen Azure- of OpenAI-aanroepen plaatsvinden.

## Tests uitvoeren

```powershell
uv run pytest -q
uv run pytest tests\test_rak.py tests\test_nomic_csv_to_excel.py -q
```

## Belangrijkste tests

- `test_rak.py`: Nomic-import, routering, CLI, export en JSON-serialisatie.
- `test_nomic_csv_to_excel.py`: verrijking en Excel-export.
- `test_compare_excel_exports.py`: vergelijking van bestaande Excel-exports.
- `test_rak_hierarchy.py`: hiërarchische traversal en classificaties wissen.
- `test_gebrek_type_detectie.py`: gemockte LLM-classificatie.
- `test_paal.py` en `test_rakdeel.py`: modelberekeningen.

Gebruik voor nieuwe tests synthetische brondata, tijdelijke mappen en mocks voor
externe diensten; gebruik geen echte API-credentials of persoonsgegevens.

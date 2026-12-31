# Tekstherkenning ARK

## Projectbeschrijving en Doelstelling

Deze tool ondersteunt het **ARK-proces** (Amsterdamse Risicobeoordeling Kademuren) van de Gemeente Amsterdam door duikinspecties automatisch te transformeren naar gestructureerde data. 

### Wat doet de tool?
Nomic CSV-exports worden ingelezen als Pydantic-modellen, optioneel met Azure OpenAI
verrijkt en naar JSON of Excel geëxporteerd. Directe PDF-verwerking wordt niet ondersteund.

---

## Installatie

### 1. UV Installeren
Deze project gebruikt [UV](https://github.com/astral-sh/uv) als package manager. Installeer UV via de [docs](https://docs.astral.sh/uv/getting-started/installation/)

### 2. Project Installatie
```bash
# Clone de repository
git clone <repository-url>
cd tekstherkenning-ark

# Installeer dependencies met UV
uv sync

# Maak een .env bestand aan met Azure credentials
cp .env.example .env
# Vul je Azure OpenAI credentials in
```

### 3. Benodigde Environment Variabelen (.env)
```env
# Azure OpenAI (voor LLM-gebaseerde gebrekdetectie)
AZURE_OPENAI_ENDPOINT=
AZURE_OPENAI_KEY=
AZURE_MODEL_NAME=gpt-6-luna
AZURE_OPENAI_API_VERSION=2025-04-01-preview
```

### Database

The database uses SQLite locally by default. `LOCAL_DB_FILE` selects the SQLite file;
if omitted, it defaults to `data/tekstherkenning_ark.sqlite3`.

For an external database, set `USE_LOCAL_DB=false` and either provide a SQLAlchemy
`DATABASE_URL`, or configure PostgreSQL with `DB_SERVER_NAME`, `DB_NAME`, and `DB_USER`.
When using the PostgreSQL settings, `DB_PASSWORD` may be left blank to authenticate with
Azure identity. The same settings select the target database for Alembic commands. See
`.env.example` for the available settings.

The SQLAlchemy schemas mirror the declared fields in `models_new`. `raknaam` is the
primary key of `rakken`, and every record has a `rak_id` referencing it; changing a
raknaam cascades to those references. Classified defects can reference their source
`gebreksomschrijving`. Each `rakdeel_info` references its source `rakdeel`; its database
row stores a foreign key to that rakdeel.

`Rak.to_db()` writes a new rak and all its records in one transaction; writing an existing
raknaam raises an error. `Rak.from_db(raknaam)` reconstructs the rak and its collections.
Both methods optionally accept a `Database` instance instead of the configured database.
Nomic document, summary and change records are import-only and are not kept on a Rak.

Mixed scalar and enum values are stored as strings. Pydantic normalizes page numbers and
rakdeel counts to integers and resolves enum markers before text; `NM` for
`aansluiting_status` resolves to `AansluitingStatus.NIET_MEETBAAR`. Unexpected values
are stored separately with their field location, including fields on a rak; standalone
unexpected results are retained as well. Extra fields and unexpected values must be
JSON-compatible, otherwise writing fails. A valid nonempty raknaam is required to store
a rak.

The migration baseline does not yet include the `rakdeel_name` columns or the
`rakdeel_info` foreign key and must be reset before initializing a fresh database.
Existing databases cannot be used with the new schema without rebuilding them. After
resetting the baseline, initialize with:

```powershell
uv run alembic upgrade head
```

#### Creating a new migration

After changing the SQLAlchemy models in `db_models`, create a migration against the
database selected in `.env` (use a local database, not a shared one):

```powershell
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "add opmerking to paal"
```

The first command brings the database up to date, which autogenerate requires. The second
compares it with the models and writes a new file to
`src\tekstherkenning_ark\migrations\versions`. Review that file before applying it:

- A renamed column appears as a drop plus an add, which loses its data. Replace these with
  `alter_column(..., new_column_name=...)`.
- SQLite cannot change column types or constraints in place. Put such operations in a
  `with op.batch_alter_table("<table>") as batch_op:` block and give constraints a name.
- A new non-nullable column needs a `server_default` if the table can contain rows.

Then apply the migration and check that no model changes are left:

```powershell
uv run alembic upgrade head
uv run alembic check
```

Commit the migration file together with the model changes.

The low-level helpers in `db` still read and write SQLAlchemy objects.

### Van Nomic CSV's naar Excel
Om nomic CSV's om te zetten naar een excel met gestructuureerde tabellen en geclassificeerde constructieomschrijvingen en gebreken, draaie het `nomic_csv_to_excel` script:

1. Zet je Nomic csvs in de map `data/nomic/csv`, met de rakcode als mapnaam voor de specifieke rakken (e.g. `data/nomic/csv/AMS0601`). Je kunt ook direct de uitvoermap van `Nomic.from_parsed_pdf` doorgeven met `--csv-dir`.
2. Draai `uv run python scripts/nomic_csv_to_excel.py --rak-code AMS0601`, voor alle rakken in de csv map `uv run python scripts/nomic_csv_to_excel.py --all`, of voor een Nomic-run `uv run python scripts/nomic_csv_to_excel.py --csv-dir <nomic.output_folder>`. Hiervoor moet je `.env` goed zijn ingesteld.
3. Dit levert één excel per rak op in `data/nomic/processed`
4. Om alle losse Excel bestanden samen te voegen tot één bestand, draai `uv run scripts/aggregate_processed_excels.py`. Dit plaatst een geaggregeerd excel bestand `alle_rakken.xlsx` in de `processed` map.

### Command-line interface

De CLI leest een Nomic CSV-map, classificeert de gebrekomschrijvingen en schrijft JSON:

```bash
uv run tekstherkenning-ark -i <csv-directory> [-o <output-directory>]
```

**Parameters:**
- `-i`, `--input`: Map met de Nomic CSV-bestanden voor één rak (verplicht)
- `-o`, `--output`: Output directory voor het JSON bestand (optioneel, default: huidige directory)

**Voorbeelden:**

```bash
uv run tekstherkenning-ark -i data\nomic\csv\HEG0201 -o data\json_exports
```

Het uitvoerbestand krijgt de raknaam en een tijdstempel. De uitvoermap wordt
aangemaakt als die nog niet bestaat. Een classificatiefout wordt gemeld en levert geen JSON-export op.

### Nomic CSV-bestanden

Een bestaande export kan als runmetadata worden ingelezen met
`Nomic.from_csvs(Path(r"data\nomic\csv\AMS0204"))`. De raknaam is standaard de mapnaam;
met `raknaam=` kan deze worden overschreven. Aanwezige `metadata.json`-gegevens worden
overgenomen en CSV-paden verwijzen naar de opgegeven map. Zonder metadata blijven
onbekende rungegevens leeg. Deze methode leest geen CSV-rijen in de domeinmodellen.
Een CSV-artifact kan worden ingelezen als DataFrame met `artifact.to_dataframe()`;
een ontbrekend CSV-pad of bestand geeft een foutmelding.

Om een rak in het nieuwe platte model in te lezen, de omschrijvingen te classificeren,
de constructieonderdelen te genereren, de rak in de database op te slaan en de aantallen
te bekijken:

```powershell
uv run alembic upgrade head
uv run python scripts\nomic_csv_statistics.py data\nomic\csv\BOW0501
```

De mapnaam wordt gebruikt als raknaam van de Nomic-run; de weergegeven raknaam komt
uit `rakken.csv`. Stel in `.env` `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_KEY`,
`AZURE_OPENAI_API_VERSION` en `AZURE_MODEL_NAME` in voor classificaties die niet in de
cache staan. Daarbij worden omschrijvingen naar Azure OpenAI verstuurd en kunnen kosten
ontstaan. Het script gebruikt `data\.cache` en schrijft geen exportbestand. Migraties
worden niet automatisch uitgevoerd; het script geeft een fout als een rak met dezelfde
naam al in de database staat.

Een opgeslagen rak kan zonder nieuwe classificatie vanuit de geconfigureerde database
naar Excel worden geëxporteerd:

```powershell
uv run python scripts\db_rak_to_excel.py BOW0501
uv run python scripts\db_rak_to_excel.py BOW0501 --output-dir data\excel_exports
```

Standaard wordt `data\nomic\processed\BOW0501.xlsx` aangemaakt. Een bestaand bestand
wordt niet overschreven. De werkbladen volgen de platte lijsten van het nieuwe Rak-model;
geclassificeerde gebreken staan ook per type op een apart werkblad. Velden van de
gekoppelde gebreksomschrijving krijgen het voorvoegsel `gebreksomschrijving_`.
Geneste waarden, zoals onverwachte resultaten in een veld en extra JSON-data, worden
als JSON-tekst in een cel opgeslagen. Het werkblad `onverwachte_resultaten` bevat ook
veldfouten met hun werkblad, rijnummer en veldnaam. Document-, samenvatting- en
wijzigingsgegevens ontbreken omdat deze niet in de database worden opgeslagen.

In het nieuwe platte model kunnen de bronbeschrijvingen afzonderlijk worden geclassificeerd:

```python
from pathlib import Path
from tekstherkenning_ark.nomic import Nomic
from tekstherkenning_ark.models_new import Rak

rak = Rak.from_nomic(Nomic.from_csvs(Path(r"data\nomic\csv\AMS0204")))
rak.extract_rakdelen_info()  # vult rak.rakdeel_infos
rak.classify_gebreken()  # vult rak.gebreken
rak.generate_structural_components()  # vult de ontbrekende constructieonderdelen
```

Hiervoor wordt de bestaande LLM-configuratie en cache gebruikt. Elk gebrek verwijst via
`gebreksomschrijving` naar zijn oorspronkelijke bronobject, ook wanneer coderingen
niet uniek zijn. Een omschrijving zonder gebrek levert geen gebrekrecord op.
Een methode geeft een fout als de bijbehorende resultatenlijst al gevuld is; maak die
lijst expliciet leeg om opnieuw te classificeren. Bij een classificatiefout wordt de
resultatenlijst niet gedeeltelijk gevuld.

De generatie maakt per rakdeel een bovenbouw en onderbouw aan. Een vloer wordt alleen
aangemaakt als materiaal of hoogte bekend is; een onderloopsheidscherm alleen als de
classificatie de aanwezigheid bevestigt. Bestaande waarden blijven behouden en
bouwjaar en lengte worden aangevuld vanuit `rakdeel_infos`. De afzonderlijke methoden
`generate_rakdeel_fields`, `generate_bovenbouwen`, `generate_onderbouwen`,
`generate_vloeren` en `generate_onderloopsheidschermen` zijn ook apart te gebruiken.
De hoogteconversies volgen de bestaande workflow. De oude berekende indicatoren zijn
nog niet geïmplementeerd in het platte model.

`Rak.from_nomic_csvs(csv_dir)` leest de oorspronkelijke gebrekomschrijvingen in op de
bijbehorende onderdelen, zonder een LLM aan te roepen. De bronrijen staan in
`gebreksomschrijvingen`; `gebreken` bevat alleen resultaten die later zijn toegevoegd.
Een Excel-export van een onbewerkt ingelezen rak bevat daarom nog geen geclassificeerde gebreken.

Het bestaande script `uv run python scripts\nomic_csv_to_excel.py --csv-dir <map>`
laadt de run met `Nomic.from_csvs`, verrijkt de omschrijvingen en classificeert de gebreken met de bestaande
LLM-workflow. De uitvoermap van `Nomic.from_parsed_pdf` kan direct als `<map>` worden gebruikt; de CSV's worden opgeslagen met
lowercase tabelnamen en de Excel-uitvoer gaat standaard naar `data\nomic\processed`.
Als er al gebreken aanwezig zijn, moet je eerst `rak.clear_classified_gebreken()`
aanroepen. Dit verwijdert de gebreken in de hele hiërarchie, maar bewaart de bronrijen.

### Alleen gebrekomschrijvingen classificeren

Gebruik dit script om ruwe gebrekomschrijvingen uit een Nomic CSV of XLSX te classificeren,
zonder de overige Rak-modellen in te lezen:

```powershell
uv run python scripts\classificeer_gebreken.py data\nomic\csv\HEG0201\gebrekomschrijvingen.csv
uv run python scripts\classificeer_gebreken.py data\nomic\csv\HEG0201\gebrekomschrijvingen.csv -o data\excel_exports\gebreken.xlsx
uv run python scripts\classificeer_gebreken.py data\input.xlsx --sheet gebrekomschrijvingen -o data\excel_exports\gebreken.xlsx
```

De kolommen `codering` en `omschrijving` zijn verplicht; overige bronkolommen blijven behouden.
Bij een Excel-invoer wordt standaard het eerste werkblad gelezen; gebruik `--sheet` voor een ander werkblad.
Zonder `-o` wordt `data\excel_exports\<invoernaam>_geclassificeerd.xlsx` gebruikt.
Het uitvoerbestand moet nieuw zijn en krijgt een `gebreken`-werkblad en een werkblad per gevonden gebrekstype,
zoals bij de Nomic-export. Een omschrijving met meerdere gebreken krijgt meerdere rijen; een omschrijving
zonder gebreken blijft als rij zonder gebrekstype behouden. Bronkolommen met dezelfde naam als uitvoervelden
worden hernoemd met het voorvoegsel `nomic_`, zodat beide waarden behouden blijven.
CSV-bronwaarden worden als tekst ingelezen; tekst en regelafbrekingen blijven behouden in de uitvoer.
Tekst die op een Excel-formule lijkt wordt als tekst opgeslagen, niet als formule.
Voor niet-gecachete resultaten zijn de Azure OpenAI-instellingen hierboven nodig.
De classificatie verwerkt omschrijvingen parallel met dezelfde limiet als de Nomic-workflow.
Identieke combinaties van codering en omschrijving worden één keer geclassificeerd.

### Excel-exports vergelijken

Vergelijk twee Excel-exports: een ground truth (GT) en een nieuwe versie (NV).

```powershell
uv run python scripts\compare_excel_exports.py data\excel_exports\gt.xlsx data\excel_exports\nv.xlsx --output data\excel_exports\verschillen.xlsx
```

Het uitvoerbestand is gebaseerd op GT; beide invoerbestanden blijven ongewijzigd. Het uitvoerpad moet nieuw zijn.
Als het bestand al bestaat, gebruik dan `--overwrite` om het na een geslaagde vergelijking atomair te vervangen.
Zonder paden gebruikt het script de standaardbestanden in `data\excel_exports` en `data\nomic_output`.
Alleen werkbladen uit `SHEET_ID_COLS` worden vergeleken, op basis van hun naam en ingestelde ID-kolommen.
De vergelijking gaat uit van een enkele rak. Lege IDs zijn niet toegestaan; dubbele IDs worden in rijvolgorde
gekoppeld en als waarschuwing gelogd. Voor `toestandsbepalingen` worden volledige rijen gekoppeld; een gewijzigde
rij telt daar als een verwijdering en een toevoeging.

- **Lichtgeel:** gewijzigde cel in een gekoppelde rij waarvan beide waarden gevuld zijn, weergegeven als `GT/NV`.
  Het scheidingsteken staat in `VALUE_SEPARATOR` bovenaan het script. Waarden worden als tekst vergeleken na het
  verwijderen van voor- en achterliggende witruimte. Rij-ID's en volledige rijen worden op dezelfde manier gekoppeld.
  Als een cel een gekwalificeerde enumwaarde bevat (`Enum.Member`), vergelijkt het script beide waarden tegen alle
  enums in het project.
- **Lichtrood/lichtgroen:** bij een verschil waarbij een celwaarde leeg is, blijft de aanwezige GT-waarde rood staan;
  een alleen in NV aanwezige waarde wordt groen weergegeven.
- **Lichtrood:** verwijderde rij of kolom.
- **Lichtgroen:** nieuwe rij of kolom. Nieuwe rijen staan onderaan; nieuwe kolommen rechts van de GT-kolommen.
- Kolomkleuren hebben voorrang op rijkleuren. Kolommen worden op naam gekoppeld; GT-volgorde en bestaande opmaak
  blijven behouden. Werkbladen die slechts in een invoer voorkomen worden eveneens als verwijderd/toegevoegd verwerkt.
- Niet-ingestelde GT-werkbladen blijven standaard ongewijzigd in de uitvoer, maar ontbreken in de vergelijking en
  samenvatting. `onverwachte_resultaten` en alle werkbladen waarvan de naam met `gebreken_` begint, worden juist
  overgeslagen en niet naar de uitvoer gekopieerd.

Het werkblad `Samenvatting` toont per vergeleken werkblad de nieuwe/verwijderde rijen, het aantal gewijzigde
cellen in gekoppelde rijen en gemeenschappelijke kolommen en het percentage **gewijzigde cellen / (aantal GT-datarijen
× aantal GT-kolommen)**. Dit omvat gele verschillen en celverschillen met een lege waarde (rood/groen); toegevoegde of
verwijderde rijen en kolommen tellen niet mee. De koprij telt niet mee. Zonder GT-datacellen is het percentage 0%.
Het laatste werkblad, `mismatched columns`, somt per vergeleken werkblad de alleen-in-GT kolommen (rood) en
alleen-in-NV kolommen (groen) op.
Ontbrekende IDs, ongeldige kolomkoppen en al bestaande GT-werkbladen `Samenvatting` of `mismatched columns` geven
een foutmelding.

## Repository Structuur

```
tekstherkenning-ark/
├── src/tekstherkenning_ark/       # Hoofdbroncode
│   ├── models/                     # Pydantic datamodellen (Rak, Rakdeel, Paal, etc.)
│   ├── llm/                        # LLM-gebaseerde classificatie en detectie
│   ├── enums.py                    # Enumeraties voor gestandaardiseerde waarden
│   ├── utils.py                    # Hulpfuncties
│   ├── logger.py                   # Logging configuratie
│   └── constants.py                # Project constanten
├── tests/                          # Unit tests (pytest)
│   ├── test_*.py                   # Test bestanden per component
│   ├── conftest.py                 # Pytest fixtures en configuratie
│   ├── data/                       # Test data
├── scripts/                        # Utility scripts voor data processing
├── docs/                           # Documentatie
│   ├── datamodel.mermaid           # Datamodel visualisatie
│   ├── llm-gebrektype-detectie.md  # LLM detectie documentatie
│   ├── uitleg_velden_ark.md        # ARK velden mapping
├── data/                           # Data directory (niet in git)
│   ├── nomic/                      # Input Nomic CSV-bestanden
│   ├── json_exports/               # Geëxporteerde JSON bestanden
│   ├── excel_exports/              # Geëxporteerde Excel bestanden
│   └── logs/                       # Processing logs
├── pyproject.toml                  # Project configuratie en dependencies
└── README.md                       # Deze documentatie
```

### Test Structuur
Tests zijn georganiseerd per component met:
- **Unit tests** voor individuele modellen (`test_paal.py`, `test_rakdeel.py`, etc.)
- **Integration tests** voor volledige parsing (`test_rak_base_model_integration.py`)
- **Fixtures** in `conftest.py` voor herbruikbare test data
- **Test data** in `tests/data/` voor realistische testscenario's

---

## Integratie Stroomschema

```mermaid
graph LR
    A[Nomic CSV-export] --> C[Tekstherkenning ARK<br/>Parser + AI]
    C --> D[JSON Export<br/>Gestructureerde Data]
    D --> E[Viktor Platform]
    E --> F[ARK-tool<br/>Risicobeoordeling]
    
    style A fill:#e1f5ff
    style C fill:#e8f5e9
    style D fill:#f3e5f5
    style E fill:#fce4ec
    style F fill:#e0f2f1
```

### Proces Flow Details
1. **Input**: Nomic CSV-bestanden voor één rak
2. **Parsing & AI**:
   - Structuur wordt herkend en gevalideerd
   - LLM classificeert gebrektypes intelligent
   - Data wordt omgezet naar Pydantic models
3. **Export**: JSON/Excel output met gevalideerde data

---

## Datamodel Structuur

Het datamodel is hiërarchisch opgebouwd volgens de structuur van kademuren:

```mermaid
graph TD
    A[Rak] --> B[Rakdeel 1..n]
    B --> C[Bovenbouw]
    B --> D[Onderbouw]
    
    C --> E[Metselwerk]
    
    D --> G[Palen]
    D --> H[Kespen]
    D --> I[Vloer]
    D --> J[Onderloopsheidscherm]
    
    G --> K[Houtmonsters]
    
    X[Gebreken]
    Y[OnverwachtResultaten]
    Z[ToestandsBepalingen]

    style A fill:#e3f2fd
    style B fill:#f3e5f5
    style C fill:#fff3e0
    style D fill:#e8f5e9
    style X fill:#ffebee
    style Y fill:#ffebee
    style Z fill:#ffebee
```

### Gebrektypen (met AI-classificatie)
- **Scheur** (+ subtypen: ScheurHout, ScheurMetselwerk)
- **GrondVoerendGat** - Gat met grondstroming
- **LokaalVerdwenenMetselwerk** - Ontbrekend metselwerk zonder grondvoering
- **BuikInWand** - Uitbuiging/convexe vervorming
- **Scheefstand** - Afwijking van verticale stand
- **OnderloopsheidschermBeschadigd** - Schade aan onderloopsheidscherm
- **VloerBeschadigd** - Schade aan de vloer, inclusief scheuren in een houten vloer

Zie [docs/datamodel.mermaid](docs/datamodel.mermaid) voor het volledige UML class diagram.

---

## AI en Azure Resources

### Azure OpenAI (LLM-gebaseerde Gebrekdetectie)
**Doel:** Intelligente classificatie van gebrektypen met contextbegrip.

**Waarom LLM?**
Traditionele keyword-matching faalt bij:
- **GrondVoerendGat vs LokaalVerdwenenMetselwerk**: Verschil tussen grondvoerende en niet-grondvoerende gaten vereist contextbegrip
- **BuikInWand vs Scheefstand**: Onderscheid tussen uitbuiging en afwijking van verticaal

**Implementatie:**
- Azure OpenAI GPT-4o voor tekstanalyse
- Structured output (JSON mode) voor betrouwbare classificatie
- Caching van LLM-resultaten voor performance
- Gedetailleerde prompt engineering met type-specifieke instructies

**Setup:**
1. Maak een Azure OpenAI resource aan
2. Deploy GPT-4o model
3. Configureer credentials in `.env`

**Resources:**
- [Azure OpenAI Docs](https://learn.microsoft.com/en-us/azure/ai-services/openai/)
- [LLM Gebrekdetectie Details](docs/llm-gebrektype-detectie.md)

### Caching en Performance
- LLM-classificaties worden als JSON-bestanden gecached in `data/.cache/`; deze
  bevatten prompts, brontekst en resultaten en moeten daarom beschermd worden.
  Een wijziging van het responseschema of de prompts geeft een nieuwe cachesleutel.
- Cache management scripts: `clear_llm_cache.py`, `delete_llm_cache.py`

---

## Gebruikte Packages

### Kernbibliothekenpackages
| Package | Versie | Gebruik |
|---------|--------|---------|
| **pydantic** | ≥2.12.5 | Datavalidatie en type-safe models |
| **openai** | ≥2.15.0 | Azure OpenAI integratie voor LLM |
| **tiktoken** | ≥0.12.0 | Token counting voor LLM calls |
| **python-dotenv** | ≥1.0.0 | Environment variabelen management |

### Data Processing
| Package | Versie | Gebruik |
|---------|--------|---------|
| **pandas** | ≥3.0.0 | Data manipulatie en CSV/Excel export |
| **openpyxl** | ≥3.1.5 | Excel bestand lezen en schrijven |
| **unidecode** | ≥1.4.0 | Unicode normalisatie voor tekstverwerking |

### Development & Testing
| Package | Versie | Gebruik |
|---------|--------|---------|
| **pytest** | ≥9.0.2 | Unit testing framework |
| **polyfactory** | ≥3.3.0 | Test data factories voor Pydantic models |
| **black** | - | Code formatting (119 char line length) |
| **isort** | - | Import sorting |

---

## Samenwerken

### Code Standaarden
- ✅ Voertaal: **Nederlands** (documentatie, comments, variabelen)
- ✅ Python compatibiliteit: **≥3.13**
- ✅ Code style: **Black** + **isort** (max line length: 119)
- ✅ Type hints: Gebruik type hints voor alle functies
- ✅ Docstrings: NumPy-style docstrings voor functies en classes
- ✅ Testing: Minimaal gerichte pytest-tests voor wijzigingen
- ✅ Gebruik **UV** voor alle Python commando's (niet pip/python direct)

### Testing Guidelines
- Schrijf unit tests voor nieuwe features en bugfixes
- Gebruik descriptieve namen in Nederlands
- Houd tests simpel en gefocust op één aspect
- Vermijd echte Azure/OpenAI calls; gebruik mocks of gecachte data
- Run tests met: `uv run pytest`

---

## Documentatie

Zie de [docs/](docs/) folder voor gedetailleerde documentatie:
- [datamodel.mermaid](docs/datamodel.mermaid) - Volledig UML class diagram
- [llm-gebrektype-detectie.md](docs/llm-gebrektype-detectie.md) - LLM classificatie details
- [uitleg_velden_ark.md](docs/uitleg_velden_ark.md) - Mapping duikrapporten naar ARK-velden
- [testing.md](docs/testing.md) - Testing strategieën
- [logging.md](docs/logging.md) - Logging configuratie

---

## Contact

### Development Team
- **Sammie Knoppert** - [sammie.knoppert@arcadis.com](mailto:sammie.knoppert@arcadis.com)
- **Matthias Tavasszy** - [matthias.tavasszy@witteveenbos.com](mailto:matthias.tavasszy@witteveenbos.com)

### Opdrachtgever
- **Gemeente Amsterdam** - ARK-proces Kademuren

---

## Licentie
Zie [LICENSE](LICENSE) voor details.

---

**Laatste update:** 11 maart 2026


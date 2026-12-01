# Gebrekclassificatie

Nomic source descriptions are classified into a flat list of typed defect
objects. A single description may produce multiple defects, including multiple
instances of the same type. The supported types and their extraction fields are
defined in `tekstherkenning_ark.models.gebrek`.

`GebrekCollection` is an object-root response wrapper for the structured LLM
response. It is not stored in the hierarchy. The application flattens its
`gebreken` list and copies `codering`, `omschrijving`, and `figuurnummer` from
the source row onto every returned defect. If the response contains no defects,
the classifier creates an `OnbekendGebrek` with the source provenance.

The classification prompt is in `data/prompts/gebrek_classificatie.md`. It
instructs the model to return distinct defects, distinguish related types, and
avoid inventing measurements or transferring them between defects.

```python
resultaten = await Gebrek.classify_gebrek(gebrek)
```

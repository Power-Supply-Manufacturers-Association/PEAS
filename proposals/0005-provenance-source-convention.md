# PEAS-RFC 0005 — provenance `source: "convention"`: a value taken from an agreed convention

- **Status:** ACCEPTED 2026-12-07. Approved by Alf 2026-12-07 and implemented the same day: `convention` appended to
  the `source` enum of `schemas/utils.json#/$defs/provenance` with the description sentence below (plus a clause in the
  `derivation` description); docs/architecture.md and tests/test_schemas.py updated.
- **Type:** Additive (non-breaking). One new member of the `source` enum of `PEAS/schemas/utils.json#/$defs/provenance`.
- **Consumers:** COAS `converter.manufacturerInfo.provenance[]` (written by the `orp` reference-design pipeline); every other
  family `$ref`s the same def, so the member is available to all of them. No PEAS -> module and no module -> module edge is created.

## Problem

A reference-design record needs an ambient temperature for its operating points, and many vendor documents never state one
(an efficiency curve "measured at room temperature", or nothing). The agreed convention is 25 degC. That value is neither
read from a document nor computed from other fields of the record. Today the `source` enum offers, for it:

- `derived`: its description says "values COMPUTED from other fields of the same record (never measured, never read from a
  document)". A convention is not arithmetic on the record, so the entry misleads a consumer who relies on that sentence.
- `manual`: says a person typed it, not that it is a convention the project agreed on, and cannot be told apart from a person
  correcting a datasheet value.
- `manufacturerDatasheet` and the others: false, the vendor did not state it.

Since 2026-12-07 the pipeline writes `{source: "derived", derivation: "room-temperature convention: 25 degC, the vendor
documents state no test ambient", fields: ["tas.inputs.operatingPoints.ambientTemperature"]}` and its page reads
`source == 'derived'` plus the field path (never the text). That is the closest fit in the current enum, and is stated as
provisional in the pipeline report.

## Change

`utils.json#/$defs/provenance/items/properties/source/enum`: append `"convention"`.

Description addition, one sentence: "'convention' marks a value that no document of the record states and that was fixed by an
agreed convention of the data set (for example a 25 degC room-temperature ambient); such an entry must name the convention in
`derivation` and the fields it fills in `fields`. It is neither measured, nor read from a document, nor computed from other
fields."

Nothing else changes: `derivation`, `fields` and `retrievedDate` already exist on the entry. Enum append only; no existing
value changes meaning.

## Data impact

None for stored records: no record carries the new value yet. The 15 emitted batch-1 and 24 emitted batch-2 reference-design
COAS records that carry the convention under `derived` would be rewritten to `convention` by the pipeline in one commit once
the member exists (the page reads the enum, so it changes in the same commit). TAS catalogue rows are unaffected.

## Alternatives considered

1. Keep `derived` and rely on the field path. Works, but every consumer that filters `derived` as "computed, trustworthy
   arithmetic" counts a convention as such.
2. A new boolean on the COAS operating point (`ambientStated`). Touches COAS instead of the shared provenance def, and gives
   no home to other conventions (line frequency, test mode).
3. `manual`. See above.

## Consumers to check before approval

- Blade Runner and the metrics scorer: any code that switches on `source` must treat an unknown member as "not a vendor
  citation" (a convention is not evidence of a document).
- Kelvin / TAS catalogue tooling that enumerates `source` values for filters.

## Tests

`tests/test_schemas.py` (PEAS): `convention` accepted with `derivation` and `fields`; an unknown source still rejected. With
the member removed the first test fails.

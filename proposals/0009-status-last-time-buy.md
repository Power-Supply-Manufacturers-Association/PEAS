# PEAS-RFC 0009: manufacturerInfo status `lastTimeBuy`

- **Status:** ACCEPTED 2026-12-13 (approved by Alf).
- **Type:** Additive (non-breaking). It adds one member to the `status` enum of `PEAS/schemas/utils.json#/$defs/manufacturerInfo`.
- **Consumers:** every family `$ref`s the same definition. It creates no PEAS → module edge and no module → module edge.

## Problem

Texas Instruments marks 435 part codes "Last Time Buy": discontinuation is announced, and TI still accepts final orders.
No existing value says this. `obsolete` is wrong because the part can still be ordered, and `nrnd` is wrong because it
announces no discontinuation. Those codes therefore state no status.

## Change

Append `"lastTimeBuy"` to the `status` enum and define the discontinuation-related values in its description. The spelling is
the one COAS already uses (`COAS/schemas/converter.json`). No existing value changes meaning.

## Consumers to check

- **Generated C++ / TypeScript bindings** (quicktype) reject an unknown enum member until they are regenerated from this
  schema. Records must not use the value in a family whose deployed readers have not been rebuilt.
- **Kelvin** ranks any stated status other than `production` and `obsolete` with a warning.
- **Heaviside** (`catalogue/selector.py`) excludes only `obsolete` and `nrnd`, so it would still select a `lastTimeBuy` part.

## Tests

`PEAS/tests/test_schemas.py`: every enum member validates; misspelt forms are rejected.

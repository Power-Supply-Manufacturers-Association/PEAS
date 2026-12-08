# PEAS-RFC 0006: provenance `source: "standard"` for values taken from a published standard or military specification

- **Status:** ACCEPTED 2026-12-08. Alf approved it as drafted on 2026-12-08. `standard` is appended to the `source` enum with the description sentence below; docs/architecture.md and tests/test_schemas.py are updated.
- **Type:** Additive (non-breaking). It adds one member to the `source` enum of `PEAS/schemas/utils.json#/$defs/provenance`.
- **Consumers:** every family `$ref`s the same definition. It creates no PEAS → module edge and no module → module edge.

## Problem

Some datasheets defer a value to the specification that governs the part. For example, KEMET's MIL-PRF-55681 sheet (F3102) gives no
dissipation-factor test condition, and Vishay's M39003 sheets say "refer to the military specification". On 2026-12-07 Alf decided
to cite the governing specification itself, and 21,654 capacitor rows now carry such a citation (TAS 3b631f7). The specifications
are MIL-PRF-55681H 4.8.4a and MIL-PRF-39003P 4.7.7a, taken from DLA ASSIST.

None of the current `source` values describes such a document:

- `manufacturerDatasheet` is wrong because the document is not the maker's.
- `manual` says a person typed the value. That is the current stopgap, and a consumer cannot tell it apart from a hand
  correction.
- `derived` and `convention` are wrong because the value is printed in a document.

## Change

In `utils.json#/$defs/provenance/items/properties/source/enum`, append `"standard"`.

Add one sentence to the description:

> 'standard' marks a value read from a published standard or specification that governs the part (a MIL-PRF / MIL-STD
> specification and its slash sheets, an IEC / EN / UL / JEDEC / AEC standard), not from a maker's document. The entry names
> the document and clause in `sourceName`, links the official copy in `sourceUrl`, and lists the fields it fills in `fields`.

The `sourceName`, `sourceUrl`, `fields`, `verification` and `retrievedDate` fields already exist. This appends to the enum only;
no existing value changes meaning.

## Data impact

The 21,654 TAS capacitor rows that cite MIL-PRF-55681 and MIL-PRF-39003 with `source: "manual"` would be rewritten to `standard`
in one fix commit once the value exists. No other stored record changes.

## Consumers to check before approval

- **Blade Runner** (TAS validator): every switch on `source` must handle the new member. A standard is a real document, so it
  counts as a citation, but not as a maker datasheet.
- **Metrics scorer** (`validator/metrics`, `scripts/metrics_spec.json`): decide whether `standard` + `valuesReadFromSource` earns
  the same traced credit as a maker document. The proposal is yes, the same credit, because the value is printed there.
- **Kelvin and the TAS tooling** that list `source` values.
- **The C++ bindings** generated from PEAS (quicktype) pick up the enum member when they are regenerated.

## Alternatives considered

1. **Keep `manual`.** This loses the distinction described above.
2. **Use `manufacturerDatasheet` with the spec URL.** This is false: the maker did not publish the document.
3. **A free-text note in `sourceName` only.** This would make consumers branch on text, which breaks the "enums, not strings" rule.

## Tests

Add these to `PEAS/tests/test_schemas.py`:

- an entry with `source: "standard"` validates;
- a misspelt member (`"standards"`) is rejected.

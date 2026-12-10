# PEAS-RFC 0007: provenance `source: "manufacturerSimulationModel"` for values taken from the maker's own simulation model

- **Status:** ACCEPTED 2026-12-10. Alf approved it on 2026-12-10. `manufacturerSimulationModel` is appended to the `source` enum
  with the description sentence below; docs/architecture.md and tests/test_schemas.py are updated.
- **Type:** Additive (non-breaking). It adds one member to the `source` enum of `PEAS/schemas/utils.json#/$defs/provenance`.
- **Consumers:** every family `$ref`s the same definition (MAS aliases it). No PEAS → module edge, no module → module edge.

## Problem

Closed-loop simulation of reference designs needs controller internals that datasheets do not print: internal compensation and
ramp, body diodes, transition thresholds, one-sided COMP clamps, integrated-switch on-resistance curves. The manufacturer's own
simulation model (TI PSpice / TINA, and similar from other makers) states them. When the model is encrypted, the values can be
measured by black-box characterisation of the model on a simulation bench (switch I-V, boot diode, COMP vs FB, on-time vs VIN);
the model is never decrypted. None of the current `source` values describes either case: `manufacturerDatasheet` is a different
document, `manual` hides the source, `derived` is arithmetic on the record itself.

## Change

Append `"manufacturerSimulationModel"` to the enum and add one sentence to the description:

> 'manufacturerSimulationModel' marks a value read from the manufacturer's own simulation model of the part (a SPICE / PSpice /
> TINA / SIMPLIS subcircuit or model library the maker publishes), or measured by black-box characterisation of that model on a
> simulation bench when the model is encrypted; it is used only for values the datasheet does not print, and the datasheet wins
> wherever both state a value. The entry names the model file and its revision in `sourceName`, links the vendor's download page
> in `sourceUrl`, states in `verificationMethod` the subcircuit element or parameter read or the characterisation bench (what was
> swept, under which conditions), and lists the fields it fills in `fields`.

## Open point (not part of this change)

A consumer cannot tell a parameter read from an open subcircuit apart from a black-box characterisation except through the
free-text `verificationMethod`. If a consumer ever has to branch on that difference, it needs an enum (a second source member or
a `verification` member), proposed separately.

## Tests

`PEAS/tests/test_schemas.py`: a read entry and a black-box entry validate; the member is in the enum and described; five
misspellings are rejected. The positive tests fail with the enum member reverted.

# PEAS-RFC 0010: shared `terminalFinish`

- **Status:** ACCEPTED 2026-12-13 (approved by Alf); extended the same day with `tin` and `leadFreeTinAlloy` (approved by Alf).
- **Type:** Additive (non-breaking). It adds one definition to `PEAS/schemas/utils.json`.
- **Consumers:** the resistor part (RAS) and the capacitor part (CAS) `$ref` it as the optional `part.terminalFinish`. It lives
  in PEAS because two modules use it.

## Problem

The same resistor or capacitor is sold with lead-free and with tin-lead terminations. The finish decides RoHS status and the
solder process, and no field records it, so a substitute with the other finish looks identical.

## Change

`terminalFinish`, a string enum: `matteTin`, `tinLead`, `gold`, `palladiumSilver`, `silver`, `nickel`. It states what the datasheet
or the ordering-code table prints. Absent means not stated. A finish outside the list is not forced into the nearest value: it is
reported, and the list is extended through a new approval.

Extension: `tin` (the sheet prints tin or "Sn" and does not say whether it is matte) and `leadFreeTinAlloy` (a tin alloy without lead,
such as Sn/Cu or "Sn base (lead free)"). Without them the KOA and Walsin chip resistors, about 470,000 parts, had no value.

## Consumers to check

Generated C++ / TypeScript bindings must be regenerated before they can read or write the field. Kelvin needs an index format bump.

## Tests

`PEAS/tests/test_schemas.py`: every member validates, other spellings are rejected. RAS and CAS test the field on a real part.

# PEAS-RFC 0008: optional `variableRange` on the expression-based behavioral natures `charge` and `flux`

- **Status:** ACCEPTED 2026-12-11. Alf approved it on 2026-12-11. `variableRange` is added as an optional property of the
  expression-based branch of `peas.json#/$defs/behavioral` (natures `charge` and `flux`); tests/test_schemas.py is updated.
- **Type:** Additive (non-breaking). One optional property on a closed object. Every record valid today stays valid.
- **Consumers:** CIAS (`CiasCircuitConverter`), which realizes these natures in ngspice. No PEAS -> module and no module -> module
  edge is created.

## Problem

CIAS realizes a `charge` Q(v) or `flux` Psi(i) expression in ngspice as an implicit state capacitor in Norton form. The
capacitor's scale S must satisfy S <= 1/(the largest slope of the expression), dQ/dv for charge or dPsi/di for flux, or the
realization loses accuracy. An expression has no intrinsic range: its largest slope is only defined over the range of values its
own variable (v or i) takes in the circuit. That range is a property of the part (its voltage or current rating), not of the
circuit or of the converter. Today the branch is closed (`nature`, `expression`) and has nowhere to state it, so CIAS either
guesses a range (forbidden: no assumed values) or takes it from a side API (a parallel path to the data).

## Change

Add to the expression-based branch, next to `expression`:

```json
"variableRange": {"type": "object", "additionalProperties": false, "required": ["minimum", "maximum"],
  "properties": {"minimum": {"type": "number"}, "maximum": {"type": "number"}},
  "description": "Range of the element's own variable (v [V] for charge, i [A] for flux) over which the expression's slope scales its implicit realization"}
```

Optional in the schema. A consumer that needs it (CIAS's ngspice emission) refuses a record without it with a typed reason
(`CiasConversionReason::VariableRangeNotStated`); it never assumes a range. `minimum < maximum` cannot be expressed in JSON Schema;
consumers check it and throw.

## Data

TAS `data/circuits.ndjson` holds 739 `charge` and 25 `flux` expression components that state no range. CIAS refuses them for
ngspice until their records state `variableRange` from the part's datasheet rating, with provenance (tracked on the TAS side).

## Tests

`PEAS/tests/test_schemas.py`: a charge and a flux record with a range validate; a record without it still validates; a range
missing a bound, with an extra key, with a string bound, as a bare number or array, or on a non-expression nature is rejected.
The positive tests fail with the property reverted.

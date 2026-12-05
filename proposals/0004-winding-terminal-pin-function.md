# PEAS-RFC 0004 — `windingTerminal`: a pin-function value for a winding end of unstated polarity

- **Status:** ACCEPTED 2026-12-05. Approved by Alf 2026-12-05, landed without the 72 h window at his
  instruction. Implemented the same day: the diff below applied unchanged to `schemas/utils.json`.
- **Type:** Additive (non-breaking). One new value in `utils.json#/$defs/pinFunction` plus one sentence of its
  description.
- **Author:** drafted 2026-12-05
- **Created:** 2026-12-05
- **Consumer:** MAS-RFC 0024 (datasheet pinout for magnetic parts,
  `MAS/proposals/0024-datasheet-pinout-for-magnetics.md`). Every edge is module → PEAS; no PEAS → module or
  module → module edge is created.

## Problem

`pinFunction` has three magnetic winding values: `windingStart`, `windingEnd`, `tap`. The first two state
**polarity**: which end of the winding carries the dot. Some magnetic datasheets number the terminals and say which
winding they belong to, but print no polarity mark. Their end terminals have no truthful value today:

- `windingStart` / `windingEnd` would assert a polarity the sheet does not give (an invented fact);
- `other` loses the fact that the pin is a winding terminal, which is what the CIAS schematic viewer and Kirchhoff
  need to connect the part;
- a magnetic-only enum in MAS is forbidden: `pinFunction` is the single vocabulary and missing values are added
  here (PEAS guard `test_no_module_local_pin_function_vocabulary`).

## Change

`utils.json#/$defs/pinFunction`:

1. Add the value **`windingTerminal`**, placed after `tap` with the other magnetic winding values.
2. Append to the description: what the four winding values mean, that `windingTerminal` is used only when the sheet
   prints no polarity mark, and that a body/orientation dot ("dot locates pin 1") is not a polarity mark.

Meaning: *an end terminal of a winding whose datasheet prints no polarity mark, so which end is the start is not
stated.* A tap stays `tap` whether or not polarity is printed (being a tap does not depend on polarity).

### Exact schema diff (applied 2026-12-05)

Against `PEAS/schemas/utils.json` at PEAS `9c405b8`. Made as a text edit of a scratch copy: the file does not
round-trip byte-for-byte through a JSON re-serialiser, so only these lines change. The description line is long;
the diff quotes it whole, existing text verbatim.

```diff
--- a/schemas/utils.json
+++ b/schemas/utils.json
@@ -1488,7 +1488,7 @@
         },
         "pinFunction": {
             "title": "pinFunction",
-            "description": "Normalized electrical ROLE of one physical terminal — the family-wide controlled vocabulary, hoisted to PEAS (2026-08) from the previously divergent module-local copies (AAS pinout.function 25-value enum, CONAS contactSystem signalRole 7-value enum, CTAS pins.function free string). One vocabulary so a controller's 'ground' and an op-amp's 'ground' are machine-comparable. This is the ROLE axis only: electrical direction is implied by the role (dataIn/dataOut), active level lives in pin.polarity, output topology in family extensions (AAS outputStage), and pad geometry in landPattern. Values are grouped: generic (signal/power/ground/shield/mechanical/noConnect/doNotConnect/other), differential pair halves, analog amplifier roles, supply rails, control, digital data/bus, power-semiconductor terminals, magnetic winding ends, resistive-element terminals, and the power-controller vocabulary merged from CTAS controllerPinFunction (2026-08; normalized on merge: gnd->ground, and the duplicate feedback/compensation/enable/address/noConnect/gate entries deduplicated). 'mechanical' is a terminal with no electrical function (mounting post, board-lock). 'doNotConnect' is a datasheet DNC (internally bonded — must stay open), distinct from 'noConnect' (not bonded). Resistive-element terminals (potentiometers, trimmers, digital potentiometers): 'terminalA' / 'terminalB' = the two ends of the resistive element (datasheet A / B, or the numbered end terminals), 'wiper' = the movable tap (W); a rheostat that brings out only one end and the wiper uses that end's role plus 'wiper'. 'tap' stays the magnetic winding tap. Thyristor terminals (2026-10): 'mainTerminal1' / 'mainTerminal2' = the two main terminals of a bidirectional thyristor (triac MT1/MT2, datasheet 'T1'/'T2' or 'A1'/'A2'; the gate is referred to MT1), and the two symmetrical terminals of a bidirectional surge protector (Bourns 'T'/'R', 'A'/'B'); an SCR uses anode/cathode/gate.",
+            "description": "Normalized electrical ROLE of one physical terminal — the family-wide controlled vocabulary, hoisted to PEAS (2026-08) from the previously divergent module-local copies (AAS pinout.function 25-value enum, CONAS contactSystem signalRole 7-value enum, CTAS pins.function free string). One vocabulary so a controller's 'ground' and an op-amp's 'ground' are machine-comparable. This is the ROLE axis only: electrical direction is implied by the role (dataIn/dataOut), active level lives in pin.polarity, output topology in family extensions (AAS outputStage), and pad geometry in landPattern. Values are grouped: generic (signal/power/ground/shield/mechanical/noConnect/doNotConnect/other), differential pair halves, analog amplifier roles, supply rails, control, digital data/bus, power-semiconductor terminals, magnetic winding ends, resistive-element terminals, and the power-controller vocabulary merged from CTAS controllerPinFunction (2026-08; normalized on merge: gnd->ground, and the duplicate feedback/compensation/enable/address/noConnect/gate entries deduplicated). 'mechanical' is a terminal with no electrical function (mounting post, board-lock). 'doNotConnect' is a datasheet DNC (internally bonded — must stay open), distinct from 'noConnect' (not bonded). Resistive-element terminals (potentiometers, trimmers, digital potentiometers): 'terminalA' / 'terminalB' = the two ends of the resistive element (datasheet A / B, or the numbered end terminals), 'wiper' = the movable tap (W); a rheostat that brings out only one end and the wiper uses that end's role plus 'wiper'. 'tap' stays the magnetic winding tap. Thyristor terminals (2026-10): 'mainTerminal1' / 'mainTerminal2' = the two main terminals of a bidirectional thyristor (triac MT1/MT2, datasheet 'T1'/'T2' or 'A1'/'A2'; the gate is referred to MT1), and the two symmetrical terminals of a bidirectional surge protector (Bourns 'T'/'R', 'A'/'B'); an SCR uses anode/cathode/gate. Magnetic winding terminals (PEAS-RFC 0004): 'windingStart' is the polarity-dot end of a winding as the datasheet schematic marks it, 'windingEnd' its other end, 'tap' an intermediate terminal; 'windingTerminal' is an end terminal of a winding whose datasheet prints no polarity mark, so which end is the start is not stated. 'windingTerminal' is never used when the polarity is known, and a body or orientation dot ('dot locates pin 1') is not a polarity mark.",
             "type": "string",
             "enum": [
                 "signal",
@@ -1537,6 +1537,7 @@
                 "windingStart",
                 "windingEnd",
                 "tap",
+                "windingTerminal",
                 "terminalA",
                 "terminalB",
                 "wiper",
```

## Rules (enforced where the value is used, i.e. by MAS-RFC 0024)

PEAS only adds the word. How a magnetic pinout must use it is MAS's schema (RFC 0024):

- a pin with function `windingTerminal` carries `windings[]` pairs **without** `end`;
- a pin with function `windingStart`, `windingEnd` or `tap` carries pairs **with** `end`;
- consequently `windingTerminal` with `end: "start"` is rejected. Justification: that pair says the polarity is
  known, and then the pin's function must be the polarity-stating `windingStart`. Allowing both would give one
  fact two spellings and break the rule that the pin function is the summary of its ends.

## Validation (run on scratch copies before landing)

- `PEAS/tests/test_schemas.py` (113 tests) passes on a scratch workspace whose PEAS `utils.json` carries the diff,
  with the other sibling repos as they are on disk. It also passes on the live tree (113).
- With MAS-RFC 0024's patched `magnetic.json`: a no-polarity example (`windingTerminal` pins, plus a `tap`) validates
  against the patched PEAS and **fails** (8 errors) against the current PEAS, so 0024 depends on this RFC.
- Rejected with both patches: `windingTerminal` with `end` start / finish / tap; `windingTerminal` with no
  `windings`; `windingStart` / `windingEnd` / `tap` without `end`; a pin whose pairs mix with-end and
  without-end entries.

## Compatibility and consumers

- Additive: no existing document changes validity. Readers that switch over `pinFunction` must handle (or reject
  loudly) one more value. Generated bindings that embed `pinFunction` (MAS.hpp once RFC 0024 lands; any family
  binding) gain one enumerator, `WINDING_TERMINAL`.
- No family other than MAS uses winding values today, so no catalogue row changes.

## Classification

MINOR (a new enum value consumers are required to accept or reject explicitly, nothing removed or tightened).
Lands **before or with** MAS-RFC 0024 (schema before the code and data that depend on it).

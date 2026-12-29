# OpenConverters Ecosystem Architecture

This document describes the full architecture of the OpenConverters component schema ecosystem, how the schemas relate to each other, and how data flows from individual component definitions to complete converter designs.

---

## Overview

The OpenConverters ecosystem defines a family of JSON schemas for describing electronic components and power converter designs. The architecture follows an object-oriented pattern:

- **PEAS** is the abstract base class
- **MAS, SAS, CAS, RAS** are the concrete implementations (one per component family)
- **TAS** is the composite that assembles components into complete designs

```mermaid
classDiagram
    class PEAS {
        <<abstract>>
        +inputs
        +outputs
        +oneOf discriminator
    }
    class MAS {
        +magnetic
        cores, coils, wire
    }
    class SAS {
        +semiconductor
        MOSFETs, diodes, IGBTs
    }
    class CAS {
        +capacitor
        MLCC, electrolytic, film
    }
    class RAS {
        +resistor
        thick film, shunt, foil
    }
    class TAS {
        +inputs
        +components
        +outputs
        whole converter
    }
    PEAS <|-- MAS
    PEAS <|-- SAS
    PEAS <|-- CAS
    PEAS <|-- RAS
    MAS --o TAS
    SAS --o TAS
    CAS --o TAS
    RAS --o TAS
```

```mermaid
flowchart TB
    subgraph OpenMagnetics
        MAS_REPO["MAS<br/>Magnetic Agnostic Structure"]
        PyOM["PyOpenMagnetics<br/>Python computation library"]
    end

    subgraph OpenConverters
        PEAS_REPO["PEAS<br/>Power Electronics Agnostic Structure<br/>(abstract base)"]
        SAS_REPO["SAS<br/>Semiconductor"]
        CAS_REPO["CAS<br/>Capacitor"]
        RAS_REPO["RAS<br/>Resistor"]
        TAS_REPO["TAS<br/>Topology<br/>(complete converters)"]
        Proteus["Proteus<br/>AI-powered design system"]
    end

    MAS_REPO -->|"referenced by"| PEAS_REPO
    SAS_REPO -->|"local ref"| PEAS_REPO
    CAS_REPO -->|"local ref"| PEAS_REPO
    RAS_REPO -->|"local ref"| PEAS_REPO
    PEAS_REPO -->|"referenced by"| TAS_REPO
    TAS_REPO -->|"used by"| Proteus
    PyOM -->|"used by"| Proteus
    MAS_REPO -->|"backed by"| PyOM
```

```mermaid
sequenceDiagram
    participant CL as component-librarian
    participant DS as Datasheets (Web)
    participant TAS as TAS/data/
    participant CD as converter-designer

    CL->>DS: Search for component datasheets
    DS-->>CL: Datasheet PDF / product page
    CL->>CL: Extract parameters per PEAS/SAS/CAS/RAS schema
    CL->>TAS: Write NDJSON entry (mosfets, diodes, caps, etc.)
    CD->>TAS: Query for components matching requirements
    TAS-->>CD: Matching components with full specs
    CD->>CD: Select best components, build converter design
```

---

## Schema Descriptions

### PEAS -- Power Electronics Agnostic Structure

**Repository**: `Power-Supply-Manufacturers-Association/PEAS/`
**Schema**: `schemas/peas.json`
**Role**: Abstract base type for all electronic components

PEAS defines the universal contract:
- Every component has `inputs` (with `inputs.designRequirements` required; operating points optional)
- `outputs` (computed results) is optional
- The root object is closed (`additionalProperties: false`) — unknown top-level keys are rejected
- Exactly one component-type key must be present: `magnetic` (MAS), `capacitor` (CAS), `semiconductor` (SAS), `resistor` / `varistor` (RAS), `controller` (CTAS), `connector` (CONAS), `analog` (AAS), or the PEAS-native `behavioral` / `transmissionLine` primitives

The `oneOf` discriminator pattern allows polymorphic references: any code or schema that accepts an PEAS document can handle any component type without knowing which one it is in advance.

**Schema ID**: `https://psma.com/peas/peas.json`

---

### MAS -- Magnetic Agnostic Structure

**Repository**: `OpenMagnetics/MAS/`
**Schema**: `schemas/MAS.json`
**Role**: Inductors, transformers, and chokes

MAS is the most mature schema in the ecosystem. It describes:
- **Core**: shape (ETD, PQ, RM, E, toroid, planar), material (N87, 3C95, High Flux, MPP), gapping, stacking
- **Coil**: turns, parallels, wire type (round, litz, foil), insulation layers, bobbin
- **Operating conditions**: frequency, voltage/current waveforms, temperature

MAS includes extensive databases of standard components (500+ core shapes, 50+ ferrite materials, 50+ powder materials, 200+ wire types) and is backed by computation libraries:
- **PyOpenMagnetics** (Python) -- core loss (iGSE), winding loss (Dowell), thermal modeling
- **MKF** (C++) -- high-performance simulation engine

The three-section pattern (`inputs` + `magnetic` + `outputs`) that MAS established became the template for all other component schemas.

**Schema ID**: `https://psma.com/mas/MAS.json`
**Component key in PEAS**: `magnetic`

---

### SAS -- Semiconductor Agnostic Structure

**Repository**: `OpenConverters/SAS/`
**Schema**: `schemas/SAS.json`
**Role**: MOSFETs, diodes, IGBTs, BJTs, thyristors (SCR, triac, sidac, diac, surge protector), JFETs, optocouplers, power modules

SAS describes semiconductor devices used in power converters:
- Device identification (part number, technology, package)
- Electrical parameters (voltage ratings, current ratings, on-resistance, threshold voltage)
- Switching characteristics (rise/fall times, gate charge, reverse recovery)
- Thermal parameters (junction-to-case, junction-to-ambient thermal resistance)
- SPICE model parameters

**Schema ID**: `https://psma.com/sas/SAS.json`
**Component key in PEAS**: `semiconductor`

---

### CAS -- Capacitor Agnostic Structure

**Repository**: `OpenConverters/CAS/`
**Schema**: `schemas/CAS.json`
**Role**: Ceramic, electrolytic, and film capacitors

CAS describes capacitor components:
- Capacitor technology (MLCC, aluminum electrolytic, polymer, film)
- Electrical parameters (capacitance, voltage rating, ESR, ESL, dissipation factor)
- Bias derating (DC bias effect on MLCC capacitance)
- Temperature characteristics (X5R, X7R, C0G, etc.)
- Ripple current ratings and lifetime models

**Schema ID**: `https://psma.com/cas/CAS.json`
**Component key in PEAS**: `capacitor`

---

### RAS -- Resistor Agnostic Structure

**Repository**: `OpenConverters/RAS/`
**Schema**: `schemas/RAS.json`
**Role**: Thin film, thick film, wirewound, shunt, foil, and other resistors

RAS describes resistor components:
- Technology type (thinFilm, thickFilm, wirewound, carbonComposition, metalOxide, foil, shunt)
- Electrical parameters (resistance, tolerance, TCR, power rating, max voltage)
- SPICE model parameters (r, tcr1, tcr2)
- Power derating curves (temperature vs. allowable power fraction)
- Mechanical dimensions and assembly type

**Schema ID**: `https://psma.com/ras/RAS.json`
**Component key in PEAS**: `resistor`

---

### CTAS -- Controller Agnostic Structure

**Repository**: `OpenConverters/CTAS/`
**Schema**: `schemas/CTAS.json`
**Role**: Control ICs -- PWM / multiphase / LLC / PFC / phase-shift / sync-rectifier controllers, isolated & non-isolated gate drivers, digital/PMBus controllers, shunt regulators, voltage references, current-sense & isolated amplifiers, hot-swap / eFuse controllers

CTAS describes the control-IC half of a converter, with one agnostic schema discriminated internally on `function.category`:
- Functional class, intended topologies, modulation / conduction mode, channel & phase count
- Common electricals (supply, switching-frequency band, duty, reference, soft-start) plus category-gated capability sub-objects (`gateDrive`, `isolation`, `currentMode`, `shuntReference`, `hotSwap`, `senseAmplifier`, `syncRectifier`, `pfc`, `loadLine`, ...)
- On-die protections, slim pin map, digital interface + telemetry, thermal / mechanical / compliance

CTAS was extracted from the former inline `PEAS/schemas/controller.json` branch; PEAS now references it by `$id`. CTAS owns the controller-family vocabularies and reuses the PEAS shared primitives.

**Schema ID**: `https://psma.com/ctas/CTAS.json`
**Component key in PEAS**: `controller`

---

### TAS -- Topology Agnostic Structure

**Repository**: `OpenConverters/TAS/`
**Schema**: `schemas/TAS.json`
**Role**: Complete power converter designs

TAS is the top-level schema that assembles individual components into a complete converter design:

- **inputs**: Converter-level requirements (input voltage range, output voltage/current, efficiency targets, topology selection, switching frequency)
- **components**: A list of PEAS-typed components with circuit roles and a netlist defining how they connect
- **outputs**: Converter-level results (efficiency, loss breakdown, waveforms, thermal map)

Each component in the `componentList` has:
- `name`: Reference designator (e.g., "T1", "Q1", "C1", "R1")
- `role`: Circuit function (e.g., `mainTransformer`, `highSideSwitch`, `outputCapacitor`, `currentSenseResistor`)
- `data`: Either a full PEAS document inline, or a string path/URI to an external PEAS file

The `netlist` section defines circuit topology by listing nodes and connecting component pins to those nodes.

**Schema ID**: `https://psma.com/tas/TAS.json`

---

## The Inputs-Component-Outputs Pattern

Every schema in the ecosystem follows the same three-section pattern established by MAS:

```
+-----------+     +-------------+     +-----------+
|  inputs   |  +  |  component  |  =  |  outputs  |
+-----------+     +-------------+     +-----------+
| Operating |     | Physical    |     | Computed  |
| conditions|     | description |     | results   |
+-----------+     +-------------+     +-----------+
```

| Schema | Input Examples | Component Key | Output Examples |
|--------|---------------|---------------|-----------------|
| MAS | Inductance, frequency, waveforms | `magnetic` | Core loss, winding loss, flux density |
| SAS | Voltage, current, switching freq. | `semiconductor` | Conduction loss, switching loss, Tj |
| CAS | Ripple current, DC bias, frequency | `capacitor` | ESR loss, lifetime, effective capacitance |
| RAS | Voltage, current, temperature | `resistor` | Power dissipation, temperature rise |
| TAS | Vin, Vout, Iout, topology | `components` | Efficiency, total losses, waveforms |

This separation enables reuse: the same physical component (e.g., an ETD34 transformer) can be evaluated under different operating conditions by changing only the `inputs` section.

---

## Data Organization

Each component schema repository follows a consistent directory structure:

```
<Schema>/
+-- schemas/          # JSON Schema definitions
+-- data/             # Manufacturing building blocks (series, families, templates)
+-- examples/         # Example documents
+-- docs/             # Documentation
```

### Important: data/ vs. TAS/data/

Component-level `data/` directories contain **manufacturing building blocks** -- parametric families, series definitions, and templates that describe what manufacturers offer. These are the raw materials for component selection.

`TAS/data/` contains **finished converter designs** -- complete assemblies with specific components selected for specific applications. This is where selected, configured components end up as part of a working design.

---

## Reference Pattern (Inline vs. Path)

Throughout the ecosystem, data can be provided in two ways:

### Inline (embedded directly)

```json
{
    "name": "T1",
    "role": "mainTransformer",
    "data": {
        "inputs": { "..." },
        "magnetic": { "..." },
        "outputs": []
    }
}
```

### By Reference (path or URI)

```json
{
    "name": "T1",
    "role": "mainTransformer",
    "data": "components/T1_flyback_transformer.json"
}
```

This pattern originates from MAS, where core shapes and materials can be specified by standard name (e.g., `"ETD 34"`, `"N97"`) or by providing full dimensional/property data inline. TAS extends this pattern to entire component documents.

---

## Cross-Repository Dependencies

```mermaid
flowchart TD
    PEAS["PEAS (peas.json, utils.json)"]
    MOD["Component modules: MAS, CAS, SAS, RAS, CTAS, CONAS, AAS, TDAS, EMAS, TMAS, FAS, RFAS"]
    CIAS["CIAS"]
    TAS["TAS"]
    COAS["COAS"]

    MOD -->|"$ref shared types in utils.json"| PEAS
    PEAS -->|"peas.json oneOf only"| MOD
    CIAS --> PEAS
    TAS --> CIAS
    COAS --> TAS
```

- Every cross-repository `$ref` is an absolute `https://psma.com/<repo>/...` URI, never a relative path
- `utils.json` never references a module; `peas.json`, the polymorphic container, references every module's root
- A module references PEAS and never another module
- TAS references PEAS via its URI (`https://psma.com/peas/peas.json`)
- Proteus (the AI design system) orchestrates the entire ecosystem, using all schemas and computation libraries to produce complete converter designs

---

## Adding a New Component Type

To add a new component type (e.g., a connector or sensor schema):

1. Create a new repository under OpenConverters (e.g., `XAS/`)
2. Define the component schema following the `inputs` + `<type>` + `outputs` pattern
3. Add a new branch to the `oneOf` discriminator in `PEAS/schemas/peas.json`
4. Add corresponding roles in `TAS/schemas/components.json`

The PEAS abstraction means that TAS and all higher-level tools automatically support the new type once PEAS is updated.
## Provenance (data-source trail)

Every `datasheetInfo` carries an optional `provenance` array recording where its data
came from. Optional and closed, so records without it remain valid. Each entry:

| field | meaning |
|---|---|
| `source` | `manufacturerDatasheet` · `manufacturerParametric` · `manufacturerDatabase` · `distributor` · `librarianEnrichment` · `scrape` · `manual` · `derived` (computed from other fields of the same record — never measured) · `convention` (fixed by an agreed convention of the data set where no document of the record states the value, e.g. a 25 °C room-temperature ambient — neither measured, read, nor computed; names the convention in `derivation` and the fields it fills in `fields`) · `standard` (read from a published standard or specification that governs the part — MIL-PRF/MIL-STD and slash sheets, IEC/EN/UL/JEDEC/AEC — not from a maker's document; names the document and clause in `sourceName`, links the official copy in `sourceUrl`) · `manufacturerSimulationModel` (read from the manufacturer's own simulation model of the part — a SPICE/PSpice/TINA/SIMPLIS subcircuit the maker publishes — or measured by black-box characterisation of that model when it is encrypted; only for values the datasheet does not print, the datasheet wins on conflict; names the model file and revision in `sourceName`, links the vendor's download page in `sourceUrl`, states the subcircuit element/parameter read or the characterisation bench in `verificationMethod`) |
| `derivation` | for `source='derived'`: the exact rule and inputs the value was computed from — the assumption record; for `source='convention'`: the convention applied (optional otherwise) |
| `sourceName` | human-readable source, e.g. `"TI parametric API"`, `"WE - Passive Components.mdb"`, `"DigiKey"` |
| `sourceUrl` | URL the value came from (optional) |
| `retrievedDate` | `YYYY-MM-DD` (optional) |
| `fields` | which `datasheetInfo` fields this source supplied — for mixed-source records (optional) |
| `verification` | how far the claim was confirmed, weakest to strongest: `notAttempted` · `sourceUnreachable` · `documentUnreadable` · `citationOnly` · `existenceConfirmed` · `seriesConfirmed` · `partNamed` · `digitizedFromGraph` (curve points read off a plotted graph because the manufacturer publishes them in no numeric form) · `valuesReadFromSource`; plus `disproven` and `inferredNotVerified` |

It is a **list**: a record may combine sources (e.g. specs from the datasheet, a rated
voltage from a distributor, a missing field back-filled by librarian enrichment). The
canonical definition lives in `PEAS/schemas/utils.json#/$defs/provenance` (MAS's
`MAS/schemas/utils.json` aliases it by `$ref`).

Example: two entries citing a manufacturer simulation model, one parameter read from an
open subcircuit and one value characterised from an encrypted model (PEAS-RFC 0007):

```json
"provenance": [
  {"source": "manufacturerSimulationModel",
   "sourceName": "<PART> PSpice Transient Model (<file>.lib, rev. <r>)",
   "sourceUrl": "https://www.ti.com/product/<PART>#design-tools-simulation",
   "verificationMethod": "internal ramp-compensation current source read from the subcircuit",
   "fields": ["<field path filled>"],
   "verification": "valuesReadFromSource", "verificationDate": "2026-12-10"},
  {"source": "manufacturerSimulationModel",
   "sourceName": "<PART> PSpice Transient Model (encrypted, rev. <r>)",
   "sourceUrl": "https://www.ti.com/product/<PART>#design-tools-simulation",
   "verificationMethod": "black-box bench: high-side switch I-V swept at VIN 48 V, 25 C; on-resistance from the slope",
   "fields": ["<field path filled>"],
   "verification": "valuesReadFromSource", "verificationDate": "2026-12-10"}
]
```

The `<...>` placeholders stand for the real model file, revision, part and field paths.

## Pinout and land pattern (hoisted 2026-08)

`utils.json` carries the family-wide per-terminal and land-pattern types, consolidated
from five previously divergent module-local representations (AAS `pinout`, CTAS
`pins`/`controllerPinFunction`, CONAS `pcbFootprint`, CONAS `signalRole`; MAS
`bobbin.pinout` stays module-side — it is a bobbin manufacturing spec, and MAS adoption
for finished magnetics is proposed via MAS-RFC 0010):

| def | what |
|---|---|
| `pinFunction` | THE single 108-value role vocabulary (generic + differential + amplifier (incl. the FDA output common-mode input `vocm` and the VGA analog gain-control input `gainControl`, 2026-12) + supply + control + digital + power-semiconductor (incl. triac `mainTerminal1`/`mainTerminal2`, 2026-10) + magnetic winding terminals `windingStart`/`windingEnd`/`tap`, plus `windingTerminal` for a winding end whose datasheet prints no polarity mark (PEAS-RFC 0004, 2026-12) + resistive-element terminals `terminalA`/`terminalB`/`wiper` (2026-10, for potentiometers and digital potentiometers) + the merged CTAS power-controller group). Missing values are ADDED here — never forked locally. |
| `pin` | `(pin, name, function, polarity)` — an OPEN mixin base (like `datasheetInfoPartBase`); consumers seal with `unevaluatedProperties: false`, and may extend via `allOf` (AAS adds `outputStage`). |
| `pinout` | pre-sealed array of `pin`, for direct unextended use. |
| `landPatternPad` | one pad/hole: `id` (joins `pinout[].pin`), `x`/`y` (m), `rotation` (degrees — documented SI exception matching MAS coil), `shape` (pure geometry), `width`/`height`, `drill`/`slotLength`/`plated` (through-board character kept separate from shape). |
| `landPattern` | the datasheet's recommended pattern: `pattern` hint, `originDatum`, `recommendedBoardThickness`, `pads[]`. Distinct from CAS's scalar `footprint` (an area in m²), which deliberately keeps a different name. |

Two guard tests in `tests/test_schemas.py` enforce single-definition:
`test_no_module_local_pinout_or_landpattern` (fails on any module schema re-declaring a
designator+function properties set or a pads[]-with-x/y array) and
`test_no_module_local_pin_function_vocabulary` (fails on any module-local enum carrying
the telltale role values).

## Surge waveform (PEAS-RFC 0003, 2026-10)

`utils.json#/$defs/surgeWaveform` is the shared string enum naming the standardised test
impulse a surge/pulse rating or a clamping measurement is stated at. It is in PEAS because
three modules use it: SAS diode (`peakPulseCurrentWaveform`, `peakPulsePowerWaveform`,
`clampingWaveform`) and thyristor (`peakPulseCurrents[].waveform`), RAS varistor (`surgeWaveform`) and EMAS protection (`pulseRating.waveform`,
the GDT/spark-gap/SPD surge ratings). The values are identifiers as
datasheets print them, not quantities, so the SI rule does not apply (same reasoning as the
`pollutionDegree` strings). Each label names ONE wave of its standard — not always the current —
with one exception, `10/700` (amended 2026-10-18, see the RFC):

| value | wave it names | standard |
|---|---|---|
| `8/20` | current (combination-wave short-circuit current) | IEC 61000-4-5 |
| `10/1000` | current | IEC 61643-321 / Telcordia GR-1089 |
| `10/350` | current (lightning current) | IEC 62305-1 / IEC 61643-11 Class I |
| `2/10` | current | Telcordia GR-1089 |
| `5/320` | current (short-circuit current of the 10/700 generator) | ITU-T K.20 / K.21 / K.44 |
| `10/700` | **voltage** (open circuit) on a voltage condition; on a **current** rating, the current the 10/700 generator drives, as GDT/TSPD datasheets print it ("200 A, 10/700 µs") | ITU-T K.20 / K.21 / K.44 |
| `10/560` | current | FCC Part 68 / GR-1089 |
| `9/720` | **voltage** (open circuit) | FCC Part 68 |
| `10/160` | current | GR-1089 |
| `TLP 100 ns` | rectangular 100 ns transmission-line pulse | ANSI/ESD STM5.5.1 |
| `5/310` | current (of the 10/700 generator, as older ITU-T editions and Bourns/Littelfuse print it; the same generator `5/320` names, kept as printed) | ITU-T K.20 / K.21, FTZ R12 |
| `5/200` | current (of the VDE 0433 10/700 generator) | VDE 0433 |
| `0.2/310` | current (of the I3124 0.5/700 generator) | I3124 |
| `10/360` | current, as SIDACtor-class protector surge tables print it (Eaton SMCP, Littelfuse) | -- |
| `4/250` | current (of the 10/700 generator, as Bourns prints it for the "simultaneous" surge line of the TISP4xxxJ3BJ; the "single" line beside it is `5/310`; kept as printed) | ITU-T K.20 / K.21 |

ISO 7637 / ISO 16750 pulses and IEC 61000-4-2 ESD discharges are not members (ESD ratings
live in SAS `esdVoltageContact`/`esdVoltageAir`). A waveform outside the list cannot be
recorded: the condition is left absent rather than approximated. **Absent never means a
default** — it means the record does not state the waveform.

`10/700` and `5/320` are never converted into each other. A current line printed as
"10/700" is stored as `10/700`, and a datasheet that prints the current wave by its own shape
keeps `5/320`. Consumers that compare ratings (Blade Runner cohorts, the TVS pulse-product
check) compare only equal labels, so the two labels form separate cohorts.

## Isolation rating (hoisted 2026-10)

`utils.json#/$defs/isolationRating` is the galvanic-isolation barrier rating of any part that
carries a signal, a measurement or power across an insulation barrier. It moved here from CTAS
`controller.json` because three modules now use it: CTAS isolated controllers / gate drivers,
and AAS `digitalIsolator`, `currentSensor`, `adc` and `differenceAmplifier` (isolated converters
and amplifiers). Every family places it at `datasheetInfo.electrical.isolation`, so one checker
(Blade Runner) reads all of them. CTAS keeps `#/$defs/isolationRating` as a pure `$ref` alias.

The CTAS key names were kept unchanged, so the controller rows that already carry the block
needed no migration: `isolationType`, `withstandVoltageRms`, `workingVoltage`, `surgeVoltage`,
`cmti`, `barrierCapacitance`, `creepage`, `clearance`. `isolationType` now uses the PEAS
`isolationClass` enum (functional / basic / supplementary / double / reinforced). The old
CTAS value `none` was dropped: no row used it, and a non-isolated part omits the block.

New optional keys: `withstandVoltageDuration` (s), `workingVoltageRms` (V_IOWM), `transientVoltage`
(V_IOTM), `impulseVoltage` (V_IMP / U_Ni), `barrierResistance` (R_IO), `distanceThroughInsulation`,
`comparativeTrackingIndex` (V, lower bound of the stated range), `materialGroup` (I / II / IIIa / IIIb),
`pollutionDegree`, and `ratedInsulationVoltage[]` (`{voltage (req, V RMS), insulationClass,
overvoltageCategory, pollutionDegree, standard}`, one entry per insulation-coordination row).

The block is closed. Peak and RMS are fixed by each key's name and never mixed:
`workingVoltage`, `transientVoltage`, `impulseVoltage` and `surgeVoltage` are peak (or DC);
`withstandVoltageRms` and `workingVoltageRms` are RMS. Distances are in m, capacitance in F,
resistance in Ohm and CMTI in V/s. Optocouplers, when they get a family, will reuse this block unchanged.

## Cooling parts by URI (TMAS, 2026-10)

Heatsinks, thermal interface materials, fans and heatsink mounting hardware are TMAS parts
(`thermalManagement` discriminator, `https://psma.com/tmas/`). The PEAS cooling conditions
(`heatsinkCooling`, `coldPlateCooling`, `forcedConvectionCooling`) describe the cooling a
component sees; they can now NAME the part that provides it through the optional `part`
(heatsink, cold plate, fan) and `interfacePart` (the interface material under a heatsink or a
cold plate). PEAS may not `$ref` a module, so the link is a string in the new
`utils.json#/$defs/partUri` grammar, `'<catalogue>.ndjson?<key>=<value>'` (one key=value pair,
e.g. `TAS/data/thermal_management.ndjson?partNumber=577202B00000G`) or
`'<catalogue>.ndjson?partNumber=<value>&manufacturer=<value>'` when several manufacturers state the
same part number, with `%`, `&`, `=` and `?` percent-encoded inside a value: the same grammar as
the URI branch of a CIAS component's `data`. The schema checks the grammar only;
that the record exists is the referential-integrity pass's job.

The thermal numbers stay required and stay the numbers the thermal model uses:
`thermalResistance` on a heatsink is the value read off the named part's curve at the design
condition, `velocity` on forced convection is the air velocity where the named fan's P-Q curve
meets the system's pressure drop. The URI is traceability, not a substitute for the number.

## RF bands, filters and antennas (FAS / RFAS, 2026-11-29)

Approved by Alf on 2026-11-29 (`TAS/docs/proposals/2026-11-29-peas-rf-band.md`,
`-filters.md`, `-antennas.md`, `-leds.md`; MAS-RFC 0022). Four RF families share one way of
stating a datasheet's per-band table, so the building blocks live in `utils.json`:

- `rfBandBase`: one band (one datasheet column). `frequency` gives the band edges in Hz
  (`minimum` / `maximum`; `nominal` only for a printed centre frequency), plus `name`,
  `insertionLoss`, `returnLoss`, `vswr`. It is an OPEN base: each module composes it by `allOf`
  with its own fields (RFAS `rfFilterPassband` and `antennaBand`, MAS balun bands) and seals
  the result with top-level `unevaluatedProperties: false`. Return loss and VSWR are stored as
  printed and never converted into each other.
- `rfAttenuationPoint`: one out-of-band attenuation / rejection row (`frequency` as a point
  or range in Hz, `attenuation` in dB; `minimum` = guaranteed, `nominal` = typical). Closed.
- `rfPowerRating`: RF power handling in W (`power`, optional `temperature` in °C and `signal`
  ∈ `continuousWave` / `peak` / `average`). A sheet printing dBm is converted to W. Closed.
- S-parameters stay pointers (`sParameterReference`), never payloads.

**Units: two documented SI exceptions.** RF losses, gains and ratios are in **dB** (gains in
**dBi**), stored as positive magnitudes as printed ("return loss < -10 dB" is
`returnLoss.minimum = 10`), the same kind of exception as acoustic noise in dBA. Phase angles
printed in degrees (MAS balun `phaseBalance`) are stored in **degrees**, documented at the
field. Every other quantity stays SI (Hz, W, Ω, °C, efficiency as a fraction).

**Two new modules and discriminators.**

| Discriminator | Module | `$id` base | Families (key inside the part) |
|---|---|---|---|
| `filter` | FAS, Filter Agnostic Structure | `https://psma.com/fas/` | `powerLineFilter` (provisional field set), `signalLineFilter` |
| `rf` | RFAS, RF Agnostic Structure | `https://psma.com/rfas/` | `antenna`, `rfFilter` |

Both follow the key-discriminated SAS / TDAS pattern: the part object holds exactly one family
key, or is the empty pre-sourcing seed `{}`, so a new family joins as a new key without a PEAS
edit. `peas.json` carries a `oneOf` branch, a root `properties` entry and an `allOf` pin of
`inputs.designRequirements` to the module's requirement schema for each. Catalogue records live
in `TAS/data/filters.ndjson` (`{"filter": {...}}`) and `TAS/data/rf.ndjson` (`{"rf": {...}}`).
RF filters were drafted under FAS and moved to RFAS the same day (Alf, 2026-11-29): FAS is
the EMI-filter module (the IEC 60939 world), RFAS the RF module. Boundaries: baluns are MAS (subtype `balun`, RFC 0022), LEDs are SAS (`led` device), simple
feedthrough capacitors stay CAS and filtered connectors stay CONAS.

## Distributor price breaks

`distributorInfo.priceBreaks[]` lists the quantity tiers a distributor (or the manufacturer,
when `name` is the manufacturer) quotes for the part: the unit price that applies from
`quantity` pieces up to the next tier. `cost` stays the single headline unit cost, `stock` /
`quantity` the pieces available, `moq` the minimum order; `updatedAt` dates the tiers.

```json
"distributorsInfo": [
    {"name": "Texas Instruments", "reference": "INA510M05QDBVRQ1",
     "link": "https://www.ti.com/product/INA510-Q1",
     "priceBreaks": [
         {"quantity": 1,    "unitPrice": 0.598, "currency": "USD"},
         {"quantity": 100,  "unitPrice": 0.46,  "currency": "USD"},
         {"quantity": 250,  "unitPrice": 0.339, "currency": "USD"},
         {"quantity": 1000, "unitPrice": 0.242, "currency": "USD"}],
     "updatedAt": "2026-12-06"}
]
```

| key | | meaning |
|---|---|---|
| `quantity` | required | integer >= 1, the tier's lower bound in pieces |
| `unitPrice` | required | number >= 0, price per piece at this tier |
| `currency` | required | ISO 4217 code, the same `^[A-Z]{3}$` rule as `currencyAmount.currency` (it `$ref`s it) |

The tier's upper bound is the next entry's `quantity`; it is not stored. The def is
`priceBreak` in `PEAS/schemas/utils.json`; every family reaches it through the one
`distributorInfo` def, so no module schema changes.

## Orderable codes

`manufacturerInfo.orderableCodes[]` lists every orderable code the manufacturer prints for the
part besides `reference`: TI's orderable part numbers under a generic part number, Infineon's
ordering codes under a product name, reel and tray variants. One record per part, many codes:
a code is not a second part, so it never gets its own row, and a code whose data differ from the
record's is a different part and gets its own record.

```json
"orderableCodes": [
    {"code": "AIDK16S65C5ATMA1", "package": "PG-TO263-2", "status": "obsolete"},
    {"code": "UCC21520DWR"}
]
```

| key | | meaning |
|---|---|---|
| `code` | required | exactly as the manufacturer prints it (case, `-`, `/`, spaces kept) |
| `packing` | optional | `packingKind`: `tape-and-reel`, `ammo-pack`, `tray`, `tube`, `bulk` |
| `quantity` | optional | pieces per packing unit, as stated for this code |
| `package` | optional | the manufacturer's package name for this code |
| `status` | optional | the code's own status (`manufacturerInfo.status` enum) |

Only `code` is required; the others are written when the manufacturer states them for that
code, never read off letters in the code. Evidence goes in the record's `provenance[]` with
`fields: ["manufacturerInfo.orderableCodes"]`, as for `substitutesInfo`. The defs live in
`PEAS/schemas/utils.json` (`orderableCode`, `packingKind`); every family's closed
`manufacturerInfo` wires the property next to `orderCode`, and MAS inherits it through its
`allOf`. `orderCode` (one string) is unchanged.

## Aliases

`manufacturerInfo.aliases[]` keeps other spellings of THIS part's identifier so that a search
finds the part under them: the spelling this catalogue stored before the record was renamed to
the manufacturer's form, a distributor's spelling, a typo in the manufacturer's own document.
An alias is never an identity: it is not used for duplicate checks, joins or matching one record
to another (a hyphen can be identity: Eaton 10BJ6-0A is not 10BJ60A). A code the manufacturer
prints as orderable is not an alias; it goes in `orderableCodes`.

```json
"manufacturerInfo": {
    "name": "KEMET",
    "reference": "SBC1-220-132",
    "aliases": [
        {"spelling": "SBC1220132", "kind": "previousCatalogueSpelling",
         "note": "catalogue spelling before the rename to the datasheet's hyphenated form"}
    ]
}
```

| key | | meaning |
|---|---|---|
| `spelling` | required | the other spelling, exactly as written where it was found |
| `kind` | required | `previousCatalogueSpelling` (this catalogue's spelling before a rename), `distributorSpelling` (a distributor lists the part under it), `datasheetTypo` (the manufacturer's document misprints it) |
| `note` | optional | short human note (which distributor, which page); not evidence |

The evidence goes in the record's `provenance[]` with `fields: ["manufacturerInfo.aliases"]`.
The def is `partNumberAlias` in `PEAS/schemas/utils.json`; every family that extends PEAS
`manufacturerInfo` by `allOf` inherits the property, so no module schema changes. COAS
`converter.json` copies the PEAS manufacturerInfo properties one by one, by pointer, into a
closed object, so it lists `aliases` itself (its `test_manufacturer_info_carries_every_peas_field`
guards that).

## Curve families

A datasheet often plots one characteristic at several conditions: V_F(I_F) at Tj = 25, 125
and 175 degC, R_DS(on)(I_D) at V_GS = 4.5 and 10 V, Z_th at several duty cycles. A curve slot
of type `curveOrFamily` holds either one `curve` (the shape every slot had before) or a
`curveFamily`: an array of two or more `conditionedCurve`s, each a `curve` whose `conditions`
is required and non-empty. The two branches differ by JSON type, so the `oneOf` cannot
misclassify. Members must state different condition values; JSON Schema cannot compare
members, so the ingest gate checks it (`uniqueItems` only rejects exact copies). One curve
stays one `curve`: a one-member family is rejected, so a record has one spelling.

The defs live in `PEAS/schemas/utils.json` (`conditionedCurve`, `curveFamily`,
`curveOrFamily`); `curve` itself is unchanged. SAS uses `curveOrFamily` for every slot of
its MOSFET, diode, IGBT and module `curves`; other modules keep `curve` until they need it.

## Frequency curves (approved 2026-12-23)

A measured or plotted response versus frequency (insertion loss, return loss, crosstalk,
common-mode rejection, impedance) is a `frequencyCurve`. It has the same `xData` / `yData` paired
arrays as `curve` (xData = frequency in Hz, strictly positive, at least two points), but its
labels and conditions are typed:

| Field | Type | Required | Description |
|---|---|---|---|
| `quantity` | `frequencyCurveQuantity` (`insertionLoss`, `returnLoss`, `crosstalk`, `commonModeRejection`, `impedance`) | Yes | What yData measures. Loss quantities are positive dB magnitudes (the `rfBandBase` dB exception). `insertionLoss` covers the whole sweep (an attenuation or S21 plot is stored here, never twice). |
| `unit` | `dB` \| `Ohm` | Yes | Tied to quantity: `dB` for the four loss quantities, `Ohm` for impedance. A mismatch is rejected. |
| `basis` | `frequencyCurveBasis` (`typical`, `minimumLimit`, `maximumLimit`) | Yes | Typical response, or a guaranteed limit line. A two-sided mask is two curves. |
| `excitationPort` | string | Yes | Port driven, named as the sheet or pinout names it. |
| `responsePort` | string | Transfer quantities only | Required for `insertionLoss`, `crosstalk`, `commonModeRejection`; forbidden for `returnLoss`, `impedance`. |
| `conditions` | object (closed): `referenceImpedance` Ω, `temperature` °C, `dcBiasCurrent` A | Yes for dB quantities | `referenceImpedance` is required for every dB quantity. Other keys are absent when not stated. |
| `xData` | numberArray | Yes | Frequency in Hz. |
| `yData` | numberArray | Yes | Values in `unit`, index-aligned with xData. |

Equal array lengths, strictly increasing xData and the sign of dB values are checked by the
ingest gate (JSON Schema cannot compare arrays). Families narrow `quantity` to their own
subset at the slot: RFAS `rfFilter.electrical.frequencyCurves` (insertionLoss, returnLoss,
impedance) and CONAS `familyDataInterface.frequencyCurves` (insertionLoss, returnLoss,
crosstalk, commonModeRejection; RJ45 magnetic jacks only). `curve` is unchanged.

## Climatic category, approvals, MTBF, derating curve

Four facts that filters, capacitors, inductors, varistors, sensors and connectors all print. The defs
live in `PEAS/schemas/utils.json`; a module adds a property that `$ref`s them where it needs one.

**`climaticCategory`** (IEC 60068-1). `25/100/21` means -25 °C / +100 °C / 21 days of damp heat. The
first number is printed without its minus sign, so a positive lower temperature is rejected.
`dampHeatDays` is optional: some sheets print the temperatures only. It is not the operating range.

```json
{"lowerCategoryTemperature": -25, "upperCategoryTemperature": 100, "dampHeatDays": 21}
```

**`approval`**. One approval the part holds: `mark` (required, enum `approvalMark`), `certificateNumber`
as printed, `standards[]` as `complianceTarget`. One entry per mark and number. "Designed according
to UL 1283" is not an approval, and neither is the UL file of a plastic used in the part. Würth
810912006 prints `cURus E502193 [UL 60939-3/ CSA C22.2 NO. 8-13]`:

```json
{"mark": "cURus", "certificateNumber": "E502193",
 "standards": [{"standard": "UL 60939-3"}, {"standard": "CSA C22.2 NO. 8-13"}]}
```

**`reliabilityDeclaration`**. A predicted MTBF in hours, with its `standard` (`reliabilityStandard`) and
`conditions` (`ambientTemperature` °C, `loadFraction`, `confidence`). `mtbfIsMinimum` is true when
the sheet prints a bound (`> 200'000 h`, `1631.5K hrs min.`). A certified failure-rate level is
`qualifiedReliability` instead.

```json
{"mtbf": 200000, "mtbfIsMinimum": true, "standard": "MIL-HDBK-217F"}
```

**`deratingCurve`**. Fraction of a rating against temperature: `temperature[]` in °C, `amplitude[]` with
1 = full rating (divide a percent plot by 100). The slot's name and description say which rating and
which temperature. It is the shape RAS and CONAS each defined; `amplitude` has no upper limit here
because TDK plots Iop/IR above 1 below the rated temperature. `curve` is not used: its labels are
free text, so nothing would say whether 80 is a percentage or amperes. Equal lengths and rising
temperatures are for the ingest gate to check.

```json
{"temperature": [0, 40, 100], "amplitude": [1, 1, 0]}
```

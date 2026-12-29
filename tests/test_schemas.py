"""PEAS schema tests: meta-validation, full cross-repo $ref resolution, per-discriminator
fixtures, and regression guards for the 2026-07 review fixes (H1/H2/H13).

PEAS is the base of the whole family (9 consumers) and previously had no tests. Run from
the PEAS repo root with the sibling repos checked out alongside (the PSMA workspace layout):

    pip install pytest jsonschema referencing
    pytest tests/ -q
"""
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

REPO = Path(__file__).resolve().parents[1]
WORKSPACE = REPO.parent
SIBLINGS = ["PEAS", "MAS", "CAS", "SAS", "RAS", "AAS", "CTAS", "CONAS", "TDAS", "EMAS", "TMAS", "FAS", "RFAS", "TAS", "CIAS", "COAS"]
PEAS_SCHEMAS = sorted(REPO.glob("schemas/**/*.json"))


def build_registry():
    resources = []
    for repo in SIBLINGS:
        sdir = WORKSPACE / repo / "schemas"
        if not sdir.is_dir():
            continue
        for path in sdir.rglob("*.json"):
            doc = json.loads(path.read_text())
            if "$id" in doc:
                resources.append((doc["$id"], Resource.from_contents(doc, default_specification=DRAFT202012)))
    return Registry().with_resources(resources)


@pytest.fixture(scope="session")
def registry():
    return build_registry()


@pytest.fixture(scope="session")
def peas(registry):
    return Draft202012Validator(json.loads((REPO / "schemas/peas.json").read_text()), registry=registry)


def valid(v, doc):
    return not list(v.iter_errors(doc))


# --- hygiene ------------------------------------------------------------------


@pytest.mark.parametrize("path", PEAS_SCHEMAS, ids=lambda p: str(p.relative_to(REPO)))
def test_meta_validates(path):
    Draft202012Validator.check_schema(json.loads(path.read_text()))


def test_every_ref_resolves(registry):
    def walk(node, out):
        if isinstance(node, dict):
            if "$ref" in node:
                out.append(node["$ref"])
            for v in node.values():
                walk(v, out)
        elif isinstance(node, list):
            for v in node:
                walk(v, out)
    for path in PEAS_SCHEMAS:
        doc = json.loads(path.read_text())
        refs = []
        walk(doc, refs)
        resolver = registry.resolver(base_uri=doc["$id"])
        for ref in refs:
            resolver.lookup(ref)  # raises Unresolvable if a target is missing


def test_no_orphan_utils_defs(registry):
    """Every utils.json $def is referenced internally or by >=1 sibling. Guards against the
    irdi / coolingMethod / scalarMatrixAtFrequency orphan class."""
    utils_text = (REPO / "schemas/utils.json").read_text()
    defs = set(json.loads(utils_text)["$defs"])
    seen = set()
    for repo in SIBLINGS:
        sdir = WORKSPACE / repo / "schemas"
        if not sdir.is_dir():
            continue
        for path in sdir.rglob("*.json"):
            text = path.read_text()
            is_peas_utils = path == (REPO / "schemas/utils.json")
            for d in defs:
                # cross-file refs use the qualified form; intra-utils refs use the bare pointer.
                if f"utils.json#/$defs/{d}" in text or (is_peas_utils and f'"#/$defs/{d}"' in text):
                    seen.add(d)
    orphans = defs - seen
    assert not orphans, f"orphan utils $defs (referenced nowhere): {sorted(orphans)}"


# --- per-discriminator positive fixtures --------------------------------------

def _mas_sample():
    return json.loads(sorted((WORKSPACE / "MAS/samples/complete").glob("*.json"))[0].read_text())


def test_mas_sample_is_valid_peas(peas):
    # H1 regression: a full MAS document must validate as PEAS.
    assert valid(peas, _mas_sample())


BEHAVIORAL_NATURES = [
    {"nature": "flux", "expression": "0.001*atan(i)"},
    {"nature": "charge", "expression": "1e-9*v"},
    {"nature": "coupledInductors",
     "inductanceMatrix": [[1e-7, 2e-8], [2e-8, 5e-8]],
     "seriesResistance": [1e-3, 1e-3]},
    {"nature": "piecewiseLinearCharge",
     "points": [{"voltage": -0.9, "charge": -5.5e-8},
                {"voltage": 0.0, "charge": 0.0},
                {"voltage": 400.0, "charge": 6.52e-7}]},
    {"nature": "piecewiseLinearCapacitance",
     "points": [{"voltage": -1.2, "capacitance": 1.216e-7},
                {"voltage": 0.105, "capacitance": 1.216e-7},
                {"voltage": 21.83, "capacitance": 2.1e-8},
                {"voltage": 22.15, "capacitance": 3.0e-9},
                {"voltage": 420.5, "capacitance": 2.5e-10}]},
    {"nature": "piecewiseLinearDiode", "thresholdVoltage": 0.72, "slopeResistance": 0.012,
     "offState": {"kind": "open"}},
    {"nature": "piecewiseLinearDiode", "thresholdVoltage": 0.72, "slopeResistance": 0.012,
     "offState": {"kind": "parallelConductance", "conductance": 1e-9}},
    {"nature": "piecewiseLinearDiode", "thresholdVoltage": 0.0, "slopeResistance": 0.012,
     "offState": {"kind": "open"}},
]


def _behavioral_id(beh):
    if beh["nature"] == "piecewiseLinearDiode":
        return f"piecewiseLinearDiode-{beh['offState']['kind']}-vf{beh['thresholdVoltage']}"
    return beh["nature"]


def _pwl_diode(**overrides):
    beh = {"nature": "piecewiseLinearDiode", "thresholdVoltage": 0.72, "slopeResistance": 0.012,
           "offState": {"kind": "open"}}
    for key, value in overrides.items():
        if value is None:
            del beh[key]
        else:
            beh[key] = value
    return beh


PWL_DIODE_INVALID = {
    "missing_nature": _pwl_diode(nature=None),
    "missing_threshold_voltage": _pwl_diode(thresholdVoltage=None),
    "missing_slope_resistance": _pwl_diode(slopeResistance=None),
    "missing_off_state": _pwl_diode(offState=None),
    "slope_resistance_zero": _pwl_diode(slopeResistance=0.0),
    "slope_resistance_negative": _pwl_diode(slopeResistance=-0.012),
    "threshold_voltage_negative": _pwl_diode(thresholdVoltage=-0.1),
    "threshold_voltage_string": _pwl_diode(thresholdVoltage="0.72"),
    "forward_voltage_instead_of_threshold": {**_pwl_diode(thresholdVoltage=None), "forwardVoltage": 0.72},
    "extra_key": _pwl_diode(reverseRecoveryCharge=1e-9),
    "expression_mixed_in": _pwl_diode(expression="v"),
    "points_mixed_in": _pwl_diode(points=[{"voltage": 0.0, "charge": 0.0},
                                          {"voltage": 1.0, "charge": 1e-9}]),
    "open_with_conductance": _pwl_diode(offState={"kind": "open", "conductance": 1e-9}),
    "parallel_conductance_without_conductance": _pwl_diode(offState={"kind": "parallelConductance"}),
    "parallel_conductance_zero": _pwl_diode(offState={"kind": "parallelConductance", "conductance": 0.0}),
    "parallel_conductance_negative": _pwl_diode(offState={"kind": "parallelConductance", "conductance": -1e-9}),
    "off_state_unknown_kind": _pwl_diode(offState={"kind": "resistive", "conductance": 1e-9}),
    "off_state_missing_kind": _pwl_diode(offState={"conductance": 1e-9}),
    "off_state_empty": _pwl_diode(offState={}),
    "off_state_as_string":_pwl_diode(offState="open"),
    "diode_fields_under_pwl_charge": _pwl_diode(nature="piecewiseLinearCharge"),
}


@pytest.mark.parametrize("name", sorted(PWL_DIODE_INVALID))
def test_piecewise_linear_diode_invalid_rejected(peas, name):
    # S10: the (Vf, Rd) diode is closed, needs all four fields, Rd > 0, Vf >= 0, and an
    # explicit offState ('open', or 'parallelConductance' with G > 0).
    doc = {"inputs": {"designRequirements": {"name": "x"}},
           "behavioral": PWL_DIODE_INVALID[name]}
    assert not valid(peas, doc)

PWL_CHARGE_INVALID = {
    "one_breakpoint": {"nature": "piecewiseLinearCharge",
                       "points": [{"voltage": 0.0, "charge": 0.0}]},
    "no_points": {"nature": "piecewiseLinearCharge"},
    "point_missing_charge": {"nature": "piecewiseLinearCharge",
                             "points": [{"voltage": 0.0}, {"voltage": 1.0, "charge": 1e-9}]},
    "point_extra_key": {"nature": "piecewiseLinearCharge",
                        "points": [{"voltage": 0.0, "charge": 0.0, "capacitance": 1e-9},
                                   {"voltage": 1.0, "charge": 1e-9}]},
    "expression_mixed_in": {"nature": "piecewiseLinearCharge", "expression": "1e-9*v",
                            "points": [{"voltage": 0.0, "charge": 0.0},
                                       {"voltage": 1.0, "charge": 1e-9}]},
}


@pytest.mark.parametrize("name", sorted(PWL_CHARGE_INVALID))
def test_piecewise_linear_charge_invalid_rejected(peas, name):
    # D9: the structured Q(v) table is closed and needs at least two breakpoints.
    doc = {"inputs": {"designRequirements": {"name": "x"}},
           "behavioral": PWL_CHARGE_INVALID[name]}
    assert not valid(peas, doc)


def _plcap(points):
    return {"nature": "piecewiseLinearCapacitance", "points": points}


PWL_CAPACITANCE_INVALID = {
    "one_breakpoint": _plcap([{"voltage": 0.0, "capacitance": 1e-9}]),
    "empty_points": _plcap([]),
    "no_points": {"nature": "piecewiseLinearCapacitance"},
    "capacitance_negative": _plcap([{"voltage": 0.0, "capacitance": -1e-9},
                                    {"voltage": 1.0, "capacitance": 1e-9}]),
    "capacitance_zero": _plcap([{"voltage": 0.0, "capacitance": 1e-9},
                                {"voltage": 1.0, "capacitance": 0.0}]),
    "capacitance_string": _plcap([{"voltage": 0.0, "capacitance": "1e-9"},
                                  {"voltage": 1.0, "capacitance": 1e-9}]),
    "point_missing_capacitance": _plcap([{"voltage": 0.0},
                                         {"voltage": 1.0, "capacitance": 1e-9}]),
    "point_missing_voltage": _plcap([{"capacitance": 1e-9},
                                     {"voltage": 1.0, "capacitance": 1e-9}]),
    "charge_instead_of_capacitance": _plcap([{"voltage": 0.0, "charge": 0.0},
                                             {"voltage": 1.0, "charge": 1e-9}]),
    "point_extra_key": _plcap([{"voltage": 0.0, "capacitance": 1e-9, "charge": 0.0},
                               {"voltage": 1.0, "capacitance": 1e-9}]),
    "expression_mixed_in": {**_plcap([{"voltage": 0.0, "capacitance": 1e-9},
                                      {"voltage": 1.0, "capacitance": 1e-9}]),
                            "expression": "1e-9*v"},
    "capacitance_points_under_pwl_charge": {"nature": "piecewiseLinearCharge",
                                            "points": [{"voltage": 0.0, "capacitance": 1e-9},
                                                       {"voltage": 1.0, "capacitance": 1e-9}]},
}


@pytest.mark.parametrize("name", sorted(PWL_CAPACITANCE_INVALID))
def test_piecewise_linear_capacitance_invalid_rejected(peas, name):
    # The structured C(v) table is closed, needs at least two breakpoints and C > 0 at every
    # one. Ascending voltages cannot be expressed in JSON Schema (it cannot compare array
    # items); consumers check that and throw, as for piecewiseLinearCharge.
    doc = {"inputs": {"designRequirements": {"name": "x"}},
           "behavioral": PWL_CAPACITANCE_INVALID[name]}
    assert not valid(peas, doc)


@pytest.mark.parametrize("beh", BEHAVIORAL_NATURES, ids=_behavioral_id)
def test_behavioral_validates(peas, beh):
    # H2 regression: behavioral docs validate on their own DR branch, not via a CONAS accident.
    doc = {"inputs": {"designRequirements": {"name": "x"}}, "behavioral": beh}
    assert valid(peas, doc)


def test_varistor_validates_as_peas(peas):
    # Q5 regression: varistors are first-class PEAS citizens via their own branch.
    doc = json.loads((WORKSPACE / "RAS/examples/03_varistor_b72214.json").read_text())
    assert valid(peas, doc)


def test_varistor_empty_seed_validates(peas):
    doc = {"inputs": {"designRequirements": {"deviceType": "varistor",
                                              "ratedContinuousVoltage": 275.0,
                                              "minimumPeakSurgeCurrent": 100.0}},
           "varistor": {}}
    assert valid(peas, doc)


def test_thermistor_validates_as_peas(peas):
    # Thermistors are first-class PEAS citizens via their own branch (mirrors varistor).
    doc = json.loads((WORKSPACE / "RAS/examples/04_thermistor_sl22.json").read_text())
    assert valid(peas, doc)


def test_thermistor_empty_seed_validates(peas):
    doc = {"inputs": {"designRequirements": {"deviceType": "thermistor",
                                              "resistanceAt25C": {"nominal": 10.0},
                                              "minimumSteadyStateCurrent": 5.0}},
           "thermistor": {}}
    assert valid(peas, doc)


PROTECTION_EXAMPLES = sorted((WORKSPACE / "EMAS/examples").glob("*_protection_*.json"))


@pytest.mark.parametrize("path", PROTECTION_EXAMPLES, ids=lambda p: p.name)
def test_protection_validates_as_peas(peas, path):
    # EMAS protection (fuse, PPTC, GDT, fuse holder, thermal cut-off) is a first-class PEAS citizen.
    doc = json.loads(path.read_text())
    assert valid(peas, {"inputs": doc["inputs"], "protection": doc["protection"]})


def test_protection_examples_present():
    # A deleted example must not turn the parametrized test above into "no cases".
    assert len(PROTECTION_EXAMPLES) >= 5


def test_protection_empty_seed_validates(peas):
    doc = {"inputs": {"designRequirements": {"deviceType": "protection", "allowedFamilies": ["fuse"]}},
           "protection": {}}
    assert valid(peas, doc)


def test_protection_design_requirements_pinned_to_emas(peas):
    # The allOf pin: a protection document cannot carry another family's requirements.
    doc = {"inputs": {"designRequirements": {"deviceType": "varistor", "ratedContinuousVoltage": 275.0,
                                              "minimumPeakSurgeCurrent": 100.0}},
           "protection": {}}
    assert not valid(peas, doc)


THERMAL_EXAMPLES = sorted((WORKSPACE / "TMAS/examples").glob("*.json"))


@pytest.mark.parametrize("path", THERMAL_EXAMPLES, ids=lambda p: p.name)
def test_thermal_management_validates_as_peas(peas, path):
    # TMAS parts (heatsink, interface material, fan, mounting hardware) are first-class PEAS citizens.
    doc = json.loads(path.read_text())
    assert valid(peas, {"inputs": doc["inputs"], "thermalManagement": doc["thermalManagement"]})


def test_thermal_management_examples_present():
    # A deleted example must not turn the parametrized test above into "no cases".
    assert len(THERMAL_EXAMPLES) >= 8


def test_thermal_management_empty_seed_validates(peas):
    doc = {"inputs": {"designRequirements": {"name": "TO-220 heatsink", "family": "heatsink"}},
           "thermalManagement": {}}
    assert valid(peas, doc)


def test_thermal_management_design_requirements_pinned_to_tmas(peas):
    # The allOf pin: a thermalManagement document must carry TMAS requirements (family required).
    doc = {"inputs": {"designRequirements": {"name": "no family"}}, "thermalManagement": {}}
    assert not valid(peas, doc)


FILTER_EXAMPLES = sorted((WORKSPACE / "FAS/examples").glob("*.json"))
RF_EXAMPLES = sorted((WORKSPACE / "RFAS/examples").glob("*.json"))


@pytest.mark.parametrize("path", FILTER_EXAMPLES, ids=lambda p: p.name)
def test_filter_validates_as_peas(peas, path):
    # FAS parts (power-line and signal-line EMI filters) are first-class PEAS citizens.
    doc = json.loads(path.read_text())
    assert valid(peas, {"inputs": doc["inputs"], "filter": doc["filter"]})


def test_filter_examples_present():
    # A deleted example must not turn the parametrized test above into "no cases".
    assert len(FILTER_EXAMPLES) >= 2


def test_filter_empty_seed_validates(peas):
    doc = {"inputs": {"designRequirements": {"name": "USB data-line filter", "family": "signalLineFilter"}},
           "filter": {}}
    assert valid(peas, doc)


def test_filter_design_requirements_pinned_to_fas(peas):
    # The allOf pin: a filter document must carry FAS requirements (family required).
    doc = {"inputs": {"designRequirements": {"name": "no family"}}, "filter": {}}
    assert not valid(peas, doc)


@pytest.mark.parametrize("path", RF_EXAMPLES, ids=lambda p: p.name)
def test_rf_validates_as_peas(peas, path):
    # RFAS parts (RF filters and antennas) are first-class PEAS citizens.
    doc = json.loads(path.read_text())
    assert valid(peas, {"inputs": doc["inputs"], "rf": doc["rf"]})


def test_rf_examples_present():
    # Both RFAS families (antenna, rfFilter) carry an example.
    assert len(RF_EXAMPLES) >= 2


def test_rf_empty_seed_validates(peas):
    doc = {"inputs": {"designRequirements": {"name": "2.4 GHz chip antenna", "family": "antenna"}},
           "rf": {}}
    assert valid(peas, doc)


def test_rf_filter_empty_seed_validates(peas):
    doc = {"inputs": {"designRequirements": {"name": "433 MHz low-pass", "family": "rfFilter"}},
           "rf": {}}
    assert valid(peas, doc)


def test_rf_design_requirements_pinned_to_rfas(peas):
    # The allOf pin: an rf document must carry RFAS requirements (family required).
    doc = {"inputs": {"designRequirements": {"name": "no family"}}, "rf": {}}
    assert not valid(peas, doc)


def _operating_conditions(registry):
    oc = registry.get_or_retrieve("https://psma.com/peas/inputs/operatingConditions.json").value.contents
    return Draft202012Validator(oc, registry=registry)


def test_cooling_names_its_part_by_uri(registry):
    v = _operating_conditions(registry)
    heatsink = {"ambientTemperature": 50, "cooling": {
        "thermalResistance": 24.4, "part": "TAS/data/thermal_management.ndjson?partNumber=577202B00000G",
        "interfaceThermalResistance": 2.9,
        "interfacePart": "TAS/data/thermal_management.ndjson?partNumber=SP900S-0.009-00-43"}}
    fan = {"ambientTemperature": 25, "cooling": {
        "velocity": [1.0, 0.0], "part": "TAS/data/thermal_management.ndjson?partNumber=CFM-4010-13-22"}}
    assert valid(v, heatsink)
    assert valid(v, fan)


@pytest.mark.parametrize("uri", ["577202B00000G", "TAS/data/thermal_management.ndjson?partNumber=A&x=B",
                                 "TAS/data/thermal_management.ndjson"])
def test_cooling_part_must_be_a_catalogue_uri(registry, uri):
    v = _operating_conditions(registry)
    assert not valid(v, {"ambientTemperature": 50, "cooling": {"thermalResistance": 24.4, "part": uri}})


def test_cooling_thermal_number_stays_required(registry):
    # The URI is traceability; the number the thermal model uses cannot be dropped for it.
    v = _operating_conditions(registry)
    assert not valid(v, {"ambientTemperature": 50, "cooling": {
        "part": "TAS/data/thermal_management.ndjson?partNumber=577202B00000G"}})


def _thermal_semiconductor(registry):
    return Draft202012Validator({"$ref": "https://psma.com/peas/utils.json#/$defs/datasheetInfoThermalSemiconductor"},
                                registry=registry)


def test_semiconductor_thermal_states_ambient_and_storage_ranges(registry):
    # FOD817A (onsemi FOD814/FOD817 Rev 10, p.2): T_OPR -55..110 C ambient, T_STG -55..150 C, T_J max 125 C;
    # an LED's R_thJS (Alf 2026-12-05).
    v = _thermal_semiconductor(registry)
    assert valid(v, {"junctionTemperatureMin": -55, "junctionTemperatureMax": 125,
                     "operatingTemperature": {"minimum": -55, "maximum": 110},
                     "storageTemperature": {"minimum": -55, "maximum": 150},
                     "thermalResistanceJunctionSolderPoint": {"nominal": 120}})


RTH_FIELDS = ("thermalResistanceJunctionCase", "thermalResistanceJunctionAmbient", "thermalResistanceCaseSink",
              "thermalResistanceJunctionSolderPoint", "thermalResistanceJunctionLead")


@pytest.mark.parametrize("field", RTH_FIELDS)
def test_semiconductor_thermal_resistances_are_dimensions(registry, field):
    # Ruling 231 (2026-12-26). GeneSiC GB01SLT12-214 prints only R_thJL 7.72 C/W; Wolfspeed C4D40120D R_thJC typ.
    v = _thermal_semiconductor(registry)
    for good in ({"nominal": 7.72}, {"maximum": 0.8}, {"nominal": 0.57, "maximum": 0.8}):
        assert valid(v, {field: good})
    for bad in (7.72, {}, {"nominal": 7.72, "typical": 7.72}, "7.72 K/W"):
        assert not valid(v, {field: bad})


def test_semiconductor_thermal_stays_closed(registry):
    v = _thermal_semiconductor(registry)
    assert not valid(v, {"ambientTemperature": {"maximum": 110}})
    assert not valid(v, {"storageTemperature": 150})


# --- quantity price breaks (proposal 2026-12-07) ------------------------------------------

_ALIAS = {"spelling": "SBC1220132", "kind": "previousCatalogueSpelling",
          "note": "catalogue spelling before the rename to the datasheet's hyphenated form"}


def _manufacturer_info(registry):
    return Draft202012Validator({"$ref": "https://psma.com/peas/utils.json#/$defs/manufacturerInfo"}, registry=registry)


def test_manufacturer_aliases_validate(registry):
    assert valid(_manufacturer_info(registry),
                 {"name": "KEMET", "reference": "SBC1-220-132", "aliases": [_ALIAS]})


@pytest.mark.parametrize("aliases", [
    [],
    [{"kind": "previousCatalogueSpelling"}],
    [{"spelling": "SBC1220132"}],
    [{"spelling": "SBC1220132", "kind": "guess"}],
    [{"spelling": " ", "kind": "datasheetTypo"}],
    [{"spelling": "SBC1220132", "kind": "distributorSpelling", "source": "Mouser"}],
    [_ALIAS, _ALIAS],
])
def test_manufacturer_aliases_reject(registry, aliases):
    assert not valid(_manufacturer_info(registry), {"name": "KEMET", "aliases": aliases})


@pytest.mark.parametrize("ref", [
    "https://psma.com/mas/magnetic.json#/properties/manufacturerInfo",
    "https://psma.com/sas/mosfet.json#/properties/manufacturerInfo",
    "https://psma.com/cas/capacitor.json#/$defs/manufacturerInfo",
    "https://psma.com/ras/resistor.json#/properties/manufacturerInfo",
])
def test_manufacturer_aliases_inherited_by_families(registry, ref):
    # A closed family extension (allOf + unevaluatedProperties:false) must accept the base's
    # aliases, and still reject an unknown sibling key.
    v = Draft202012Validator({"$ref": ref}, registry=registry)
    base = {"name": "KEMET", "reference": "SBC1-220-132"}
    before = sorted(e.message for e in v.iter_errors(base))
    assert sorted(e.message for e in v.iter_errors({**base, "aliases": [_ALIAS]})) == before
    assert sorted(e.message for e in v.iter_errors({**base, "aliasesX": [_ALIAS]})) != before


def _distributor_info(registry):
    return Draft202012Validator({"$ref": "https://psma.com/peas/utils.json#/$defs/distributorInfo"}, registry=registry)


_TIERS = [{"quantity": 1, "unitPrice": 0.598, "currency": "USD"},
          {"quantity": 100, "unitPrice": 0.46, "currency": "USD"},
          {"quantity": 250, "unitPrice": 0.339, "currency": "USD"},
          {"quantity": 1000, "unitPrice": 0.242, "currency": "USD"}]


def test_distributor_price_breaks_validate(registry):
    # TI product page, INA510M05QDBVRQ1 tieredPriceList (retrieved 2026-12-06).
    v = _distributor_info(registry)
    assert valid(v, {"name": "Texas Instruments", "reference": "INA510M05QDBVRQ1",
                     "priceBreaks": _TIERS, "updatedAt": "2026-12-06"})


@pytest.mark.parametrize("tier", [
    {"quantity": 0, "unitPrice": 0.5, "currency": "USD"},
    {"quantity": 2.5, "unitPrice": 0.5, "currency": "USD"},
    {"quantity": 10, "unitPrice": -0.5, "currency": "USD"},
    {"quantity": 10, "unitPrice": 0.5, "currency": "usd"},
    {"quantity": 10, "unitPrice": 0.5},
    {"quantity": 10, "unitPrice": 0.5, "currency": "USD", "rangeTo": 99},
])
def test_distributor_price_break_rejects(registry, tier):
    assert not valid(_distributor_info(registry), {"name": "Mouser", "priceBreaks": [tier]})


def test_distributor_price_breaks_not_empty(registry):
    assert not valid(_distributor_info(registry), {"name": "Mouser", "priceBreaks": []})


# PEAS-RFC 0005 (accepted 2026-12-07): provenance source 'convention'.
def _provenance(registry):
    return Draft202012Validator({"$ref": "https://psma.com/peas/utils.json#/$defs/provenance"}, registry=registry)


def test_provenance_source_convention_accepted(registry):
    entry = {"source": "convention",
             "derivation": "room-temperature convention: 25 °C ambient, the documents state no test ambient",
             "fields": ["tas.inputs.operatingPoints.ambientTemperature"]}
    assert valid(_provenance(registry), [entry])


def test_provenance_source_convention_is_described():
    d = json.loads((REPO / "schemas/utils.json").read_text())["$defs"]["provenance"]
    src = d["items"]["properties"]["source"]
    assert "convention" in src["enum"]
    assert "'convention'" in src["description"]


@pytest.mark.parametrize("bad", ["Convention", "conventional", "assumed", "default", ""])
def test_provenance_source_unknown_rejected(registry, bad):
    assert not valid(_provenance(registry), [{"source": bad, "derivation": "25 °C ambient"}])


# PEAS-RFC 0006 (accepted 2026-12-08): provenance source 'standard'.
def test_provenance_source_standard_accepted(registry):
    entry = {"source": "standard", "sourceName": "MIL-PRF-55681H 4.8.4a",
             "sourceUrl": "https://quicksearch.dla.mil/qsDocDetails.aspx?ident_number=29984",
             "fields": ["electrical.dissipationFactorFrequency"], "verification": "valuesReadFromSource",
             "verificationDate": "2026-12-08"}
    assert valid(_provenance(registry), [entry])


def test_provenance_source_standard_is_described():
    d = json.loads((REPO / "schemas/utils.json").read_text())["$defs"]["provenance"]
    src = d["items"]["properties"]["source"]
    assert "standard" in src["enum"]
    assert "'standard'" in src["description"]


@pytest.mark.parametrize("bad", ["standards", "Standard", "milSpec", "specification"])
def test_provenance_source_standard_misspelt_rejected(registry, bad):
    assert not valid(_provenance(registry), [{"source": bad, "sourceName": "MIL-PRF-55681H"}])


# PEAS-RFC 0007 (approved 2026-12-10): provenance source 'manufacturerSimulationModel'.
@pytest.mark.parametrize("method", [
    "internal ramp-compensation current source read from the subcircuit",
    "black-box bench: high-side switch I-V swept at VIN 48 V, 25 C; on-resistance from the slope",
])
def test_provenance_source_manufacturer_simulation_model_accepted(registry, method):
    entry = {"source": "manufacturerSimulationModel",
             "sourceName": "LM5017 PSpice Transient Model",
             "sourceUrl": "https://www.ti.com/product/LM5017#design-tools-simulation",
             "verificationMethod": method, "fields": ["integratedSwitches.highSide.onResistance"],
             "verification": "valuesReadFromSource", "verificationDate": "2026-12-10"}
    assert valid(_provenance(registry), [entry])


def test_provenance_source_manufacturer_simulation_model_is_described():
    d = json.loads((REPO / "schemas/utils.json").read_text())["$defs"]["provenance"]
    src = d["items"]["properties"]["source"]
    assert "manufacturerSimulationModel" in src["enum"]
    assert "'manufacturerSimulationModel'" in src["description"]


@pytest.mark.parametrize("bad", ["manufacturerSimulation", "ManufacturerSimulationModel", "simulationModel",
                                 "manufacturerSpiceModel", "manufacturer-simulation-model"])
def test_provenance_source_manufacturer_simulation_model_misspelt_rejected(registry, bad):
    assert not valid(_provenance(registry), [{"source": bad, "sourceName": "LM5017 PSpice Transient Model"}])


def test_transmission_line_validates(peas):
    doc = {
        "inputs": {"designRequirements": {}},
        "transmissionLine": {
            "kind": "lossy", "length": 0.1,
            "perUnitLength": {"resistance": 0.1, "inductance": 1e-7, "conductance": 1e-9, "capacitance": 1e-10},
        },
    }
    assert valid(peas, doc)


def test_coupled_inductors_missing_matrix_rejected(peas):
    # The branch requires inductanceMatrix; nature alone must not validate.
    doc = {"inputs": {"designRequirements": {"name": "x"}},
           "behavioral": {"nature": "coupledInductors"}}
    assert not valid(peas, doc)


def test_coupled_inductors_negative_series_resistance_rejected(peas):
    doc = {"inputs": {"designRequirements": {"name": "x"}},
           "behavioral": {"nature": "coupledInductors",
                          "inductanceMatrix": [[1e-7]],
                          "seriesResistance": [-1.0]}}
    assert not valid(peas, doc)


def test_coupled_inductors_extra_key_rejected(peas):
    # Closed object: no stray keys on the branch.
    doc = {"inputs": {"designRequirements": {"name": "x"}},
           "behavioral": {"nature": "coupledInductors",
                          "inductanceMatrix": [[1e-7]],
                          "couplingFactor": 0.9}}
    assert not valid(peas, doc)


# --- negative fixtures --------------------------------------------------------


def test_junk_dr_key_on_behavioral_rejected(peas):
    # H2: the behavioral DR branch is closed — a foreign family field must not sneak in.
    doc = {"inputs": {"designRequirements": {"capacitance": {"nominal": 1e-6}}},
           "behavioral": {"nature": "flux", "expression": "i"}}
    assert not valid(peas, doc)


def test_dimension_with_tolerance_typo_rejected(peas):
    # H13: dimensionWithTolerance is sealed — a typo'd key is no longer silently accepted.
    doc = {"inputs": {"designRequirements": {"capacitance": {"nomnial": 1e-6}}},
           "capacitor": {"capacitor": {}}}
    assert not valid(peas, doc)


def test_missing_design_requirements_rejected(peas):
    assert not valid(peas, {"inputs": {}, "behavioral": {"nature": "flux", "expression": "i"}})


def test_zero_discriminators_rejected(peas):
    assert not valid(peas, {"inputs": {"designRequirements": {}}})


def test_two_discriminators_rejected(peas):
    # Two seed-valid component branches both match the top-level oneOf -> rejected
    # (oneOf = exactly one), independent of whether the root object is closed.
    doc = {"inputs": {"designRequirements": {}},
           "capacitor": {"capacitor": {}},
           "resistor": {"resistor": {}}}
    assert not valid(peas, doc)


# ---------------------------------------------------------------------------
# Guard: pinout / land-pattern types are defined ONCE, in PEAS (2026-08 hoist).
# History: before the hoist, FIVE divergent module-local representations existed
# (AAS pinout w/ 25-value enum, CTAS pins w/ free-string function, CONAS
# pcbFootprint w/ plating conflated into the shape enum, CONAS signalRole,
# MAS bobbin pinout) and two of them were the same type defined twice with
# ZERO shared vocabulary values. No module may reimplement these again: extend
# via allOf over the PEAS base (AAS outputStage is the worked example) and add
# missing vocabulary values to PEAS pinFunction, never locally.
# ---------------------------------------------------------------------------

# MAS is allowlisted: committee-governed (own RFC process), and its bobbin
# `pinout` is a bobbin MANUFACTURING spec (pitch arrays, row geometry), not a
# per-terminal function map. Migrating the finished-magnetic side is proposed
# through the MAS RFC process, not imposed here.
_PINOUT_GUARD_REPOS = [r for r in SIBLINGS if r not in ("PEAS", "MAS")]

_DESIGNATOR_KEYS = {"pin", "number", "designator"}


def _walk_schema_nodes(node, path=""):
    if isinstance(node, dict):
        yield path, node
        for k, v in node.items():
            yield from _walk_schema_nodes(v, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk_schema_nodes(v, f"{path}/{i}")


def test_no_module_local_pinout_or_landpattern():
    """A module schema must not re-declare the pin-map shape (a properties set
    carrying a designator key AND 'function') or the pad-array shape (a 'pads'
    array whose items declare x/y). Both live in PEAS utils; modules $ref them."""
    offenders = []
    for repo in _PINOUT_GUARD_REPOS:
        sdir = WORKSPACE / repo / "schemas"
        if not sdir.is_dir():
            continue
        for path in sorted(sdir.rglob("*.json")):
            doc = json.loads(path.read_text())
            for where, node in _walk_schema_nodes(doc):
                props = node.get("properties")
                if not isinstance(props, dict):
                    continue
                # pin-map shape: designator + function declared side by side
                if "function" in props and _DESIGNATOR_KEYS & set(props):
                    offenders.append(f"{repo}:{path.name}{where} re-declares a pin map "
                                     f"(has {sorted(_DESIGNATOR_KEYS & set(props))} + function); "
                                     "use https://psma.com/peas/utils.json#/$defs/pin[out]")
                # pad-array shape: pads[] items declaring coordinates
                pads = props.get("pads")
                if isinstance(pads, dict):
                    items = pads.get("items")
                    if isinstance(items, dict):
                        ip = items.get("properties")
                        if isinstance(ip, dict) and {"x", "y"} <= set(ip):
                            offenders.append(f"{repo}:{path.name}{where} re-declares a pad array; "
                                             "use https://psma.com/peas/utils.json#/$defs/landPattern")
    assert not offenders, "module-local pinout/landPattern definitions found:\n  " + "\n  ".join(offenders)


def test_no_module_local_pin_function_vocabulary():
    """A module schema must not carry its own pin-function vocabulary (an enum
    containing the telltale role values). The single vocabulary is PEAS
    pinFunction; missing values are ADDED there (enums are complete unions),
    never forked locally. Catches the CTAS controllerPinFunction class."""
    telltale = {"ground", "gnd", "noConnect", "supplyPositive", "vcc", "gateHighSide"}
    offenders = []
    for repo in _PINOUT_GUARD_REPOS:
        sdir = WORKSPACE / repo / "schemas"
        if not sdir.is_dir():
            continue
        for path in sorted(sdir.rglob("*.json")):
            doc = json.loads(path.read_text())
            for where, node in _walk_schema_nodes(doc):
                enum = node.get("enum")
                if isinstance(enum, list) and len(telltale & set(map(str, enum))) >= 2:
                    offenders.append(f"{repo}:{path.name}{where} carries a local pin-function "
                                     "vocabulary; extend PEAS utils.json#/$defs/pinFunction instead")
    assert not offenders, "module-local pin-function vocabularies found:\n  " + "\n  ".join(offenders)


# --- surgeWaveform (PEAS-RFC 0003) ----------------------------------------------

SURGE_WAVEFORMS = ["8/20", "10/1000", "10/350", "2/10", "5/320", "10/700",
                   "10/560", "9/720", "10/160", "TLP 100 ns",
                   # 2026-10 telecom current waves, as thyristor-protector datasheets print them
                   "5/310", "5/200", "0.2/310", "10/360",
                   # 2026-12 "simultaneous" surge line of the Bourns TISP4xxxJ3BJ
                   "4/250"]


@pytest.fixture(scope="session")
def surge(registry):
    return Draft202012Validator({"$ref": "https://psma.com/peas/utils.json#/$defs/surgeWaveform"},
                                registry=registry)


def test_surge_waveform_members_exact():
    d = json.loads((REPO / "schemas/utils.json").read_text())["$defs"]["surgeWaveform"]
    assert d["enum"] == SURGE_WAVEFORMS


@pytest.mark.parametrize("w", SURGE_WAVEFORMS)
def test_surge_waveform_member_accepted(surge, w):
    assert valid(surge, w)


@pytest.mark.parametrize("w", ["8x20", "8/20us", "8/20 µs", "10/1000us", "ISO 7637-2 pulse 1",
                               "IEC 61000-4-2", "TLP", "", 8.20])
def test_surge_waveform_unknown_rejected(surge, w):
    assert not valid(surge, w)


def test_surge_waveform_description_has_no_automotive_claim():
    d = json.loads((REPO / "schemas/utils.json").read_text())["$defs"]["surgeWaveform"]
    assert "automotive" not in d["description"].lower()


def test_surge_waveform_10_700_is_also_a_current_label():
    """Amendment 2026-10-18 (D5): GDT/TSPD datasheets print '200 A, 10/700 us'. The description
    must say that '10/700' on a CURRENT rating is the current of the 10/700 generator, and must not
    restrict the label to the open-circuit voltage wave alone."""
    d = json.loads((REPO / "schemas/utils.json").read_text())["$defs"]["surgeWaveform"]["description"]
    assert "'10/700' VOLTAGE wave (open circuit)" not in d
    assert "on a CURRENT rating it is the current that generator drives" in d
    assert "never converted into each other" in d


def test_surge_waveform_4_250_is_kept_apart_from_5_310():
    """Amendment 2026-12-30: one Bourns table prints 4/250 ('simultaneous') and 5/310 ('single'),
    both from the 10/700 generator. The description must keep the two labels unconverted."""
    d = json.loads((REPO / "schemas/utils.json").read_text())["$defs"]["surgeWaveform"]["description"]
    assert "'4/250' current wave" in d
    assert "never converted to or from '5/310' or '10/700'" in d


# --- resistive-element pin roles (2026-10, AAS digitalPotentiometer) -------------


@pytest.fixture(scope="session")
def pinout(registry):
    return Draft202012Validator({"$ref": "https://psma.com/peas/utils.json#/$defs/pinout"},
                                registry=registry)


def test_resistive_element_pin_roles_accepted(pinout):
    """A potentiometer pinout can say which pin is the wiper and which are the ends."""
    doc = [{"pin": "8", "name": "A", "function": "terminalA"},
           {"pin": "7", "name": "B", "function": "terminalB"},
           {"pin": "1", "name": "W", "function": "wiper"}]
    assert valid(pinout, doc)


@pytest.mark.parametrize("bad", ["terminalC", "end", "Wiper", "W"])
def test_resistive_element_pin_role_unknown_rejected(pinout, bad):
    assert not valid(pinout, [{"pin": "1", "function": bad}])


def test_triac_main_terminal_pin_roles_accepted(pinout):
    """A triac pinout names its main terminals MT1/MT2 (WeEn BTA16: T1, T2, G)."""
    doc = [{"pin": "1", "name": "T1", "function": "mainTerminal1"},
           {"pin": "2", "name": "T2", "function": "mainTerminal2"},
           {"pin": "3", "name": "G", "function": "gate"}]
    assert valid(pinout, doc)


@pytest.mark.parametrize("bad", ["MT1", "mainTerminal", "mainTerminal3", "T2"])
def test_triac_main_terminal_unknown_rejected(pinout, bad):
    assert not valid(pinout, [{"pin": "1", "function": bad}])


# --- isolationRating (hoisted from CTAS 2026-10) ------------------------------


@pytest.fixture(scope="session")
def isolation(registry):
    return Draft202012Validator({"$ref": "https://psma.com/peas/utils.json#/$defs/isolationRating"},
                                registry=registry)


CTAS_ISOLATION_KEYS = {"isolationType", "withstandVoltageRms", "workingVoltage", "surgeVoltage",
                       "cmti", "barrierCapacitance", "creepage", "clearance"}


def test_isolation_rating_keeps_ctas_key_names():
    """The hoist kept every CTAS key name, so the controller rows and Blade Runner need no change."""
    props = set(json.loads((REPO / "schemas/utils.json").read_text())["$defs"]["isolationRating"]["properties"])
    assert CTAS_ISOLATION_KEYS <= props


def test_isolation_rating_full_block_accepted(isolation):
    doc = {"isolationType": "reinforced", "withstandVoltageRms": 5000, "withstandVoltageDuration": 60,
           "workingVoltage": 2121, "workingVoltageRms": 1500, "transientVoltage": 8000, "impulseVoltage": 7692,
           "surgeVoltage": 10000, "cmti": 100e9, "barrierCapacitance": 1e-12, "barrierResistance": 1e12,
           "creepage": 0.008, "clearance": 0.008, "distanceThroughInsulation": 21e-6,
           "comparativeTrackingIndex": 600, "materialGroup": "I", "pollutionDegree": "PD2",
           "ratedInsulationVoltage": [{"voltage": 150, "insulationClass": "reinforced", "overvoltageCategory": "III",
                                       "pollutionDegree": "PD2", "standard": "EN 50178"}]}
    assert valid(isolation, doc)


def test_isolation_rating_supplementary_accepted(isolation):
    assert valid(isolation, {"isolationType": "supplementary"})


def test_isolation_rating_none_rejected(isolation):
    """A non-isolated part omits the block; the old CTAS value 'none' is gone."""
    assert not valid(isolation, {"isolationType": "none"})


def test_isolation_rating_unknown_key_rejected(isolation):
    assert not valid(isolation, {"isolationType": "basic", "workingVoltageDc": 600})


def test_isolation_rating_rated_voltage_needs_voltage(isolation):
    assert not valid(isolation, {"ratedInsulationVoltage": [{"overvoltageCategory": "III"}]})


def test_isolation_rating_material_group_closed(isolation):
    assert not valid(isolation, {"materialGroup": "III"})


def test_provenance_accepts_digitized_from_graph(registry):
    """A curve read off a datasheet graph is labelled digitizedFromGraph; an unknown verification is rejected."""
    schema = {"$ref": "https://psma.com/peas/utils.json#/$defs/provenance"}
    v = Draft202012Validator(schema, registry=registry)
    entry = {"source": "manufacturerDatasheet", "sourceName": "Vendor datasheet",
             "sourceUrl": "https://example.com/part.pdf", "retrievedDate": "2026-11-03",
             "fields": ["curves.rdsOnVsTj"], "verification": "digitizedFromGraph",
             "verificationDate": "2026-11-03"}
    assert not list(v.iter_errors([entry]))
    assert list(v.iter_errors([dict(entry, verification="digitisedFromGraph")]))


# --- curve families and quantity price breaks (proposal 2026-12-07) ----------------------

def _utils_def(registry, name):
    return Draft202012Validator({"$ref": f"https://psma.com/peas/utils.json#/$defs/{name}"}, registry=registry)


_VF = {"xLabel": "Forward current [A]", "xData": [1, 10], "yLabel": "Forward voltage [V]", "yData": [1.0, 1.3]}


def test_curve_slot_takes_a_single_curve_or_a_family(registry):
    v = _utils_def(registry, "curveOrFamily")
    assert valid(v, _VF)
    assert valid(v, {**_VF, "conditions": {"temperature": 25}})
    assert valid(v, [{**_VF, "conditions": {"temperature": 25}},
                     {**_VF, "yData": [0.8, 1.6], "conditions": {"temperature": 175}}])


@pytest.mark.parametrize("family", [
    [],                                                           # empty
    [{**_VF, "conditions": {"temperature": 25}}],                 # one member: write the single curve
    [_VF, {**_VF, "conditions": {"temperature": 175}}],           # a member without conditions
    [{**_VF, "conditions": {}}, {**_VF, "conditions": {"temperature": 175}}],   # empty conditions
    [{**_VF, "conditions": {"temperature": 25}}] * 2,             # identical members
    [{**_VF, "conditions": {"temperature": 25}, "tj": 25},
     {**_VF, "conditions": {"temperature": 175}}],                # member stays closed
])
def test_curve_family_rejects(registry, family):
    assert not valid(_utils_def(registry, "curveOrFamily"), family)


# PEAS-RFC 0008 (accepted 2026-12-11): optional variableRange on the expression natures.
VARIABLE_RANGE_VALID = [
    {"nature": "charge", "expression": "1e-9*v", "variableRange": {"minimum": 0.0, "maximum": 400.0}},
    {"nature": "flux", "expression": "0.001*atan(i)", "variableRange": {"minimum": -20.0, "maximum": 20.0}},
]


@pytest.mark.parametrize("beh", VARIABLE_RANGE_VALID, ids=lambda b: b["nature"])
def test_behavioral_variable_range_accepted(peas, beh):
    doc = {"inputs": {"designRequirements": {"name": "x"}}, "behavioral": beh}
    assert valid(peas, doc)


VARIABLE_RANGE_INVALID = {
    "missing_maximum": {"nature": "charge", "expression": "1e-9*v", "variableRange": {"minimum": 0.0}},
    "missing_minimum": {"nature": "flux", "expression": "1e-3*i", "variableRange": {"maximum": 1.0}},
    "extra_key": {"nature": "charge", "expression": "1e-9*v",
                  "variableRange": {"minimum": 0.0, "maximum": 400.0, "nominal": 200.0}},
    "string_bound": {"nature": "charge", "expression": "1e-9*v",
                     "variableRange": {"minimum": "0", "maximum": 400.0}},
    "bare_number": {"nature": "charge", "expression": "1e-9*v", "variableRange": 400.0},
    "array": {"nature": "flux", "expression": "1e-3*i", "variableRange": [-1.0, 1.0]},
    "on_pwl_charge": {"nature": "piecewiseLinearCharge",
                      "points": [{"voltage": 0.0, "charge": 0.0}, {"voltage": 1.0, "charge": 1e-9}],
                      "variableRange": {"minimum": 0.0, "maximum": 1.0}},
}


@pytest.mark.parametrize("name", sorted(VARIABLE_RANGE_INVALID))
def test_behavioral_variable_range_invalid_rejected(peas, name):
    doc = {"inputs": {"designRequirements": {"name": "x"}}, "behavioral": VARIABLE_RANGE_INVALID[name]}
    assert not valid(peas, doc)


# PEAS-RFC 0009 (approved 2026-12-13): manufacturerInfo.status 'lastTimeBuy'.
def _status(registry):
    return Draft202012Validator(
        {"$ref": "https://psma.com/peas/utils.json#/$defs/manufacturerInfo/properties/status"}, registry=registry)


@pytest.mark.parametrize("value", ["production", "prototype", "nrnd", "obsolete", "preview", "lastTimeBuy"])
def test_status_values_accepted(registry, value):
    assert valid(_status(registry), value)


@pytest.mark.parametrize("bad", ["lasttimebuy", "LastTimeBuy", "last time buy", "lifebuy", "ltb", ""])
def test_status_last_time_buy_misspelt_rejected(registry, bad):
    assert not valid(_status(registry), bad)


# PEAS-RFC 0010 (approved 2026-12-13): shared terminalFinish.
def _finish(registry):
    return Draft202012Validator({"$ref": "https://psma.com/peas/utils.json#/$defs/terminalFinish"}, registry=registry)


@pytest.mark.parametrize("value", ["matteTin", "tin", "leadFreeTinAlloy", "tinLead", "gold", "palladiumSilver", "silver", "nickel"])
def test_terminal_finish_values_accepted(registry, value):
    assert valid(_finish(registry), value)


@pytest.mark.parametrize("bad", ["SnPb", "tin-lead", "Tin", "MatteTin", "", None])
def test_terminal_finish_other_spellings_rejected(registry, bad):
    assert not valid(_finish(registry), bad)


# --- part-reference grammar -------------------------------------------------------

@pytest.mark.parametrize("uri, ok", [
    ("TAS/data/diodes.ndjson?partNumber=UF4007&manufacturer=Taiwan Semiconductor", True),
    ("TAS/data/magnetics.ndjson?partNumber=DFE201612E-1R0M%3DP2", True),
    ("TAS/data/diodes.ndjson?name=UF4007&manufacturer=Vishay", False),
    ("TAS/data/diodes.ndjson?partNumber=UF4007&manufacturer=", False),
    ("TAS/data/diodes.ndjson?partNumber=UF4007&manufacturer=A&manufacturer=B", False)])
def test_part_uri_has_the_cias_grammar(registry, uri, ok):
    v = Draft202012Validator({"$ref": "https://psma.com/peas/utils.json#/$defs/partUri"}, registry=registry)
    assert valid(v, uri) is ok


# --- datasheetInfo / manufacturerInfo bases -----------------------------------------

def _sealed(registry, base, **extension):
    """A family's extension of a PEAS base, in the sanctioned form."""
    return Draft202012Validator({"allOf": [{"$ref": f"https://psma.com/peas/utils.json#/$defs/{base}"},
                                           {"properties": extension}],
                                 "unevaluatedProperties": False}, registry=registry)


def test_thermal_base_has_storage_temperature(registry):
    v = _sealed(registry, "datasheetInfoThermal")
    assert valid(v, {"operatingTemperature": {"maximum": 125}, "storageTemperature": {"minimum": -55, "maximum": 150}})
    assert not valid(v, {"storageTemperature": 150})
    assert not valid(v, {"storageTemperatureRange": {"maximum": 150}})


def test_mechanical_base_has_pinout_and_land_pattern(registry):
    v = _sealed(registry, "datasheetInfoMechanical")
    assert valid(v, {"pinout": [{"pin": "1", "name": "G", "function": "gate"}]})
    assert not valid(v, {"pinout": [{"pin": "1", "name": "G", "function": "gate", "colour": "red"}]})
    assert not valid(v, {"landPattern": "SOIC-8"})
    assert not valid(v, {"footprint": {}})


def test_manufacturer_info_is_extended_by_composition(registry):
    v = _sealed(registry, "manufacturerInfo", datasheetInfo={"type": "object"}, series={"not": {}})
    assert valid(v, {"name": "Infineon", "family": "CoolMOS C7", "datasheetInfo": {}})
    assert not valid(v, {"name": "Infineon", "series": "C7"})
    assert not valid(v, {"name": "Infineon", "brand": "IR"})
    assert not valid(v, {"family": "CoolMOS C7"})


# --- aecQualification ----------------------------------------------------------------

@pytest.mark.parametrize("aec, ok", [
    ({"standard": "Q200"}, True), ({"standard": "Q100", "grade": 1}, True), ({"standard": "Q100", "grade": 0}, True),
    ({"grade": 1}, False), ({"standard": "AEC-Q200"}, False), ({"standard": "Q100", "grade": 5}, False),
    ({"standard": "Q100", "grade": "1"}, False), ({"standard": "Q100", "wording": "compliant"}, False),
    ("Automotive (AEC-Q200)", False)])
def test_aec_qualification(registry, aec, ok):
    v = _sealed(registry, "datasheetInfoPartBase")
    assert valid(v, {"partNumber": "X", "aecQualification": aec}) is ok


def test_connection_type_press_pack(registry):
    v = Draft202012Validator({"$ref": "https://psma.com/peas/utils.json#/$defs/connectionType"}, registry=registry)
    assert valid(v, "pressPack")
    assert not valid(v, "presspack")


# --- shared types for facts several families print (climatic category, approvals, MTBF, derating) ---

@pytest.mark.parametrize("category, ok", [
    ({"lowerCategoryTemperature": -25, "upperCategoryTemperature": 100, "dampHeatDays": 21}, True),  # WE 810912006 p1
    ({"lowerCategoryTemperature": 0, "upperCategoryTemperature": 200, "dampHeatDays": 56}, True),    # TDK K550 "0/200/56"
    ({"lowerCategoryTemperature": -40, "upperCategoryTemperature": 85}, True),                       # TDK CTVS "40/+85 °C"
    ({"lowerCategoryTemperature": 25, "upperCategoryTemperature": 100, "dampHeatDays": 21}, False),  # sign lost
    ({"lowerCategoryTemperature": -25, "upperCategoryTemperature": -100}, False),
    ({"lowerCategoryTemperature": -25, "dampHeatDays": 21}, False),
    ({"upperCategoryTemperature": 100, "dampHeatDays": 21}, False),
    ({"lowerCategoryTemperature": -25, "upperCategoryTemperature": 100, "dampHeatDays": 0}, False),
    ({"lowerCategoryTemperature": -25, "upperCategoryTemperature": 100, "dampHeatDays": 21.5}, False),
    ({"lowerCategoryTemperature": -25, "upperCategoryTemperature": 100, "standard": "IEC 60068-1"}, False),
    ("25/100/21", False)])
def test_climatic_category(registry, category, ok):
    assert valid(_utils_def(registry, "climaticCategory"), category) is ok


APPROVAL_MARKS = ["UL", "UR", "cUL", "cURus", "cULus", "CSA", "VDE", "ENEC", "CQC", "CCC", "SEMKO", "TUV",
                  "KEMA", "OEVE", "NEMKO", "DEMKO", "IMQ", "SEV", "METI"]


@pytest.mark.parametrize("mark", APPROVAL_MARKS)
def test_approval_accepts_every_mark(registry, mark):
    assert valid(_utils_def(registry, "approval"), {"mark": mark})


def test_approval_mark_members_exact():
    utils = json.loads((REPO / "schemas/utils.json").read_text())
    assert utils["$defs"]["approvalMark"]["enum"] == APPROVAL_MARKS


@pytest.mark.parametrize("approval, ok", [
    # WE 810912006 p2: "cURus Approval E502193 [UL 60939-3/ CSA C22.2 NO. 8-13]"
    ({"mark": "cURus", "certificateNumber": "E502193",
      "standards": [{"standard": "UL 60939-3"}, {"standard": "CSA C22.2 No. 8-13"}]}, True),
    # TDK B3291*H4/J4 p4: "EN IEC 60384-14:2023   ENEC-05504"
    ({"mark": "ENEC", "certificateNumber": "ENEC-05504",
      "standards": [{"standard": "EN IEC 60384-14", "edition": "2023"}]}, True),
    ({"mark": "cUL"}, True),  # TDK B84113H p2: "ENEC, UL and cUL approval"
    ({"certificateNumber": "E502193"}, False),
    ({"mark": "ENEC 10"}, False), ({"mark": "ul"}, False), ({"mark": "ÖVE"}, False), ({"mark": "CE"}, False), ({"mark": "RoHS"}, False),
    ({"mark": "UL", "certificateNumber": " "}, False), ({"mark": "UL", "certificateNumber": 163070}, False),
    ({"mark": "UL", "standards": []}, False),
    ({"mark": "UL", "standards": ["UL 1283"]}, False),
    ({"mark": "UL", "standards": [{"standard": "UL 1283"}, {"standard": "UL 1283"}]}, False),
    ({"mark": "UL", "fileNumber": "E163070"}, False),
    ("UL E163070", False)])
def test_approval(registry, approval, ok):
    assert valid(_utils_def(registry, "approval"), approval) is ok


@pytest.mark.parametrize("declaration, ok", [
    ({"mtbf": 200000, "mtbfIsMinimum": True, "standard": "MIL-HDBK-217F"}, True),  # SCHURTER "> 200'000 h acc. to MIL-HB-217 F"
    ({"mtbf": 400000, "standard": "MIL-HDBK-217F"}, True),                         # SCHURTER FMES p1, no bound printed
    ({"mtbf": 292100.0, "standard": "Telcordia-SR-332", "conditions": {"ambientTemperature": 25.0}}, True),  # COAS example 02
    ({"mtbf": 1e6, "conditions": {"loadFraction": 1, "confidence": 0.9}}, True),
    ({"standard": "MIL-HDBK-217F"}, False), ({"mtbf": 0}, False), ({"mtbf": "> 200000"}, False),
    ({"mtbf": 200000, "mtbfIsMinimum": "yes"}, False),
    ({"mtbf": 200000, "standard": "MIL-HB-217 F"}, False),
    ({"mtbf": 200000, "fit": 5000}, False),
    ({"mtbf": 200000, "conditions": {"loadFraction": 80}}, False),
    ({"mtbf": 200000, "conditions": {"loadFraction": 0}}, False),
    ({"mtbf": 200000, "conditions": {"confidence": 90}}, False),
    ({"mtbf": 200000, "conditions": {"confidence": 0}}, False),
    ({"mtbf": 200000, "conditions": {"ambientTemperature": "40"}}, False),
    ({"mtbf": 200000, "conditions": {"temperature": 40}}, False)])
def test_reliability_declaration(registry, declaration, ok):
    assert valid(_utils_def(registry, "reliabilityDeclaration"), declaration) is ok


@pytest.mark.parametrize("curve, ok", [
    ({"temperature": [0, 40, 100], "amplitude": [1, 1, 0]}, True),   # WE 810912006 p3, three of its points
    ({"temperature": [57, 70, 125], "amplitude": [1.1, 1, 0]}, True),  # TDK plots Iop/IR above 1 (B82726S3223A340 p5)
    ({"temperature": [40, 100], "amplitude": [1, -0.1]}, False),
    ({"temperature": [40], "amplitude": [1, 0]}, False), ({"temperature": [40, 100], "amplitude": [1]}, False),
    ({"temperature": [40, 100]}, False), ({"amplitude": [1, 0]}, False),
    ({"temperature": ["40", 100], "amplitude": [1, 0]}, False),
    ({"temperature": [40, 100], "amplitude": [1, 0], "unit": "%"}, False),
    ({"xData": [40, 100], "yData": [1, 0]}, False)])
def test_derating_curve(registry, curve, ok):
    assert valid(_utils_def(registry, "deratingCurve"), curve) is ok

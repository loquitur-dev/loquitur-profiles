"""Writes the rule vectors of tests/rule-vectors/ (01-profile-format.md section 15).

    python tools/make_rule_vectors.py           # write the files
    python tools/make_rule_vectors.py --check   # exit 1 when a committed file differs from what this script writes

Each vector is a base canonical input and one change, written out in full. The expected outcomes are written here
by hand from the specification, never computed by an evaluator: the committed files are the contract, this script
is only the way they were typed. The digest of the pack is read from the release when the release exists; before
the release is cut it is the placeholder of 64 zeros.

Standard library only.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tests" / "rule-vectors"
# The current release of each profile.
VERSIONS = {"fund_nav": "1.0.0-preview.3", "property": "1.0.0-preview.2"}
FORMAT = "loquitur.profile_rule_vector.v1"
HORIZON_FORMAT = "loquitur.verdict_horizon_vector.v1"
SEVERITY = {
    "REQUIRED_CLAIMS_PRESENT": "info",
    "REQUIRED_EVIDENCE_PRESENT": "info",
    "FRESHNESS_OK": "info",
    "FRESHNESS_WARNING": "warn",
    "MARK_STALE": "warn",
    "MARK_ASOF_UNPARSEABLE": "warn",
    "MATERIAL_CHANGE_DETECTED": "warn",
    "POLICY_BUNDLE_EXTRA_FILES": "warn",
    "MISSING_REQUIRED_INPUTS": "review",
    "MISSING_MARK_FIELDS": "review",
    "UNSUPPORTED_KEY_CLAIM": "review",
    "CONFLICTING_EVIDENCE_DETECTED": "review",
    "METHOD_BINDING_MISSING": "review",
    "NEEDS_REVIEW": "review",
}
STATUS = {"info": "pass", "warn": "warning", "review": "review"}
ORDER = ("info", "warn", "review")

RCP, REP, FOK = "REQUIRED_CLAIMS_PRESENT", "REQUIRED_EVIDENCE_PRESENT", "FRESHNESS_OK"
FWARN, MRI, MMF = "FRESHNESS_WARNING", "MISSING_REQUIRED_INPUTS", "MISSING_MARK_FIELDS"
UKC, CED, NR = "UNSUPPORTED_KEY_CLAIM", "CONFLICTING_EVIDENCE_DETECTED", "NEEDS_REVIEW"
MCD, MBM = "MATERIAL_CHANGE_DETECTED", "METHOD_BINDING_MISSING"
BASE = {RCP, REP, FOK}


def jcs(value) -> bytes:
    def enc(v, out):
        if v is None:
            out.append("null")
        elif v is True:
            out.append("true")
        elif v is False:
            out.append("false")
        elif isinstance(v, int):
            out.append(str(v))
        elif isinstance(v, str):
            out.append(json.dumps(v, ensure_ascii=False))
        elif isinstance(v, list):
            out.append("[" + ",".join(_j(x) for x in v) + "]")
        elif isinstance(v, dict):
            keys = sorted(v, key=lambda s: s.encode("utf-16-be"))
            out.append("{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + _j(v[k]) for k in keys) + "}")
        else:
            raise TypeError(type(v).__name__)

    def _j(v):
        out: list[str] = []
        enc(v, out)
        return "".join(out)

    return _j(value).encode("utf-8")


def pack_digest(asset: str) -> str:
    path = ROOT / "profiles" / asset / VERSIONS[asset] / "policy-pack.json"
    if not path.is_file():
        return "sha256:" + "0" * 64
    return "sha256:" + hashlib.sha256(jcs(json.loads(path.read_text(encoding="utf-8")))).hexdigest()


def status_of(codes) -> str:
    return STATUS[max((SEVERITY[c] for c in codes), key=ORDER.index)]


# ------------------------------------------------------------------ property bases

VR, TE, RR, DS, FA = (
    "documents/valuation_report.pdf",
    "documents/title_extract.pdf",
    "documents/rent_roll.pdf",
    "documents/debt_statement.pdf",
    "documents/financial_analysis.pdf",
)
LOCATORS = {VR: "p.2, s.1", TE: "p.1, header", RR: "p.1, totals", DS: "p.1, balance", FA: "p.3, table 2"}


def claim(value, *docs):
    return {"value": value, "support": [{"document": d, "locator": LOCATORS[d], "found": value} for d in docs]}


def property_pre_listing():
    return {
        "schema_version": "loquitur.property.input.v2",
        "workflow": "property_pre_listing",
        "evaluation_clock": "2026-10-12T09:00:00Z",
        "parameter_set": "quarterly_reporting",
        "subject": {"scheme": "issuer_property_ref", "id": "example-property-p"},
        "claims": {
            "property_ref": claim("example-property-p", TE, VR),
            "property_use_class": claim("commercial", VR),
            "area_sqm": claim("1200.50", VR, TE),
            "valuation_date": claim("2026-09-30", VR),
            "report_date": claim("2026-10-05", VR),
            "basis_of_value": claim("market_value", VR),
            "special_assumptions_noted": claim("no", VR),
            "material_uncertainty_noted": claim("no", VR),
            "reporting_currency": claim("EUR", VR),
            "appraised_value": claim("1000000.00", VR),
            "valuation_method_basis": claim("income", VR),
            "valuer_class": claim("external_valuer", VR),
            "encumbrances_noted": claim("yes", TE),
            "reporting_date": claim("2026-09-20", RR),
            "occupancy_basis": claim("area", RR),
            "occupancy_bps": claim("7500", RR),
            "rent_roll_area_unit": claim("sqm", RR),
            "lettable_area": claim("1000.00", RR),
            "let_area": claim("750.00", RR),
            "debt_present": {"value": "yes", "support": []},
            "outstanding_debt": claim("650000.00", DS),
            "debt_currency": claim("EUR", DS),
            "debt_as_of": claim("2026-09-30", DS),
            "ltv_bps": claim("6500", DS),
            "ltv_basis": claim("gross_secured", DS),
            "debt_secured_on_property": claim("yes", DS),
        },
        "documents": {
            VR: {"class": "valuation_report", "as_of": "2026-09-30"},
            TE: {"class": "title_extract", "as_of": "2026-09-15"},
            RR: {"class": "rent_roll", "as_of": "2026-09-20"},
            DS: {"class": "debt_statement", "as_of": "2026-09-30"},
        },
        "predecessor": None,
    }


# The date claims of the two profiles. The predecessor block states its dates as header members only, so that its
# `claims` never carries a second value of a date (01-profile-format.md section 12.4).
DATE_CLAIMS = ("valuation_date", "report_date", "reporting_date", "debt_as_of")


def plain(ci):
    """The previous plain values of a run: every claim but the dates, which the predecessor's header carries."""
    return {k: v["value"] for k, v in ci["claims"].items() if k not in DATE_CLAIMS}


def property_review():
    ci = property_pre_listing()
    ci["workflow"] = "property_review"
    prev = plain(ci)
    # 650000.00 over 990000.00 is 6565.66 bps, written to the nearest basis point
    prev.update({"appraised_value": "990000.00", "ltv_bps": "6566"})
    ci["predecessor"] = {
        "bundle_id": "bundle_property_example_0001",
        "snapshot_seq": 1,
        "valuation_date": "2026-06-30",
        "reporting_date": "2026-06-20",
        "parameter_set": "quarterly_reporting",
        "manifest_sha256": "sha256:" + "1" * 64,
        "claims": prev,
    }
    return ci


def property_review_dated(reporting_date, previous_reporting_date):
    """A review that reuses a valuation of 2026-06-30, with the rent roll of `reporting_date`."""
    ci = property_review()
    ci["claims"]["valuation_date"] = claim("2026-06-30", VR)
    ci["claims"]["report_date"] = claim("2026-07-05", VR)
    ci["documents"][VR]["as_of"] = "2026-06-30"
    ci["claims"]["reporting_date"] = claim(reporting_date, RR)
    ci["documents"][RR]["as_of"] = reporting_date
    ci["predecessor"]["valuation_date"] = "2026-03-31"
    ci["predecessor"]["reporting_date"] = previous_reporting_date
    return ci


def set_claim(ci, name, value):
    """Change a claim's value and the `found` of every support entry together."""
    c = ci["claims"][name]
    c["value"] = value
    for s in c["support"]:
        s["found"] = value


def drop(ci, *names):
    for n in names:
        del ci["claims"][n]


DEBT = ("outstanding_debt", "debt_currency", "debt_as_of", "ltv_bps", "ltv_basis", "debt_secured_on_property")
AREA = ("rent_roll_area_unit", "lettable_area", "let_area")


def units_basis(ci, total, let, occupancy):
    drop(ci, *AREA)
    set_claim(ci, "occupancy_basis", "units")
    set_claim(ci, "occupancy_bps", occupancy)
    ci["claims"]["units_total"] = claim(total, RR)
    ci["claims"]["units_let"] = claim(let, RR)


def land(ci):
    set_claim(ci, "property_use_class", "land")
    drop(ci, "reporting_date", "occupancy_basis", "occupancy_bps", *AREA)
    del ci["documents"][RR]


def no_debt(ci, keep_statement=False):
    set_claim(ci, "debt_present", "no")
    drop(ci, *DEBT)
    if not keep_statement:
        del ci["documents"][DS]


# ------------------------------------------------------------------ fund_nav bases

NAV08, NAV09, POL = (
    "documents/nav_statement_2026_08.pdf",
    "documents/nav_statement_2026_09.pdf",
    "documents/valuation_policy.pdf",
)


def fclaim(value, *docs):
    locs = {NAV08: "p.1, table 1, row 1", NAV09: "p.1, table 1, row 1", POL: "s.4.2"}
    return {"value": value, "support": [{"document": d, "locator": locs[d], "found": value} for d in docs]}


def fund_nav_initial():
    return {
        "schema_version": "loquitur.fund_nav.input.v2",
        "workflow": "fund_nav_initial",
        "evaluation_clock": "2026-09-14T09:00:00Z",
        "parameter_set": "equity_other",
        "subject": {"scheme": "issuer_class_ref", "id": "example-fund-a-class-x"},
        "claims": {
            "share_class_id": fclaim("example-fund-a-class-x", NAV08),
            "valuation_date": fclaim("2026-08-31", NAV08),
            "reporting_currency": fclaim("EUR", NAV08),
            "nav_frequency": fclaim("monthly", POL),
            "nav_per_unit": fclaim("9.6450", NAV08),
            "units_outstanding": fclaim("1000000.0000", NAV08),
            "net_assets_total": fclaim("9645000.00", NAV08),
            "net_assets_scope": fclaim("share_class", NAV08),
            "valuation_method_basis": fclaim("administrator_calculated", POL),
            "calculating_party_class": fclaim("administrator", NAV08),
        },
        "documents": {
            NAV08: {"class": "administrator_nav_statement", "as_of": "2026-08-31"},
            POL: {"class": "fund_valuation_policy", "as_of": "2026-01-15"},
        },
        "predecessor": None,
    }


def fund_nav_update(nav="10.2345", total="10234500.00", previous_nav="9.6450", previous_total="9645000.00"):
    ci = {
        "schema_version": "loquitur.fund_nav.input.v2",
        "workflow": "fund_nav_update",
        "evaluation_clock": "2026-10-12T09:00:00Z",
        "parameter_set": "equity_other",
        "subject": {"scheme": "issuer_class_ref", "id": "example-fund-a-class-x"},
        "claims": {
            "share_class_id": fclaim("example-fund-a-class-x", NAV09),
            "valuation_date": fclaim("2026-09-30", NAV09),
            "reporting_currency": fclaim("EUR", NAV09),
            "nav_frequency": fclaim("monthly", POL),
            "nav_per_unit": fclaim(nav, NAV09),
            "units_outstanding": fclaim("1000000.0000", NAV09),
            "net_assets_total": fclaim(total, NAV09),
            "net_assets_scope": fclaim("share_class", NAV09),
            "valuation_method_basis": fclaim("administrator_calculated", POL),
            "calculating_party_class": fclaim("administrator", NAV09),
        },
        "documents": {
            NAV09: {"class": "administrator_nav_statement", "as_of": "2026-09-30"},
            POL: {"class": "fund_valuation_policy", "as_of": "2026-01-15"},
        },
        "predecessor": None,
    }
    prev = {k: v["value"] for k, v in ci["claims"].items() if k not in DATE_CLAIMS}
    prev.update({"nav_per_unit": previous_nav, "net_assets_total": previous_total})
    ci["predecessor"] = {
        "bundle_id": "bundle_fund_example_2026_0001",
        "snapshot_seq": 1,
        "valuation_date": "2026-08-31",
        "parameter_set": "equity_other",
        "manifest_sha256": "sha256:" + "1" * 64,
        "claims": prev,
    }
    return ci


# ------------------------------------------------------------------ the vectors

VECTORS: list[dict] = []


def rule(rule_id, result, codes=()):
    return {"rule_id": rule_id, "result": result, "codes": sorted(codes)}


def vector(
    kind,
    case,
    category,
    description,
    ci,
    *,
    asset="property",
    refusal=None,
    rules=(),
    levels=None,
    codes=None,
    exhaustive=False,
    continuity=None,
    set_changed=None,
):
    v = {
        "vector_format": FORMAT,
        "id": "%s.%s" % (kind, case),
        "kind": kind,
        "category": category,
        "description": description,
        "profile": {
            "policy_id": "loquitur.policy." + asset,
            "version": VERSIONS[asset],
            "policy_pack_sha256": pack_digest(asset),
        },
        "members": ["canonical_input.json", *sorted(ci["documents"])],
        "canonical_input": ci,
    }
    if refusal is not None:
        v["expected"] = {"refusal": refusal}
    else:
        exp = {
            "refusal": None,
            "rules": list(rules),
            "rules_exhaustive": exhaustive,
            "claim_levels": levels or {},
            "codes": sorted(codes),
            "status": status_of(codes),
        }
        if continuity is not None:
            exp["continuity_status"] = continuity
        if set_changed is not None:
            exp["parameter_set_changed"] = set_changed
        v["expected"] = exp
    VECTORS.append(v)


def build_part_of_whole():
    k = "part_of_whole"
    vector(
        k,
        "pass",
        "pass",
        "Let area 750.00 within lettable area 1000.00.",
        property_pre_listing(),
        rules=[rule("PR-011", "pass")],
        levels={"let_area": "consistent", "lettable_area": "consistent"},
        codes=BASE,
    )
    ci = property_pre_listing()
    set_claim(ci, "let_area", "1000.01")
    set_claim(ci, "occupancy_bps", "10000")
    vector(
        k,
        "boundary",
        "boundary",
        "Let area 1000.01 against lettable area 1000.00: 1000.005 <= 1000.005, the half "
        "units meet, so the constraint holds.",
        ci,
        rules=[rule("PR-011", "pass"), rule("PR-012", "pass")],
        codes=BASE,
    )
    ci = property_pre_listing()
    set_claim(ci, "let_area", "1000.02")
    set_claim(ci, "occupancy_bps", "10000")
    vector(
        k,
        "just_outside",
        "just_outside",
        "Let area 1000.02 against lettable area 1000.00 exceeds the whole beyond "
        "the half units; the two areas stay below consistent although the occupancy ratio holds.",
        ci,
        rules=[rule("PR-011", "review", [NR]), rule("PR-012", "pass")],
        levels={"let_area": "located", "lettable_area": "located"},
        codes=BASE | {NR},
    )
    ci = property_pre_listing()
    drop(ci, "let_area")
    vector(
        k,
        "missing",
        "missing",
        "Let area missing with an area basis: reported by PR-001 only.",
        ci,
        rules=[rule("PR-001", "review", [MRI]), rule("PR-011", "not_applicable"), rule("PR-012", "not_applicable")],
        codes={MRI, REP, FOK},
    )
    ci = property_pre_listing()
    set_claim(ci, "let_area", "-5")
    vector(
        k,
        "malformed_negative",
        "malformed",
        "A negative let area is not a value of a non-negative decimal.",
        ci,
        refusal="input_value_type",
    )
    ci = property_pre_listing()
    set_claim(ci, "let_area", "1e3")
    vector(k, "malformed_exponent", "malformed", "An exponent is not a decimal string.", ci, refusal="input_value_type")
    ci = property_pre_listing()
    units_basis(ci, "3", "4", "10000")
    vector(
        k,
        "adversarial_counts",
        "adversarial",
        "Four units let of three: exact counts have no half unit, so the "
        "part exceeds the whole; the occupancy of 10000 does not follow from four over three either.",
        ci,
        rules=[rule("PR-011", "review", [NR]), rule("PR-012", "review", [NR])],
        codes=BASE | {NR},
    )
    ci = property_pre_listing()
    set_claim(ci, "let_area", "７５０.00")
    vector(
        k,
        "adversarial_unicode_digits",
        "adversarial",
        "Full-width digits are not ASCII digits.",
        ci,
        refusal="input_value_type",
    )


def build_occupancy():
    k = "ratio_consistency_occupancy"
    vector(
        k,
        "pass",
        "pass",
        "750.00 over 1000.00 is 7500 bps.",
        property_pre_listing(),
        rules=[rule("PR-012", "pass")],
        levels={"occupancy_bps": "consistent"},
        codes=BASE,
    )
    ci = property_pre_listing()
    units_basis(ci, "3", "1", "3333")
    vector(
        k,
        "pass_units",
        "pass",
        "One unit let of three, exact counts: 3333.33 bps, written 3333.",
        ci,
        rules=[rule("PR-011", "pass"), rule("PR-012", "pass")],
        levels={"occupancy_bps": "consistent"},
        codes=BASE,
    )
    for case, occ in (("boundary_low", "7500"), ("boundary_high", "7501")):
        ci = property_pre_listing()
        set_claim(ci, "let_area", "750.05")
        set_claim(ci, "occupancy_bps", occ)
        vector(
            k,
            case,
            "boundary",
            "750.05 over 1000.00 is 7500.5 bps: %s is within the rounding to the nearest." % occ,
            ci,
            rules=[rule("PR-012", "pass")],
            codes=BASE,
        )
    for case, occ in (("just_outside_low", "7499"), ("just_outside_high", "7505")):
        ci = property_pre_listing()
        set_claim(ci, "occupancy_bps", occ)
        vector(
            k,
            case,
            "just_outside",
            "750.00 over 1000.00 is 7500 bps; %s is outside the half unit." % occ,
            ci,
            rules=[rule("PR-012", "review", [NR])],
            levels={"occupancy_bps": "located", "let_area": "located", "lettable_area": "located"},
            codes=BASE | {NR},
        )
    ci = property_pre_listing()
    units_basis(ci, "3", "1", "3334")
    vector(
        k,
        "just_outside_units",
        "just_outside",
        "One unit of three is 3333.33 bps; 3334 is not the nearest.",
        ci,
        rules=[rule("PR-012", "review", [NR])],
        levels={"occupancy_bps": "located"},
        codes=BASE | {NR},
    )
    for case, occ, result in (
        ("boundary_exact_tie_low", "312", "pass"),
        ("boundary_exact_tie_high", "313", "pass"),
        ("just_outside_exact_tie", "311", "review"),
    ):
        ci = property_pre_listing()
        units_basis(ci, "32", "1", occ)
        vector(
            k,
            case,
            "boundary" if result == "pass" else "just_outside",
            "One unit let of 32, exact counts: exactly 312.5 bps, a tie that both 312 and 313 meet at the end of "
            "their half unit; %s %s." % (occ, "passes" if result == "pass" else "does not"),
            ci,
            rules=[rule("PR-012", result, [NR] if result == "review" else [])],
            codes=BASE | ({NR} if result == "review" else set()),
        )
    ci = property_pre_listing()
    drop(ci, "occupancy_basis")
    vector(
        k,
        "missing_basis",
        "missing",
        "No occupancy basis: the basis and, failing closed, the unit counts are "
        "required and missing; the ratio is not evaluated.",
        ci,
        rules=[rule("PR-001", "review", [MRI]), rule("PR-011", "pass"), rule("PR-012", "not_applicable")],
        codes={MRI, REP, FOK},
    )
    ci = property_pre_listing()
    set_claim(ci, "occupancy_bps", "07500")
    vector(
        k,
        "malformed_leading_zero",
        "malformed",
        "An integer string with a leading zero.",
        ci,
        refusal="input_value_type",
    )
    ci = property_pre_listing()
    set_claim(ci, "occupancy_bps", "10001")
    vector(
        k,
        "malformed_range",
        "malformed",
        "Occupancy above 10000 bps is outside the claim's range.",
        ci,
        refusal="input_value_type",
    )
    ci = property_pre_listing()
    for name in ("lettable_area", "let_area", "occupancy_bps"):
        set_claim(ci, name, "0")
    vector(
        k,
        "adversarial_zero",
        "adversarial",
        "Zero over zero: the denominator is not distinguishable from zero, so the ratio is undetermined.",
        ci,
        rules=[rule("PR-011", "pass"), rule("PR-012", "review", [NR])],
        levels={"occupancy_bps": "located"},
        codes=BASE | {NR},
    )
    ci = property_pre_listing()
    drop(ci, *AREA)
    set_claim(ci, "occupancy_basis", "erv")
    vector(
        k,
        "adversarial_erv",
        "adversarial",
        "An ERV basis cannot be reconciled with the totals: no finding, and the "
        "occupancy stays located, never consistent.",
        ci,
        rules=[rule("PR-011", "not_applicable"), rule("PR-012", "not_applicable")],
        levels={"occupancy_bps": "located"},
        codes=BASE,
    )
    ci = property_pre_listing()
    set_claim(ci, "let_area", "1")
    set_claim(ci, "lettable_area", "3")
    set_claim(ci, "occupancy_bps", "1500")
    vector(
        k,
        "adversarial_coarse_precision",
        "adversarial",
        "Areas written as 1 and 3 have half units of 0.5, so "
        "every ratio from 1428 to 6000 bps is compatible: 1500 passes. The weakness is stated, not hidden.",
        ci,
        rules=[rule("PR-011", "pass"), rule("PR-012", "pass")],
        codes=BASE,
    )
    ci = property_pre_listing()
    set_claim(ci, "occupancy_bps", "７５００")
    vector(
        k,
        "adversarial_unicode_digits",
        "adversarial",
        "Full-width digits are not ASCII digits.",
        ci,
        refusal="input_value_type",
    )
    ci = property_pre_listing()
    set_claim(ci, "occupancy_bps", "7500\n")
    vector(
        k,
        "adversarial_final_newline",
        "adversarial",
        "A pattern matches the whole string: a final newline is refused.",
        ci,
        refusal="input_value_type",
    )


def build_ltv():
    k = "ratio_consistency_ltv"
    vector(
        k,
        "pass",
        "pass",
        "Debt 650000.00 over value 1000000.00 is 6500 bps.",
        property_pre_listing(),
        rules=[rule("PR-013", "pass")],
        levels={"ltv_bps": "consistent", "outstanding_debt": "consistent", "appraised_value": "consistent"},
        codes=BASE,
    )
    ci = property_pre_listing()
    set_claim(ci, "outstanding_debt", "650000")
    set_claim(ci, "appraised_value", "1000000")
    vector(
        k,
        "pass_no_decimals",
        "pass",
        "Debt 650000 over value 1000000, no decimals: 6500 passes.",
        ci,
        rules=[rule("PR-013", "pass")],
        codes=BASE,
    )
    for case, ltv in (("boundary_low", "6500"), ("boundary_high", "6501")):
        ci = property_pre_listing()
        set_claim(ci, "outstanding_debt", "650050.00")
        set_claim(ci, "ltv_bps", ltv)
        vector(
            k,
            case,
            "boundary",
            "Debt 650050.00 over 1000000.00 is exactly 6500.5 bps: the tie, %s passes." % ltv,
            ci,
            rules=[rule("PR-013", "pass")],
            codes=BASE,
        )
    ci = property_pre_listing()
    set_claim(ci, "outstanding_debt", "650060.00")
    vector(
        k,
        "just_outside",
        "just_outside",
        "Debt 650060.00 over value 1000000.00 is 6500.6 bps; 6500 is outside the rounding bound.",
        ci,
        rules=[rule("PR-013", "review", [NR])],
        levels={"ltv_bps": "located", "outstanding_debt": "located", "appraised_value": "located"},
        codes=BASE | {NR},
    )
    ci = property_pre_listing()
    set_claim(ci, "outstanding_debt", "650060.00")
    set_claim(ci, "ltv_bps", "6501")
    vector(
        k,
        "pass_nearest",
        "pass",
        "Debt 650060.00 over value 1000000.00 is 6500.6 bps; 6501 is the nearest.",
        ci,
        rules=[rule("PR-013", "pass")],
        codes=BASE,
    )
    ci = property_pre_listing()
    drop(ci, "outstanding_debt")
    vector(
        k,
        "missing",
        "missing",
        "Outstanding debt missing while debt is declared: reported by PR-001 only.",
        ci,
        rules=[rule("PR-001", "review", [MRI]), rule("PR-013", "not_applicable")],
        codes={MRI, REP, FOK},
    )
    ci = property_pre_listing()
    set_claim(ci, "ltv_bps", "1234567890")
    vector(
        k,
        "malformed_ten_digits",
        "malformed",
        "An integer string of ten digits is above the technical limit.",
        ci,
        refusal="input_value_type",
    )
    ci = property_pre_listing()
    set_claim(ci, "ltv_bps", "6500.0")
    vector(k, "malformed_fraction", "malformed", "An integer string has no fraction.", ci, refusal="input_value_type")
    ci = property_pre_listing()
    set_claim(ci, "debt_currency", "USD")
    vector(
        k,
        "adversarial_currency",
        "adversarial",
        "Debt in USD over a value in EUR: no conversion, the rule says currency mismatch.",
        ci,
        rules=[rule("PR-013", "review", [NR])],
        levels={"ltv_bps": "located"},
        codes=BASE | {NR},
    )
    ci = property_pre_listing()
    set_claim(ci, "outstanding_debt", "1200000.00")
    set_claim(ci, "ltv_bps", "12000")
    vector(
        k,
        "adversarial_no_cap",
        "adversarial",
        "An LTV of 12000 bps that follows from its operands passes: the profile never judges a level.",
        ci,
        rules=[rule("PR-013", "pass")],
        levels={"ltv_bps": "consistent"},
        codes=BASE,
    )
    ci = property_pre_listing()
    set_claim(ci, "ltv_basis", "other_disclosed")
    vector(
        k,
        "adversarial_other_basis",
        "adversarial",
        "Another basis of the LTV is not reconciled: not applicable, and the LTV stays located.",
        ci,
        rules=[rule("PR-013", "not_applicable")],
        levels={"ltv_bps": "located"},
        codes=BASE,
    )
    ci = property_pre_listing()
    set_claim(ci, "appraised_value", "0")
    vector(
        k,
        "adversarial_zero_value",
        "adversarial",
        "A value of 0 is not distinguishable from zero: the ratio is undetermined.",
        ci,
        rules=[rule("PR-013", "review", [NR])],
        levels={"ltv_bps": "located"},
        codes=BASE | {NR},
    )


def build_conditional():
    k = "conditional_requirement"
    vector(
        k,
        "pass",
        "pass",
        "Debt declared, with the statement and every debt claim.",
        property_pre_listing(),
        rules=[rule("PR-003", "pass", [REP]), rule("PR-014", "pass")],
        codes=BASE,
    )
    ci = property_pre_listing()
    no_debt(ci)
    vector(
        k,
        "boundary_no_debt",
        "boundary",
        "No debt declared and no debt evidence: nothing is required or cited.",
        ci,
        rules=[
            rule("PR-003", "pass", [REP]),
            rule("PR-013", "not_applicable"),
            rule("PR-014", "pass"),
            rule("PR-015", "not_applicable"),
        ],
        codes=BASE,
    )
    ci = property_pre_listing()
    del ci["documents"][DS]
    vector(
        k,
        "just_outside_no_statement",
        "just_outside",
        "Debt declared without a debt statement: the class is missing, and the debt claims cannot be located.",
        ci,
        rules=[rule("PR-003", "review", [NR]), rule("PR-004", "review", [UKC])],
        codes={RCP, FOK, NR, UKC},
    )
    ci = property_pre_listing()
    drop(ci, "debt_present", *DEBT)
    del ci["documents"][DS]
    vector(
        k,
        "missing_declaration",
        "missing",
        "No debt declaration: fail closed, every debt claim and the statement are required.",
        ci,
        rules=[rule("PR-001", "review", [MRI]), rule("PR-003", "review", [NR]), rule("PR-014", "not_applicable")],
        codes={MRI, NR, FOK},
    )
    for case, value in (("malformed_case", "Yes"), ("malformed_value", "maybe")):
        ci = property_pre_listing()
        ci["claims"]["debt_present"]["value"] = value
        vector(k, case, "malformed", "%r is not a value of the enumeration." % value, ci, refusal="input_value_type")
    ci = property_pre_listing()
    no_debt(ci, keep_statement=True)
    vector(
        k,
        "adversarial_statement_without_debt",
        "adversarial",
        "No debt declared, but a debt statement is in the bundle.",
        ci,
        rules=[rule("PR-003", "pass", [REP]), rule("PR-014", "review", [CED])],
        codes=BASE | {CED},
    )
    ci = property_pre_listing()
    no_debt(ci)
    ci["documents"][FA] = {"class": "financial_analysis", "as_of": "2026-09-30"}
    ci["claims"]["ltv_bps"] = claim("6500", FA)
    vector(
        k,
        "adversarial_ltv_without_debt",
        "adversarial",
        "No debt declared, but an LTV is declared.",
        ci,
        rules=[rule("PR-013", "not_applicable"), rule("PR-014", "review", [CED])],
        levels={"ltv_bps": "located"},
        codes=BASE | {CED},
    )
    ci = property_pre_listing()
    land(ci)
    vector(
        k,
        "adversarial_land",
        "adversarial",
        "Land without a rent roll and without occupancy: nothing is cited.",
        ci,
        rules=[rule("PR-003", "pass", [REP]), rule("PR-011", "not_applicable"), rule("PR-012", "not_applicable")],
        codes=BASE,
    )


def build_claim_conflict():
    k = "claim_conflict"
    vector(
        k,
        "pass",
        "pass",
        "Debt charged on the property and a charge noted in the extract.",
        property_pre_listing(),
        rules=[rule("PR-015", "pass")],
        codes=BASE,
    )
    ci = property_pre_listing()
    set_claim(ci, "debt_secured_on_property", "no")
    set_claim(ci, "encumbrances_noted", "no")
    vector(
        k,
        "boundary",
        "boundary",
        "Debt not charged on the property and no charge noted.",
        ci,
        rules=[rule("PR-015", "pass")],
        codes=BASE,
    )
    ci = property_pre_listing()
    set_claim(ci, "encumbrances_noted", "no")
    vector(
        k,
        "just_outside",
        "just_outside",
        "The lender says the debt is charged on the property; the extract notes no charge.",
        ci,
        rules=[rule("PR-015", "review", [CED])],
        levels={"debt_secured_on_property": "located", "encumbrances_noted": "located"},
        codes=BASE | {CED},
    )
    ci = property_pre_listing()
    drop(ci, "encumbrances_noted")
    vector(
        k,
        "missing",
        "missing",
        "The extract's claim is missing: reported by PR-001 only.",
        ci,
        rules=[rule("PR-001", "review", [MRI]), rule("PR-015", "not_applicable")],
        codes={MRI, REP, FOK},
    )
    ci = property_pre_listing()
    set_claim(ci, "debt_secured_on_property", "true")
    vector(k, "malformed", "malformed", "'true' is not a value of the enumeration.", ci, refusal="input_value_type")
    ci = property_pre_listing()
    set_claim(ci, "encumbrances_noted", "no")
    vector(
        k,
        "adversarial_conflict_with_ltv",
        "adversarial",
        "A conflict does not touch the LTV, which is not in the "
        "combination: the LTV stays consistent, the two conflicting claims stay located.",
        ci,
        rules=[rule("PR-013", "pass"), rule("PR-015", "review", [CED])],
        levels={
            "ltv_bps": "consistent",
            "outstanding_debt": "consistent",
            "debt_secured_on_property": "located",
            "encumbrances_noted": "located",
        },
        codes=BASE | {CED},
    )
    ci = property_pre_listing()
    no_debt(ci)
    set_claim(ci, "encumbrances_noted", "no")
    vector(
        k,
        "adversarial_no_debt",
        "adversarial",
        "No debt and no charge: the combination is not evaluated, no conflict.",
        ci,
        rules=[rule("PR-015", "not_applicable")],
        codes=BASE,
    )


def build_dates():
    k = "date_rules_and_lineage"
    vector(
        k,
        "pass_pre_listing",
        "pass",
        "Rent roll ten days before the valuation date.",
        property_pre_listing(),
        rules=[rule("PR-004", "pass")],
        levels={"reporting_date": "consistent", "debt_as_of": "consistent", "valuation_date": "consistent"},
        codes=BASE,
    )
    vector(
        k,
        "pass_review",
        "pass",
        "A review with a later rent roll and a later valuation: linked.",
        property_review(),
        rules=[rule("PR-009", "pass"), rule("PR-010", "pass")],
        codes=BASE,
        continuity="linked",
    )
    ci = property_pre_listing()
    set_claim(ci, "reporting_date", "2026-08-31")
    ci["documents"][RR]["as_of"] = "2026-08-31"
    vector(
        k,
        "boundary_window",
        "boundary",
        "Rent roll exactly 30 days before the valuation date.",
        ci,
        rules=[rule("PR-004", "pass")],
        codes=BASE,
    )
    ci = property_review()
    ci["predecessor"]["valuation_date"] = "2026-03-31"
    ci["predecessor"]["reporting_date"] = "2026-05-08"
    vector(
        k,
        "boundary_gap",
        "boundary",
        "Reporting dates exactly 135 days apart, quarterly: linked.",
        ci,
        rules=[rule("PR-009", "pass")],
        codes=BASE,
        continuity="linked",
    )
    ci = property_pre_listing()
    set_claim(ci, "reporting_date", "2026-08-30")
    ci["documents"][RR]["as_of"] = "2026-08-30"
    vector(
        k,
        "just_outside_window",
        "just_outside",
        "Rent roll 31 days before the valuation date: it supports nothing.",
        ci,
        rules=[rule("PR-004", "review", [UKC])],
        levels={"occupancy_bps": "asserted"},
        codes=BASE | {UKC},
    )
    ci = property_review()
    ci["predecessor"]["valuation_date"] = "2026-03-31"
    ci["predecessor"]["reporting_date"] = "2026-05-07"
    vector(
        k,
        "just_outside_gap",
        "just_outside",
        "Reporting dates 136 days apart, quarterly: a gap, reported without a code.",
        ci,
        rules=[rule("PR-009", "pass")],
        codes=BASE,
        continuity="gap",
    )
    ci = property_review()
    ci["predecessor"]["reporting_date"] = "2026-09-20"
    vector(
        k,
        "just_outside_restated",
        "just_outside",
        "The same reporting date as the predecessor: restated.",
        ci,
        rules=[rule("PR-009", "review", [NR])],
        codes=BASE | {NR},
        continuity="restated",
    )
    ci = property_pre_listing()
    drop(ci, "reporting_date")
    vector(
        k,
        "missing_reporting_date",
        "missing",
        "No reporting date: missing, and the rent roll, whose date rule needs it, supports nothing.",
        ci,
        rules=[rule("PR-001", "review", [MRI]), rule("PR-004", "review", [UKC])],
        codes={MRI, REP, FOK, UKC},
    )
    ci = property_pre_listing()
    set_claim(ci, "reporting_date", "2026-02-30")
    vector(
        k,
        "malformed_calendar_date",
        "malformed",
        "2026-02-30 passes the pattern of the schema but is not a calendar date: the evaluator refuses it.",
        ci,
        refusal="input_value_type",
    )
    ci = property_review()
    ci["predecessor"]["valuation_date"] = "2026-10-01"
    vector(
        k,
        "adversarial_older_valuation",
        "adversarial",
        "A valuation older than the predecessor's: broken.",
        ci,
        rules=[rule("PR-009", "review", [NR])],
        codes=BASE | {NR},
        continuity="broken",
    )
    ci = property_review()
    set_claim(ci, "reporting_date", "2026-10-13")
    ci["documents"][RR]["as_of"] = "2026-10-13"
    vector(
        k,
        "adversarial_future_reporting_date",
        "adversarial",
        "A reporting date after the evaluation clock.",
        ci,
        rules=[rule("PR-002", "review", [NR]), rule("PR-004", "review", [UKC])],
        codes=BASE | {NR, UKC},
        continuity="linked",
    )
    ci = property_pre_listing()
    set_claim(ci, "debt_as_of", "2026-09-29")
    ci["documents"][DS]["as_of"] = "2026-09-29"
    vector(
        k,
        "adversarial_debt_before_valuation",
        "adversarial",
        "A debt statement dated before the valuation: it supports nothing.",
        ci,
        rules=[rule("PR-004", "review", [UKC])],
        levels={"outstanding_debt": "asserted"},
        codes=BASE | {UKC},
    )
    ci = property_review()
    land(ci)
    ci["predecessor"]["reporting_date"] = None
    ci["predecessor"]["claims"] = plain(ci)
    ci["predecessor"]["claims"].update({"appraised_value": "990000.00", "ltv_bps": "6566"})
    vector(
        k,
        "adversarial_land_lineage",
        "adversarial",
        "Land has no reporting date: the lineage date is the valuation date, 92 days later, linked.",
        ci,
        rules=[rule("PR-009", "pass")],
        codes=BASE,
        continuity="linked",
    )


def build_sets():
    k = "parameter_sets"
    quarterly = property_review_dated("2026-09-02", "2026-06-03")
    vector(
        k,
        "pass_quarterly",
        "pass",
        "A rent roll 40 days old is fresh under the quarterly set.",
        quarterly,
        rules=[rule("PR-007", "pass", [FOK])],
        codes=BASE,
        continuity="linked",
        set_changed=False,
    )
    ci = copy.deepcopy(quarterly)
    ci["parameter_set"] = "monthly_reporting"
    vector(
        k,
        "just_outside_monthly",
        "just_outside",
        "The same input under the monthly set: the rent roll is in the warning band and the reporting dates are a gap.",
        ci,
        rules=[rule("PR-007", "warn", [FWARN])],
        codes={RCP, REP, FWARN},
        continuity="gap",
        set_changed=True,
    )
    ci = property_review_dated("2026-07-12", "2026-04-12")
    vector(
        k,
        "boundary_92_days",
        "boundary",
        "A rent roll exactly 92 days old under the quarterly set is fresh.",
        ci,
        rules=[rule("PR-007", "pass", [FOK])],
        codes=BASE,
    )
    ci = property_review_dated("2026-07-11", "2026-04-11")
    vector(
        k,
        "just_outside_93_days",
        "just_outside",
        "A rent roll 93 days old under the quarterly set is in the warning band.",
        ci,
        rules=[rule("PR-007", "warn", [FWARN])],
        codes={RCP, REP, FWARN},
    )
    for case, as_of, age, category in (
        ("boundary_stale_limit", "2025-03-13", 550, "boundary"),
        ("just_outside_stale_limit", "2025-03-12", 551, "just_outside"),
    ):
        ci = fund_nav_initial()
        ci["documents"]["documents/valuation_policy.pdf"]["as_of"] = as_of
        stale = age > 550
        vector(
            k,
            case,
            category,
            "A valuation policy %d days old against the stale value of 550 days of the equity set: %s."
            % (age, "stale, and the class is required" if stale else "the last day of the warning band"),
            ci,
            asset="fund_nav",
            rules=[rule("FN-008", "review" if stale else "warn", ["MARK_STALE", NR] if stale else [FWARN])],
            codes={RCP, REP, "MARK_STALE", NR} if stale else {RCP, REP, FWARN},
        )
    ci = copy.deepcopy(quarterly)
    del ci["parameter_set"]
    vector(k, "missing", "missing", "No parameter set: refused, there is no default.", ci, refusal="input_shape")
    for case, value, code in (
        ("malformed_case", "Quarterly_reporting", "parameter_set_unknown"),
        ("adversarial_trailing_space", "quarterly_reporting ", "parameter_set_unknown"),
        ("adversarial_set_of_another_pack", "equity_other", "parameter_set_unknown"),
        ("adversarial_not_a_string", 5, "input_shape"),
    ):
        ci = copy.deepcopy(quarterly)
        ci["parameter_set"] = value
        vector(
            k,
            case,
            "malformed" if case.startswith("malformed") else "adversarial",
            "parameter_set %s: compared by bytes with the ids of this pack." % json.dumps(value),
            ci,
            refusal=code,
        )
    ci = copy.deepcopy(quarterly)
    ci["predecessor"]["parameter_set"] = "monthly_reporting"
    vector(
        k,
        "adversarial_changed_set",
        "adversarial",
        "The predecessor ran under another set: the outcomes do not change, the change is reported.",
        ci,
        rules=[rule("PR-007", "pass", [FOK]), rule("PR-009", "pass")],
        codes=BASE,
        continuity="linked",
        set_changed=True,
    )
    ci = fund_nav_update("10.0600", "10060000.00", "10.0000", "10000000.00")
    vector(
        k,
        "fund_nav_equity_other",
        "pass",
        "A NAV move of 60 bps is below the 100 bps of the equity set.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-011", "pass")],
        codes=BASE,
    )
    ci = fund_nav_update("10.0600", "10060000.00", "10.0000", "10000000.00")
    ci["parameter_set"] = "money_market"
    ci["predecessor"]["parameter_set"] = "money_market"
    vector(
        k,
        "fund_nav_money_market",
        "just_outside",
        "The same move of 60 bps is above the 20 bps of the money market set.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-011", "warn", [MCD])],
        codes=BASE | {MCD},
        set_changed=False,
    )


def build_regression():
    k = "required_when_regression"
    ci = fund_nav_initial()
    drop(ci, "valuation_method_basis")
    vector(
        k,
        "method_missing",
        "missing",
        "With the method missing, the independent valuation report is required "
        "(fail closed): FN-003 now cites NEEDS_REVIEW; the verdict is review as before.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-001", "review", [MRI, MMF]), rule("FN-003", "review", [NR]), rule("FN-005", "not_applicable")],
        codes={MRI, MMF, NR, FOK},
    )
    ci = fund_nav_initial()
    ci["claims"]["valuation_method_basis"] = fclaim("bespoke_method", POL)
    vector(
        k,
        "method_unlisted",
        "adversarial",
        "A method outside the list is a finding of the method rule, and the "
        "condition on it holds, so the independent report is required.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-003", "review", [NR]), rule("FN-005", "review", [MBM])],
        codes={RCP, NR, MBM, FOK},
    )
    ci = fund_nav_initial()
    ci["claims"]["valuation_method_basis"] = fclaim("mark_to_market", POL)
    vector(
        k,
        "method_market",
        "pass",
        "A listed method outside the condition: the report is not required.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-003", "pass", [REP])],
        codes=BASE,
    )
    ci = fund_nav_initial()
    ci["claims"]["valuation_method_basis"] = fclaim("mark_to_model", POL)
    vector(
        k,
        "method_model",
        "just_outside",
        "A model method requires the independent report, which is missing.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-003", "review", [NR])],
        codes={RCP, NR, FOK},
    )


def build_material():
    k = "material_change_regression"
    ci = property_review()
    set_claim(ci, "appraised_value", "1050000.00")
    set_claim(ci, "outstanding_debt", "682500.00")
    ci["predecessor"]["claims"]["appraised_value"] = "1000000.00"
    vector(
        k,
        "value_exactly_at_the_threshold",
        "boundary",
        "A value move of exactly 500 bps of the predecessor is "
        "material: the comparison is exact, at or above the threshold.",
        ci,
        rules=[rule("PR-010", "warn", [MCD]), rule("PR-013", "pass")],
        codes=BASE | {MCD},
    )
    ci = property_review()
    set_claim(ci, "appraised_value", "1049999.99")
    set_claim(ci, "outstanding_debt", "682500.00")
    ci["predecessor"]["claims"]["appraised_value"] = "1000000.00"
    vector(
        k,
        "value_just_below_the_threshold",
        "just_outside",
        "A value move of 499.9999 bps is not material: no rounding before the comparison.",
        ci,
        rules=[rule("PR-010", "pass"), rule("PR-013", "pass")],
        codes=BASE,
    )
    for case, before, result in (
        ("occupancy_exactly_at_the_threshold", "6500", "warn"),
        ("occupancy_just_below_the_threshold", "6501", "pass"),
    ):
        ci = property_review()
        ci["predecessor"]["claims"]["occupancy_bps"] = before
        vector(
            k,
            case,
            "boundary" if result == "warn" else "just_outside",
            "An occupancy move from %s to 7500 is %d points, against 1000." % (before, 7500 - int(before)),
            ci,
            rules=[rule("PR-010", result, [MCD] if result == "warn" else [])],
            codes=BASE | ({MCD} if result == "warn" else set()),
        )
    for case, nav, total, result in (
        ("nav_exactly_at_the_threshold", "10.1000", "10100000.00", "warn"),
        ("nav_just_below_the_threshold", "10.0999", "10099900.00", "pass"),
    ):
        ci = fund_nav_update(nav, total, "10.0000", "10000000.00")
        vector(
            k,
            case,
            "boundary" if result == "warn" else "just_outside",
            "A NAV move from 10.0000 to %s against the 100 bps of the equity set." % nav,
            ci,
            asset="fund_nav",
            rules=[rule("FN-011", result, [MCD] if result == "warn" else [])],
            codes=BASE | ({MCD} if result == "warn" else set()),
        )


def build_end_to_end():
    k = "end_to_end"
    na = "not_applicable"
    pre = [
        rule("PR-001", "pass", [RCP]),
        rule("PR-002", "pass"),
        rule("PR-003", "pass", [REP]),
        rule("PR-004", "pass"),
        rule("PR-005", "pass"),
        rule("PR-006", "pass"),
        rule("PR-007", "pass", [FOK]),
        rule("PR-008", "pass"),
        rule("PR-009", na),
        rule("PR-010", na),
        rule("PR-011", "pass"),
        rule("PR-012", "pass"),
        rule("PR-013", "pass"),
        rule("PR-014", "pass"),
        rule("PR-015", "pass"),
    ]
    consistent = {
        c: "consistent"
        for c in (
            "property_ref",
            "area_sqm",
            "valuation_date",
            "appraised_value",
            "reporting_date",
            "occupancy_bps",
            "lettable_area",
            "let_area",
            "outstanding_debt",
            "debt_as_of",
            "ltv_bps",
        )
    }
    located = {
        c: "located"
        for c in (
            "property_use_class",
            "report_date",
            "basis_of_value",
            "special_assumptions_noted",
            "material_uncertainty_noted",
            "reporting_currency",
            "valuation_method_basis",
            "valuer_class",
            "encumbrances_noted",
            "occupancy_basis",
            "rent_roll_area_unit",
            "debt_currency",
            "ltv_basis",
            "debt_secured_on_property",
        )
    }
    vector(
        k,
        "property_pre_listing",
        "pass",
        "The whole trace of a property pre-listing that passes.",
        property_pre_listing(),
        rules=pre,
        exhaustive=True,
        levels={**consistent, **located},
        codes=BASE,
        continuity="first",
    )
    review = [r if r["rule_id"] not in ("PR-009", "PR-010") else rule(r["rule_id"], "pass") for r in pre]
    vector(
        k,
        "property_review",
        "pass",
        "The whole trace of a property review that passes.",
        property_review(),
        rules=review,
        exhaustive=True,
        levels={**consistent, **located},
        codes=BASE,
        continuity="linked",
        set_changed=False,
    )
    fn = [
        rule("FN-001", "pass", [RCP]),
        rule("FN-002", "pass"),
        rule("FN-003", "pass", [REP]),
        rule("FN-004", "pass"),
        rule("FN-005", "pass"),
        rule("FN-006", "pass"),
        rule("FN-007", "pass"),
        rule("FN-008", "pass", [FOK]),
        rule("FN-009", "pass"),
        rule("FN-010", na),
        rule("FN-011", na),
    ]
    levels = {
        "nav_per_unit": "consistent",
        "units_outstanding": "consistent",
        "net_assets_total": "consistent",
        "valuation_date": "consistent",
        "share_class_id": "located",
        "reporting_currency": "located",
        "nav_frequency": "located",
        "net_assets_scope": "located",
        "valuation_method_basis": "located",
        "calculating_party_class": "located",
    }
    vector(
        k,
        "fund_nav_initial",
        "pass",
        "The whole trace of a fund_nav initial run that passes.",
        fund_nav_initial(),
        asset="fund_nav",
        rules=fn,
        exhaustive=True,
        levels=levels,
        codes=BASE,
        continuity="first",
    )
    upd = fn[:9] + [rule("FN-010", "pass"), rule("FN-011", "warn", [MCD])]
    vector(
        k,
        "fund_nav_update",
        "pass",
        "The whole trace of a fund_nav update whose NAV moved 611 bps against the 100 bps of the equity set.",
        fund_nav_update(),
        asset="fund_nav",
        rules=upd,
        exhaustive=True,
        levels=levels,
        codes=BASE | {MCD},
        continuity="linked",
        set_changed=False,
    )


def horizon(case, category, description, issued, effective, days, clock, expected):
    return {
        "vector_format": HORIZON_FORMAT,
        "id": "verdict_horizon.%s" % case,
        "kind": "verdict_horizon",
        "category": category,
        "description": description,
        "input": {"issued_at": issued, "effective_at": effective, "horizon_days": days, "clock": clock},
        "expected": expected,
    }


def build_horizon():
    def ok(base, stale_on, state):
        return {"refusal": None, "base": base, "stale_on": stale_on, "state": state}

    i, e = "2026-01-31T10:00:00Z", "2026-01-31T00:00:00Z"
    VECTORS.extend(
        [
            horizon(
                "pass",
                "pass",
                "Base 2026-01-31 and 92 days: stale on 2026-05-03.",
                i,
                e,
                92,
                "2026-03-01T00:00:00Z",
                ok("2026-01-31", "2026-05-03", "current"),
            ),
            horizon(
                "boundary",
                "boundary",
                "The last second of the day the verdict becomes stale is still current.",
                i,
                e,
                92,
                "2026-05-03T23:59:59Z",
                ok("2026-01-31", "2026-05-03", "current"),
            ),
            horizon(
                "just_outside",
                "just_outside",
                "The first second of the next day is stale.",
                i,
                e,
                92,
                "2026-05-04T00:00:00Z",
                ok("2026-01-31", "2026-05-03", "stale"),
            ),
            horizon(
                "missing",
                "missing",
                "Without effective_at the base is issued_at.",
                i,
                None,
                92,
                "2026-05-04T00:00:00Z",
                ok("2026-01-31", "2026-05-03", "stale"),
            ),
            horizon(
                "malformed",
                "malformed",
                "An instant without Z is refused by the reader.",
                i,
                e,
                92,
                "2026-05-04T00:00:00",
                {"refusal": "instant_malformed"},
            ),
            horizon(
                "adversarial_forward",
                "adversarial",
                "effective_at after issued_at does not lengthen the horizon.",
                i,
                "2026-03-01T00:00:00Z",
                92,
                "2026-05-04T00:00:00Z",
                ok("2026-01-31", "2026-05-03", "stale"),
            ),
            horizon(
                "adversarial_earlier",
                "adversarial",
                "An earlier effective_at is the base.",
                i,
                "2026-01-15T00:00:00Z",
                92,
                "2026-04-17T00:00:00Z",
                ok("2026-01-15", "2026-04-17", "current"),
            ),
            horizon(
                "adversarial_leap",
                "adversarial",
                "2028-02-29 plus 365 days is 2029-02-28.",
                "2028-02-29T12:00:00Z",
                None,
                365,
                "2029-02-28T12:00:00Z",
                ok("2028-02-29", "2029-02-28", "current"),
            ),
        ]
    )


def build_value_agreement():
    """Agreement follows the declared value type (01-profile-format.md section 10.4)."""
    k = "value_agreement"
    ci = property_pre_listing()
    set_claim(ci, "property_ref", "12.10")
    vector(
        k,
        "pass",
        "pass",
        "A property reference that looks like a decimal, written the same in both documents: it agrees by bytes.",
        ci,
        rules=[rule("PR-004", "pass"), rule("PR-006", "pass")],
        levels={"property_ref": "consistent"},
        codes=BASE,
    )
    ci = property_pre_listing()
    set_claim(ci, "area_sqm", "1200.5")
    ci["claims"]["area_sqm"]["support"][1]["found"] = "1200.55"
    vector(
        k,
        "boundary",
        "boundary",
        "A decimal claim: 1200.55 in the extract is half a unit of the coarser 1200.5 away, so the two agree.",
        ci,
        rules=[rule("PR-004", "pass"), rule("PR-006", "pass")],
        levels={"area_sqm": "consistent"},
        codes=BASE,
    )
    ci = property_pre_listing()
    set_claim(ci, "property_ref", "12.10")
    ci["claims"]["property_ref"]["support"][0]["found"] = "12.1"
    vector(
        k,
        "just_outside",
        "just_outside",
        "A string claim: the title extract states 12.1 and the valuation report 12.10. As decimals they would agree; "
        "as references they differ, so the extract supports nothing and the two documents conflict.",
        ci,
        rules=[rule("PR-004", "pass"), rule("PR-006", "review", [CED])],
        levels={"property_ref": "located"},
        codes=BASE | {CED},
    )
    ci = property_pre_listing()
    ci["claims"]["occupancy_bps"]["support"][0]["found"] = "7500.4"
    vector(
        k,
        "missing",
        "missing",
        "An integer_string claim of 7500 whose only source states 7500.4: no decimal tolerance, so the claim is not "
        "supported.",
        ci,
        rules=[rule("PR-004", "review", [UKC]), rule("PR-012", "pass")],
        levels={"occupancy_bps": "asserted"},
        codes=BASE | {UKC},
    )
    ci = property_pre_listing()
    set_claim(ci, "occupancy_bps", "7500.0")
    vector(
        k,
        "malformed",
        "malformed",
        "An integer_string value written with a fraction is not of its type: the schema refuses it.",
        ci,
        refusal="input_value_type",
    )
    ci = property_pre_listing()
    set_claim(ci, "property_ref", "0012345")
    ci["claims"]["property_ref"]["support"][1]["found"] = "12345"
    vector(
        k,
        "adversarial_leading_zeros",
        "adversarial",
        "A register reference with leading zeros, 0012345, against 12345 in the valuation report: different "
        "references, a conflict.",
        ci,
        rules=[rule("PR-006", "review", [CED])],
        levels={"property_ref": "located"},
        codes=BASE | {CED},
    )
    ci = fund_nav_initial()
    set_claim(ci, "share_class_id", "123")
    ci["claims"]["share_class_id"]["support"][0]["found"] = "123.4"
    vector(
        k,
        "adversarial_share_class",
        "adversarial",
        "A share class identifier 123 whose statement says 123.4: not a decimal claim, so it is not supported.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-004", "review", [UKC])],
        levels={"share_class_id": "asserted"},
        codes=BASE | {UKC},
    )

    ci = fund_nav_initial()
    ci["claims"]["share_class_id"]["support"][0]["locator"] = "   "
    vector(
        k,
        "adversarial_blank_locator",
        "adversarial",
        "The only source of the share class agrees but its locator is blank: the claim is document_supported, "
        "below located, so it is not supported enough.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-004", "review", [UKC])],
        levels={"share_class_id": "document_supported"},
        codes=BASE | {UKC},
    )


def _area_entries(ci, *entries):
    """Support entries of area_sqm: (document, locator, found) in the order given."""
    ci["claims"]["area_sqm"]["support"] = [{"document": d, "locator": loc, "found": f} for d, loc, f in entries]


def build_source_conflicts():
    """Every support entry is compared with every entry of another document, in any order (section 11.5)."""
    k = "source_conflicts"
    ci = property_pre_listing()
    _area_entries(ci, (VR, "p.2, s.1", "1200.50"), (VR, "p.9, annex", "1200.50"), (TE, "p.1, header", "1200.50"))
    vector(
        k,
        "pass",
        "pass",
        "The valuation report cites the area twice and the extract once, all with the same value.",
        ci,
        rules=[rule("PR-006", "pass")],
        levels={"area_sqm": "consistent"},
        codes=BASE,
    )
    ci = property_pre_listing()
    _area_entries(ci, (VR, "p.2, s.1", "1200.50"), (VR, "p.9, annex", "1200.5"), (TE, "p.1, header", "1200.50"))
    vector(
        k,
        "boundary",
        "boundary",
        "Two entries of the valuation report written with different precision and the extract: every pair agrees.",
        ci,
        rules=[rule("PR-006", "pass")],
        levels={"area_sqm": "consistent"},
        codes=BASE,
    )
    ci = property_pre_listing()
    _area_entries(ci, (VR, "p.2, s.1", "1200.50"), (VR, "p.9, annex", "900.00"), (TE, "p.1, header", "1200.50"))
    vector(
        k,
        "just_outside",
        "just_outside",
        "The second entry of the valuation report states 900.00 against 1200.50 in the extract: a conflict, "
        "although the first entry agrees.",
        ci,
        rules=[rule("PR-006", "review", [CED])],
        levels={"area_sqm": "located"},
        codes=BASE | {CED},
    )
    ci = property_pre_listing()
    _area_entries(ci, (VR, "p.9, annex", "900.00"), (VR, "p.2, s.1", "1200.50"), (TE, "p.1, header", "1200.50"))
    vector(
        k,
        "adversarial_reversed",
        "adversarial",
        "The entries of just_outside in another order: the same conflict, whatever the order.",
        ci,
        rules=[rule("PR-006", "review", [CED])],
        levels={"area_sqm": "located"},
        codes=BASE | {CED},
    )
    ci = property_pre_listing()
    _area_entries(ci, (VR, "p.2, s.1", "1200.50"), (VR, "p.9, annex", "900.00"))
    vector(
        k,
        "adversarial_one_document",
        "adversarial",
        "Two values in one document and no other source: the rule compares sources in different documents only, so "
        "this is not a conflict (a stated limit); the entry that agrees supports the claim.",
        ci,
        rules=[rule("PR-006", "pass")],
        levels={"area_sqm": "located"},
        codes=BASE,
    )
    ci = property_pre_listing()
    _area_entries(ci, (VR, "p.2, s.1", "900.00"), (TE, "p.1, header", "900.00"))
    vector(
        k,
        "missing",
        "missing",
        "Both documents state 900.00 for a declared 1200.50: they agree with each other, and neither supports the "
        "claim.",
        ci,
        rules=[rule("PR-004", "review", [UKC]), rule("PR-006", "pass")],
        levels={"area_sqm": "asserted"},
        codes=BASE | {UKC},
    )
    ci = property_pre_listing()
    _area_entries(ci, *[(VR, "p.%d" % (i + 1), "1200.50") for i in range(17)])
    vector(
        k,
        "malformed",
        "malformed",
        "Seventeen support entries for one claim, above the limit of sixteen: the schema refuses the input.",
        ci,
        refusal="input_shape",
    )


def build_predecessor_comparison():
    """Comparisons with the predecessor are changed, unchanged or not evaluable (section 11.13)."""
    k = "predecessor_comparison"
    vector(
        k,
        "pass",
        "pass",
        "The predecessor carries every value the comparisons need, and nothing moved by its threshold.",
        property_review(),
        rules=[rule("PR-009", "pass"), rule("PR-010", "pass")],
        codes=BASE,
        continuity="linked",
    )
    ci = property_review()
    no_debt(ci)
    ci["predecessor"]["claims"] = plain(ci)
    ci["predecessor"]["claims"]["appraised_value"] = "990000.00"
    vector(
        k,
        "boundary_not_required",
        "boundary",
        "No debt in either run: the predecessor omits the debt claims, which its own declaration did not require.",
        ci,
        rules=[rule("PR-010", "pass")],
        codes=BASE,
        continuity="linked",
    )
    ci = property_review()
    del ci["predecessor"]["claims"]["appraised_value"]
    vector(
        k,
        "just_outside_one_value",
        "just_outside",
        "The predecessor omits the appraised value, which every run requires: the value move is not evaluable.",
        ci,
        rules=[rule("PR-010", "review", [NR])],
        codes=BASE | {NR},
        continuity="linked",
    )
    ci = property_review()
    ci["predecessor"]["claims"] = {"property_ref": "example-property-p"}
    vector(
        k,
        "missing_values",
        "missing",
        "The predecessor carries only the property reference: no comparison can be made, which is a review, never "
        "an unchanged result.",
        ci,
        rules=[rule("PR-009", "pass"), rule("PR-010", "review", [NR])],
        codes=BASE | {NR},
        continuity="linked",
    )
    ci = property_review()
    ci["predecessor"]["claims"]["reporting_date"] = "2026-09-20"
    vector(
        k,
        "malformed_two_dates",
        "malformed",
        "The predecessor states its reporting date as 2026-06-20 in the header and 2026-09-20 in its claims: it "
        "contradicts itself, and the evaluator refuses it.",
        ci,
        refusal="input_shape",
    )
    ci = property_review()
    ci["predecessor"]["claims"]["appraised_value"] = "990000,00"
    vector(
        k,
        "adversarial_unreadable_value",
        "adversarial",
        "The predecessor's appraised value is written with a comma: it cannot be read, so the move is not evaluable.",
        ci,
        rules=[rule("PR-010", "review", [NR])],
        codes=BASE | {NR},
        continuity="linked",
    )
    ci = property_review()
    ci["predecessor"]["valuation_date"] = "2026-02-30"
    vector(
        k,
        "adversarial_unreadable_valuation_date",
        "adversarial",
        "The predecessor's valuation date does not parse, while the lineage date is the reporting date: the lineage "
        "is linked by the reporting dates, and the older-valuation comparison is not evaluable.",
        ci,
        rules=[rule("PR-009", "review", [NR]), rule("PR-010", "pass")],
        codes=BASE | {NR},
        continuity="linked",
    )
    ci = property_review()
    del ci["predecessor"]["claims"]["debt_present"]
    vector(
        k,
        "adversarial_missing_declaration",
        "adversarial",
        "The predecessor omits the debt declaration: the comparison of debt_present is not evaluable, and the debt "
        "claims count as required in the run before (fail closed).",
        ci,
        rules=[rule("PR-010", "review", [NR])],
        codes=BASE | {NR},
        continuity="linked",
    )
    ci = property_review()
    prev = ci["predecessor"]["claims"]
    prev["debt_present"] = "no"
    for name in DEBT:
        prev.pop(name, None)
    vector(
        k,
        "adversarial_newly_required",
        "adversarial",
        "A debt declared for the first time: the debt claims were not required in the run before and are not "
        "compared; the change is the structural change of debt_present.",
        ci,
        rules=[rule("PR-010", "warn", [MCD])],
        codes=BASE | {MCD},
        continuity="linked",
    )
    ci = fund_nav_update()
    ci["predecessor"]["claims"] = {"share_class_id": "example-fund-a-class-x"}
    vector(
        k,
        "adversarial_fund_only_identity",
        "adversarial",
        "A NAV update whose predecessor carries only the share class: the 611 bps move of the NAV is not evaluable, "
        "so the result is a review, not a pass.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-010", "pass"), rule("FN-011", "review", [NR])],
        codes=BASE | {NR},
        continuity="linked",
    )
    ci = fund_nav_update()
    ci["predecessor"]["claims"]["nav_per_unit"] = "n/a"
    vector(
        k,
        "adversarial_fund_unreadable_nav",
        "adversarial",
        "The predecessor's NAV per unit is not a number: the NAV move is not evaluable.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-011", "review", [NR])],
        codes=BASE | {NR},
        continuity="linked",
    )
    ci = fund_nav_update()
    ci["predecessor"]["claims"]["nav_per_unit"] = "10.234500000001"
    vector(
        k,
        "boundary_fund_twelve_decimals",
        "boundary",
        "The predecessor's NAV per unit has 12 decimals, the most a decimal may have: it is read, and the move is far "
        "below the threshold.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-011", "pass")],
        codes=BASE,
        continuity="linked",
    )
    for name, value, what in (
        ("adversarial_fund_thirteen_decimals", "10.2345000000001", "13 decimals"),
        ("adversarial_fund_nineteen_digits", "0000000000000000010.2345", "19 integer digits"),
    ):
        ci = fund_nav_update()
        ci["predecessor"]["claims"]["nav_per_unit"] = value
        vector(
            k,
            name,
            "adversarial",
            "The predecessor's NAV per unit has %s: it is not a decimal string of section 10.1, so the NAV move is not "
            "evaluable, although the number is close to the current one." % what,
            ci,
            asset="fund_nav",
            rules=[rule("FN-011", "review", [NR])],
            codes=BASE | {NR},
            continuity="linked",
        )
    ci = fund_nav_update()
    del ci["predecessor"]["claims"]["units_outstanding"]
    vector(
        k,
        "adversarial_fund_material_and_unknown",
        "adversarial",
        "The NAV moved by 611 bps and the predecessor omits the units: the move is material and the units move is "
        "not evaluable; both are cited.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-011", "review", [MCD, NR])],
        codes=BASE | {MCD, NR},
        continuity="linked",
    )
    ci = fund_nav_update()
    ci["predecessor"]["claims"]["valuation_date"] = "2026-09-30"
    vector(
        k,
        "malformed_fund_two_dates",
        "malformed",
        "The predecessor states its valuation date as 2026-08-31 in the header and 2026-09-30 in its claims.",
        ci,
        asset="fund_nav",
        refusal="input_shape",
    )


UNIT_REGISTER = "documents/unit_register_2026_08.pdf"


def build_reconciliation():
    """FN-007: net assets against NAV per unit times units, within the written decimals (section 11.5)."""
    k = "reconciliation"
    vector(
        k,
        "pass",
        "pass",
        "9.6450 times 1000000.0000 is 9645000.00, the stated net assets.",
        fund_nav_initial(),
        asset="fund_nav",
        rules=[rule("FN-007", "pass")],
        levels={"nav_per_unit": "consistent", "units_outstanding": "consistent", "net_assets_total": "consistent"},
        codes=BASE,
    )
    ci = fund_nav_initial()
    set_claim(ci, "net_assets_total", "9645050.00")
    vector(
        k,
        "boundary",
        "boundary",
        "Net assets 50.00 above the product: within 1000000 times half a unit of the NAV plus half a cent.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-007", "pass")],
        levels={"units_outstanding": "consistent", "net_assets_total": "consistent"},
        codes=BASE,
    )
    ci = fund_nav_initial()
    set_claim(ci, "net_assets_total", "9645050.01")
    vector(
        k,
        "just_outside",
        "just_outside",
        "Net assets 50.01 above the product: outside the rounding of the stated decimals.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-007", "review", [NR])],
        levels={"nav_per_unit": "located", "units_outstanding": "located", "net_assets_total": "located"},
        codes=BASE | {NR},
    )
    ci = fund_nav_initial()
    ci["documents"][UNIT_REGISTER] = {"class": "unit_register_extract", "as_of": "2026-08-31"}
    ci["claims"]["units_outstanding"]["support"].append(
        {"document": UNIT_REGISTER, "locator": "p.1, total", "found": "1000000.0000"}
    )
    set_claim(ci, "net_assets_total", "9999999.00")
    vector(
        k,
        "adversarial_second_source",
        "adversarial",
        "The units agree in the statement and the unit register, but the net assets do not reconcile: the failed "
        "reconciliation keeps the units from consistent, although a second source agrees.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-006", "pass"), rule("FN-007", "review", [NR])],
        levels={"units_outstanding": "located", "net_assets_total": "located", "nav_per_unit": "located"},
        codes=BASE | {NR},
    )
    ci = fund_nav_initial()
    drop(ci, "net_assets_total")
    vector(
        k,
        "missing",
        "missing",
        "No net assets: missing, and the reconciliation, which needs them, is not applicable.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-001", "review", [MRI]), rule("FN-007", "not_applicable")],
        codes={MRI, REP, FOK},
    )
    ci = fund_nav_initial()
    set_claim(ci, "units_outstanding", "1,000,000.0000")
    vector(
        k,
        "malformed",
        "malformed",
        "Units written with thousands separators are not a decimal: the schema refuses the value.",
        ci,
        asset="fund_nav",
        refusal="input_value_type",
    )
    ci = fund_nav_initial()
    set_claim(ci, "units_outstanding", "-1000000.0000")
    set_claim(ci, "net_assets_total", "-9645000.00")
    vector(
        k,
        "malformed_negative_units",
        "malformed",
        "A negative count of units, with net assets that are its exact product with the NAV: the units are not "
        "negative, so the schema refuses the value before the reconciliation is reached.",
        ci,
        asset="fund_nav",
        refusal="input_value_type",
    )
    ci = fund_nav_initial()
    set_claim(ci, "units_outstanding", "0")
    set_claim(ci, "net_assets_total", "0.00")
    vector(
        k,
        "boundary_zero_units",
        "boundary",
        "No units in issue and no net assets: zero is not negative, and 9.6450 times 0 is 0.00.",
        ci,
        asset="fund_nav",
        rules=[rule("FN-007", "pass")],
        levels={"nav_per_unit": "consistent", "units_outstanding": "consistent", "net_assets_total": "consistent"},
        codes=BASE,
    )


def build_all() -> dict[Path, bytes]:
    VECTORS.clear()
    for f in (
        build_part_of_whole,
        build_occupancy,
        build_ltv,
        build_conditional,
        build_claim_conflict,
        build_dates,
        build_sets,
        build_regression,
        build_material,
        build_value_agreement,
        build_source_conflicts,
        build_predecessor_comparison,
        build_reconciliation,
        build_end_to_end,
        build_horizon,
    ):
        f()
    files: dict[Path, bytes] = {}
    for v in VECTORS:
        path = OUT / v["kind"] / (v["id"].split(".", 1)[1] + ".json")
        if path in files:
            raise SystemExit("duplicate vector " + v["id"])
        files[path] = (json.dumps(v, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return files


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    files = build_all()
    if args.check:
        bad = [str(p.relative_to(ROOT)) for p, data in files.items() if not p.is_file() or p.read_bytes() != data]
        extra = [str(p.relative_to(ROOT)) for p in OUT.rglob("*.json") if p not in files]
        for x in bad + extra:
            print("differs:", x)
        return 1 if bad or extra else 0
    for p, data in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    print("wrote %d vectors" % len(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())

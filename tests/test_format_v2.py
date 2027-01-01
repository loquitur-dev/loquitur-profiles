"""Tests of the second pack format (docs/design/01-profile-format.md): parameter sets and their bases, the new rule
kinds, conditions, date rules, the input schema, the retired labels and the rule vectors.

Run from the repository root:

    LOQUITUR_PROTOCOL=path/to/loquitur-protocol-checkout python -m pytest -q tests

The tests that validate inputs against a schema need `jsonschema`; they skip, and say so, without it. The tests change
only temporary copies of the repository.
"""

import copy
import datetime
import json
import re
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import profilecheck as pc  # noqa: E402
from test_profiles import CURRENT, copy_repo, load, rewrite_release  # noqa: E402

try:
    import jsonschema  # noqa: F401

    HAVE_JSONSCHEMA = True
except ImportError:  # pragma: no cover
    HAVE_JSONSCHEMA = False
needs_jsonschema = unittest.skipUnless(HAVE_JSONSCHEMA, "jsonschema is not installed")
ASSETS = ("fund_nav", "property")
VECTORS = sorted((ROOT / "tests" / "rule-vectors").glob("*/*.json"))


def pack_of(asset):
    return load(ROOT / "profiles" / asset / CURRENT[asset] / "policy-pack.json")


def errors_of(asset, pack):
    return pc.check_pack(pack, asset_type=asset, version=CURRENT[asset])


class ParameterSets(unittest.TestCase):
    def attack(self, asset, edit, expect):
        pack = pack_of(asset)
        edit(pack)
        errors = errors_of(asset, pack)
        self.assertTrue(any(expect in e for e in errors), "%r not in %r" % (expect, errors))

    def test_the_released_packs_pass(self):
        for asset in ASSETS:
            self.assertEqual(errors_of(asset, pack_of(asset)), [])

    def test_attacks_on_the_sets(self):
        def first_set(p):
            return p["parameter_sets"][0]

        def first_unkeyed(p):
            return next(n for n, d in p["parameters"].items() if d["keyed_by"] is None)

        def first_keyed(p):
            return next((n for n, d in p["parameters"].items() if d["keyed_by"] is not None), None)

        cases = {
            "a parameter missing from a set": (
                lambda p: first_set(p)["values"].pop(first_unkeyed(p)),
                "exactly the parameters",
            ),
            "a parameter added to a set": (
                lambda p: first_set(p)["values"].__setitem__(
                    "extra_days", {"value": 1, "basis": {"kind": "example_without_source"}}
                ),
                "exactly the parameters",
            ),
            "a parameter without a declaration": (
                lambda p: p["parameters"].__setitem__("extra_days", {"unit": "days", "keyed_by": None, "meaning": "x"}),
                "exactly the parameters",
            ),
            "a unit outside the list": (
                lambda p: p["parameters"][first_unkeyed(p)].__setitem__("unit", "percent"),
                "unit",
            ),
            "a suffix that disagrees": (lambda p: p["parameters"][first_unkeyed(p)].__setitem__("unit", "bps"), "unit"),
            "keyed by a claim that is not an enum": (
                lambda p: p["parameters"][first_unkeyed(p)].__setitem__("keyed_by", p["roles"]["date_claim"]),
                "keyed_by",
            ),
            "a value with a fraction member": (
                lambda p: first_set(p)["values"][first_unkeyed(p)].__setitem__("unit", "x"),
                "{value, basis}",
            ),
            "an unknown basis": (
                lambda p: first_set(p)["values"][first_unkeyed(p)].__setitem__("basis", {"kind": "guess"}),
                "basis is malformed",
            ),
            "a sourced number without a source": (
                lambda p: first_set(p)["values"][first_unkeyed(p)].__setitem__(
                    "basis", {"kind": "sourced", "sources": []}
                ),
                "unknown source",
            ),
            "a sourced number citing an unknown source": (
                lambda p: first_set(p)["values"][first_unkeyed(p)].__setitem__(
                    "basis", {"kind": "sourced", "sources": ["nowhere"]}
                ),
                "unknown source",
            ),
            "an example with a source": (
                lambda p: first_set(p)["values"][first_unkeyed(p)].__setitem__(
                    "basis", {"kind": "example_without_source", "sources": [p["sources"][0]["id"]]}
                ),
                "basis is malformed",
            ),
            "a derivation of itself": (
                lambda p: first_set(p)["values"][first_unkeyed(p)].__setitem__(
                    "basis", {"kind": "derived", "from_parameters": [first_unkeyed(p)], "rule": "x"}
                ),
                "from_parameters",
            ),
            "an analogy without a note": (
                lambda p: first_set(p)["values"][first_unkeyed(p)].__setitem__(
                    "basis", {"kind": "analogy", "sources": [p["sources"][0]["id"]]}
                ),
                "basis is malformed",
            ),
            "a set id with upper case": (lambda p: first_set(p).__setitem__("id", "Quarterly"), "grammar"),
            "two sets with one id": (lambda p: p["parameter_sets"].append(copy.deepcopy(first_set(p))), "share an id"),
            "no set": (lambda p: p.__setitem__("parameter_sets", []), "no parameter set"),
            "a source never cited": (
                lambda p: p["sources"].append(dict(p["sources"][0], id="unused_source")),
                "cited by no number",
            ),
            "a source over http": (lambda p: p["sources"][0].__setitem__("url", "http://example.com"), "https"),
            "a source of an unknown nature": (lambda p: p["sources"][0].__setitem__("nature", "blog"), "nature"),
            "a name that reads as a limit": (
                lambda p: (
                    p["parameters"].__setitem__("max_ltv_bps", {"unit": "bps", "keyed_by": None, "meaning": "x"}),
                    [
                        s["values"].__setitem__(
                            "max_ltv_bps", {"value": 1, "basis": {"kind": "example_without_source"}}
                        )
                        for s in p["parameter_sets"]
                    ],
                ),
                "limit on a value",
            ),
            "a horizon in bps": (
                lambda p: p["verdict_horizon"].__setitem__(
                    "parameter", next(n for n, d in p["parameters"].items() if d["unit"] == "bps")
                ),
                "verdict_horizon",
            ),
            "an integer outside the sets": (lambda p: p["rules"][0].__setitem__("threshold", 5), "other members"),
            "an integer in a source": (lambda p: p["sources"][0].__setitem__("confirmed", 1), "integer outside"),
        }
        for asset in ASSETS:
            for name, (edit, expect) in cases.items():
                with self.subTest(asset=asset, attack=name):
                    self.attack(asset, edit, expect)
            keyed = first_keyed(pack_of(asset))
            if keyed:
                with self.subTest(asset=asset, attack="a key missing"):
                    self.attack(
                        asset,
                        lambda p: p["parameter_sets"][0]["values"][keyed]["by_key"].pop("daily"),
                        "keyed by every value",
                    )

    def test_a_sourced_number_needs_a_source_read_in_the_primary_text(self):
        pack = pack_of("property")
        unconfirmed = [s["id"] for s in pack["sources"] if not s["confirmed"]]
        self.assertTrue(unconfirmed, "the property pack cites an unconfirmed source")
        pack["parameter_sets"][0]["values"]["valuation_report_fresh_days"]["basis"] = {
            "kind": "sourced",
            "sources": unconfirmed,
        }
        self.assertTrue(any("primary text" in e for e in errors_of("property", pack)))

    def test_a_set_of_examples_says_so(self):
        pack = pack_of("property")
        for s in pack["parameter_sets"]:
            for entry in s["values"].values():
                entry["basis"] = {"kind": "example_without_source"}
        pack["sources"] = []
        errors = errors_of("property", pack)
        self.assertTrue(any("only examples" in e for e in errors), errors)
        for s in pack["parameter_sets"]:
            s["title"] += " (example)"
        self.assertFalse(any("only examples" in e for e in errors_of("property", pack)))

    def test_the_bases_the_proposal_states(self):
        pack = pack_of("property")
        quarterly = {s["id"]: s for s in pack["parameter_sets"]}["quarterly_reporting"]["values"]
        kinds = {n: v["basis"]["kind"] for n, v in quarterly.items()}
        self.assertEqual(kinds["valuation_report_fresh_days"], "derived")
        self.assertEqual(kinds["rent_roll_window_days"], "sourced")
        self.assertEqual(kinds["rent_roll_fresh_days"], "derived")
        self.assertEqual(kinds["debt_statement_fresh_days"], "derived")
        self.assertEqual(kinds["verdict_horizon_days"], "derived")
        # The only sourced number of the packs is the rent roll window; the cadence bands of the other sets measure
        # a cadence the sources state for another quantity, and say so.
        for s in pack["parameter_sets"]:
            values = s["values"]
            self.assertEqual(
                [n for n, v in values.items() if v["basis"]["kind"] == "sourced"], ["rent_roll_window_days"], s["id"]
            )
            if s["id"] != "quarterly_reporting":
                for n in ("rent_roll_fresh_days", "debt_statement_fresh_days"):
                    self.assertEqual(values[n]["basis"]["kind"], "analogy", (s["id"], n))
        for n in (
            "valuation_report_stale_days",
            "title_extract_fresh_days",
            "rent_roll_stale_days",
            "value_move_bps",
            "occupancy_move_points",
            "ltv_move_points",
            "gap_after_days",
        ):
            self.assertEqual(kinds[n], "example_without_source", n)
        fresh = {s["id"]: s["values"]["rent_roll_fresh_days"]["value"] for s in pack["parameter_sets"]}
        self.assertEqual(
            fresh,
            {"monthly_reporting": 31, "quarterly_reporting": 92, "semiannual_reporting": 184, "annual_reporting": 366},
        )
        fund = pack_of("fund_nav")
        nav = {
            s["id"]: (s["values"]["nav_move_bps"]["value"], s["values"]["nav_move_bps"]["basis"]["kind"])
            for s in fund["parameter_sets"]
        }
        self.assertEqual(
            nav, {"money_market": (20, "analogy"), "bond_mixed": (50, "analogy"), "equity_other": (100, "analogy")}
        )


class RulesAndConditions(unittest.TestCase):
    def attack(self, asset, edit, expect):
        pack = pack_of(asset)
        edit(pack)
        errors = errors_of(asset, pack)
        self.assertTrue(any(expect in e for e in errors), "%r not in %r" % (expect, errors))

    @staticmethod
    def rule(p, rid):
        return [r for r in p["rules"] if r["id"] == rid][0]

    @staticmethod
    def claim(p, cid):
        return [c for c in p["claims"] if c["id"] == cid][0]

    def test_attacks_on_the_new_kinds(self):
        r, c = self.rule, self.claim
        cases = {
            "a ratio scale of 100": (lambda p: r(p, "PR-012").__setitem__("scale", 100), "scale"),
            "a ratio without currency_mismatch": (
                lambda p: r(p, "PR-013")["cites"].pop("currency_mismatch"),
                "currency_mismatch",
            ),
            "a ratio with currency_mismatch and no currency": (
                lambda p: r(p, "PR-012")["cites"].__setitem__("currency_mismatch", ["NEEDS_REVIEW"]),
                "currency_mismatch",
            ),
            "a case missing": (lambda p: r(p, "PR-012")["cases"].pop("erv"), "one case per value"),
            "a case on a text claim": (
                lambda p: r(p, "PR-012")["cases"]["area"].__setitem__(
                    "numerator", {"claim": "property_ref", "precision": "exact"}
                ),
                "numeric claim",
            ),
            "an unknown precision": (
                lambda p: r(p, "PR-011")["constraints"][0]["part"].__setitem__("precision", "rounded"),
                "precision",
            ),
            "a constraint with a third member": (
                lambda p: r(p, "PR-011")["constraints"][0].__setitem__("note", "x"),
                "constraint",
            ),
            "a single currency": (
                lambda p: r(p, "PR-013").__setitem__("same_currency", ["debt_currency"]),
                "same_currency",
            ),
            "a conflict on a value outside the enum": (
                lambda p: r(p, "PR-015")["combinations"][0][0].__setitem__("equals", "maybe"),
                "outside an enum",
            ),
            "a conflict of one claim": (lambda p: r(p, "PR-015")["combinations"][0].pop(), "fewer than two"),
            "an exclusion of a claim required always": (
                lambda p: c(p, "outstanding_debt").pop("required_when"),
                "required only under the condition",
            ),
            "an exclusion with not_in": (
                lambda p: r(p, "PR-014").__setitem__("condition", {"claim": "debt_present", "not_in": ["no"]}),
                "condition",
            ),
            "a date coherence on a text claim": (
                lambda p: r(p, "PR-002").__setitem__("date_claims", ["property_ref"]),
                "date_claims",
            ),
            "a gap parameter in bps": (
                lambda p: r(p, "PR-009").__setitem__("gap_parameter", "value_move_bps"),
                "gap_parameter",
            ),
            "a rule kind outside the fifteen": (
                lambda p: r(p, "PR-015").__setitem__("kind", "expression"),
                "unknown kind",
            ),
            "an outcome outside the kind": (
                lambda p: r(p, "PR-011")["cites"].__setitem__("mismatch", ["NEEDS_REVIEW"]),
                "outcomes",
            ),
            "a condition on a text claim": (
                lambda p: c(p, "debt_currency").__setitem__("required_when", [{"claim": "property_ref", "in": ["x"]}]),
                "not an enum",
            ),
            "a condition with both lists": (
                lambda p: c(p, "debt_currency").__setitem__(
                    "required_when", [{"claim": "debt_present", "in": ["yes"], "not_in": ["no"]}]
                ),
                "exactly a claim",
            ),
            "a condition on itself": (
                lambda p: c(p, "debt_present").__setitem__("required_when", [{"claim": "debt_present", "in": ["yes"]}]),
                "its own claim",
            ),
            "a condition that does not carry its claim's": (
                lambda p: c(p, "let_area").__setitem__("required_when", [{"claim": "occupancy_basis", "in": ["area"]}]),
                "lacks a condition",
            ),
            "a condition value outside the claim": (
                lambda p: c(p, "debt_currency").__setitem__(
                    "required_when", [{"claim": "debt_present", "in": ["perhaps"]}]
                ),
                "outside the claim",
            ),
            "a date rule on a text claim": (
                lambda p: p["document_classes"][0]["date_rules"][0].__setitem__("claim", "property_ref"),
                "not a date",
            ),
            "a window in bps": (
                lambda p: [x for x in p["document_classes"] if x["id"] == "rent_roll"][0]["date_rules"][2].__setitem__(
                    "parameter", "value_move_bps"
                ),
                "not in days",
            ),
            "a date rule with an extra member": (
                lambda p: p["document_classes"][0]["date_rules"][0].__setitem__("days", "x"),
                "wrong members",
            ),
            "a freshness pair keyed apart": (
                lambda p: p["parameters"]["rent_roll_fresh_days"].__setitem__("keyed_by", "occupancy_basis"),
                "keyed",
            ),
            "a last lineage date that is conditional": (
                lambda p: p["roles"].__setitem__("lineage_date_claims", ["reporting_date"]),
                "every run",
            ),
            "a lineage date the predecessor lacks": (
                lambda p: p["input_contract"]["predecessor_members"].remove("reporting_date"),
                "predecessor_members",
            ),
            "a move in points of a value": (
                lambda p: p["material_change"]["moves"][0].__setitem__("measure", "difference"),
                "difference is in points",
            ),
            "a move of the predecessor in points": (
                lambda p: p["material_change"]["moves"][1].__setitem__("measure", "bps_of_predecessor"),
                "in bps",
            ),
            "a class with both lists and no condition": (
                lambda p: p["document_classes"][0].__setitem__(
                    "recommended_in", list(p["document_classes"][0]["required_in"])
                ),
                "both required and recommended",
            ),
            "a jurisdiction outside the grammar": (
                lambda p: p["input_contract"]["cadastral_jurisdictions"]["rows"][0].__setitem__(
                    "jurisdiction", "Spain"
                ),
                "row is malformed",
            ),
            "a jurisdiction pattern with a digit class": (
                lambda p: p["input_contract"]["cadastral_jurisdictions"]["rows"][0].__setitem__(
                    "local_pattern", "\\d{20}"
                ),
                "cadastral ES",
            ),
            "a jurisdiction twice": (
                lambda p: p["input_contract"]["cadastral_jurisdictions"]["rows"].append(
                    dict(p["input_contract"]["cadastral_jurisdictions"]["rows"][0])
                ),
                "two rows",
            ),
            "a member of format v1": (lambda p: p.__setitem__("date_rule", "none"), "not of the format"),
            "value types of another form": (
                lambda p: p["value_types"]["decimal"].__setitem__("pattern", "^-?\\d+$"),
                "value_types",
            ),
        }
        for name, (edit, expect) in cases.items():
            with self.subTest(attack=name):
                self.attack("property", edit, expect)

    def test_the_fund_nav_class_condition_fails_closed_in_the_pack(self):
        cls = [c for c in pack_of("fund_nav")["document_classes"] if c["id"] == "independent_valuation_report"][0]
        self.assertEqual((cls["required_in"], cls["recommended_in"]), (["fund_nav_initial", "fund_nav_update"],) * 2)
        self.assertEqual(
            cls["required_when"],
            [{"claim": "valuation_method_basis", "in": ["mark_to_model", "third_party_valuation"]}],
        )

    def test_the_evidence_model_names_every_id(self):
        for asset in ASSETS:
            with tempfile.TemporaryDirectory() as d:
                root = copy_repo(Path(d), (asset,))
                pdir = root / "profiles" / asset
                model = (pdir / CURRENT[asset] / "evidence-model.md").read_bytes()
                name = "`%s`" % pack_of(asset)["parameter_sets"][0]["id"]
                rewrite_release(pdir, CURRENT[asset], model=model.replace(name.encode(), b"`renamed_set`"))
                self.assertTrue(any("does not name" in e for e in pc.check_release(pdir, CURRENT[asset])))


class InputSchema(unittest.TestCase):
    def test_the_committed_schema_is_the_one_the_pack_gives(self):
        for asset in ASSETS:
            pack = pack_of(asset)
            schema = load(ROOT / "profiles" / asset / CURRENT[asset] / "input.schema.json")
            self.assertEqual(schema, pc.build_input_schema(pack))
            self.assertEqual(pack["input_contract"]["input_schema_sha256"], pc.sha(pc.jcs(schema)))
            self.assertEqual(pc.schema_subset_errors(schema), [])

    @needs_jsonschema
    def test_a_count_of_units_is_not_negative_and_may_be_zero(self):
        schema = load(ROOT / "profiles" / "fund_nav" / CURRENT["fund_nav"] / "input.schema.json")
        base = load(ROOT / "tests" / "rule-vectors" / "reconciliation" / "pass.json")["canonical_input"]

        def refusal(**values):
            inp = copy.deepcopy(base)
            for claim, value in values.items():
                inp["claims"][claim]["value"] = value
                for entry in inp["claims"][claim]["support"]:
                    entry["found"] = value
            return pc.schema_refusal(schema, inp)

        self.assertIsNone(refusal())
        self.assertIsNone(refusal(units_outstanding="0", net_assets_total="0.00"))
        self.assertEqual(refusal(units_outstanding="-1000000.0000"), "input_value_type")
        self.assertEqual(refusal(units_outstanding="-0"), "input_value_type")
        # the NAV per unit and the net assets keep their signed form
        self.assertIsNone(refusal(nav_per_unit="-9.6450", net_assets_total="-9645000.00"))

    def test_an_altered_schema_is_refused_even_with_its_digest_recomputed(self):
        for asset in ASSETS:
            with tempfile.TemporaryDirectory() as d:
                root = copy_repo(Path(d), (asset,))
                pdir = root / "profiles" / asset
                path = pdir / CURRENT[asset] / "input.schema.json"
                schema = load(path)
                schema["properties"]["claims"]["additionalProperties"] = {"type": "object"}
                path.write_text(json.dumps(schema), encoding="utf-8", newline="\n")
                pack = load(pdir / CURRENT[asset] / "policy-pack.json")
                pack["input_contract"]["input_schema_sha256"] = pc.sha(pc.jcs(schema))
                rewrite_release(pdir, CURRENT[asset], pack=pack)
                errors = pc.check_release(pdir, CURRENT[asset])
                self.assertTrue(
                    any("not the schema the pack gives" in e or "additionalProperties" in e for e in errors), errors
                )

    def test_the_subset_refuses_each_forbidden_form(self):
        base = load(ROOT / "profiles" / "property" / CURRENT["property"] / "input.schema.json")
        edits = {
            "format": lambda s: s["properties"]["evaluation_clock"].__setitem__("format", "date-time"),
            "$ref": lambda s: s["properties"].__setitem__("x", {"$ref": "https://example.com/s.json"}),
            "if": lambda s: s.__setitem__("if", {}),
            "unevaluatedProperties": lambda s: s.__setitem__("unevaluatedProperties", False),
            "a list of types": lambda s: s["properties"]["workflow"].__setitem__("type", ["string", "null"]),
            "a digit class": lambda s: s["properties"]["evaluation_clock"].__setitem__("pattern", "^\\d{4}$"),
            "an unanchored pattern": lambda s: s["properties"]["evaluation_clock"].__setitem__("pattern", "[0-9]{4}"),
            "a lookahead": lambda s: s["properties"]["evaluation_clock"].__setitem__("pattern", "^(?=x)[0-9]$"),
            "a dot": lambda s: s["properties"]["evaluation_clock"].__setitem__("pattern", "^.+$"),
            "an open additionalProperties": lambda s: s.__setitem__("additionalProperties", True),
            "oneOf elsewhere": lambda s: s["properties"].__setitem__(
                "workflow", {"oneOf": [{"type": "string"}, {"type": "integer"}]}
            ),
            "minimum": lambda s: s["properties"]["predecessor"]["oneOf"][1]["properties"]["snapshot_seq"].__setitem__(
                "minimum", 1
            ),
        }
        for name, edit in edits.items():
            with self.subTest(name):
                s = copy.deepcopy(base)
                edit(s)
                self.assertTrue(pc.schema_subset_errors(s))

    @needs_jsonschema
    def test_a_pattern_matches_the_whole_string(self):
        schema = load(ROOT / "profiles" / "property" / CURRENT["property"] / "input.schema.json")
        ci = json.loads(
            (ROOT / "tests" / "rule-vectors" / "end_to_end" / "property_pre_listing.json").read_text(encoding="utf-8")
        )["canonical_input"]
        self.assertIsNone(pc.schema_refusal(schema, ci))
        for bad in ("7500\n", "７５００", " 7500", "07500"):
            ci2 = copy.deepcopy(ci)
            ci2["claims"]["occupancy_bps"]["value"] = bad
            with self.subTest(repr(bad)):
                self.assertEqual(pc.schema_refusal(schema, ci2), "input_value_type")

    @needs_jsonschema
    def test_the_refusal_codes_of_the_schema(self):
        schema = load(ROOT / "profiles" / "property" / CURRENT["property"] / "input.schema.json")
        ci = json.loads(
            (ROOT / "tests" / "rule-vectors" / "end_to_end" / "property_pre_listing.json").read_text(encoding="utf-8")
        )["canonical_input"]
        cases = {
            "unknown set": (lambda o: o.__setitem__("parameter_set", "weekly_reporting"), "parameter_set_unknown"),
            "set not a string": (lambda o: o.__setitem__("parameter_set", ["quarterly_reporting"]), "input_shape"),
            "unknown class": (
                lambda o: o["documents"]["documents/rent_roll.pdf"].__setitem__("class", "occupancy_report"),
                "document_class_unknown",
            ),
            "class not a string": (
                lambda o: o["documents"]["documents/rent_roll.pdf"].__setitem__("class", 7),
                "input_shape",
            ),
            "unknown claim": (
                lambda o: o["claims"].__setitem__("rent_total", {"value": "1", "support": []}),
                "input_shape",
            ),
            "claim value a number": (lambda o: o["claims"]["let_area"].__setitem__("value", 750), "input_value_type"),
            "jurisdiction without a row": (
                lambda o: o.__setitem__("subject", {"scheme": "cadastral_ref", "id": "FR:920620000A0111"}),
                "input_shape",
            ),
            "a valid Spanish reference": (
                lambda o: o.__setitem__("subject", {"scheme": "cadastral_ref", "id": "ES:9872023VH5797S0001WX"}),
                None,
            ),
            "a valid Italian reference": (
                lambda o: o.__setitem__("subject", {"scheme": "cadastral_ref", "id": "IT:A058//12/345#6"}),
                None,
            ),
            "an Italian parcel with a leading zero": (
                lambda o: o.__setitem__("subject", {"scheme": "cadastral_ref", "id": "IT:A058//12/0345"}),
                "input_shape",
            ),
            "an Italian reference in lower case": (
                lambda o: o.__setitem__("subject", {"scheme": "cadastral_ref", "id": "IT:a058//12/345"}),
                "input_shape",
            ),
            "too many documents": (
                lambda o: o["documents"].update(
                    {
                        "documents/x%d.pdf" % i: {"class": "insurance_schedule", "as_of": "2026-01-01"}
                        for i in range(300)
                    }
                ),
                "input_shape",
            ),
            "support too long": (
                lambda o: o["claims"]["let_area"]["support"].extend([o["claims"]["let_area"]["support"][0]] * 20),
                "input_shape",
            ),
            "predecessor in pre-listing passes the schema": (
                lambda o: o.__setitem__(
                    "predecessor",
                    {
                        "bundle_id": "b",
                        "snapshot_seq": 1,
                        "valuation_date": "2026-01-01",
                        "reporting_date": None,
                        "parameter_set": "quarterly_reporting",
                        "manifest_sha256": "sha256:" + "1" * 64,
                        "claims": {},
                    },
                ),
                None,
            ),
        }
        for name, (edit, want) in cases.items():
            with self.subTest(name):
                o = copy.deepcopy(ci)
                edit(o)
                self.assertEqual(pc.schema_refusal(schema, o), want)


class Labels(unittest.TestCase):
    def test_precedence(self):
        order = ["1.0.0-preview.1", "1.0.0-preview.2", "1.0.0-preview.10", "1.0.0", "1.0.1", "1.1.0-preview.1", "2.0.0"]
        self.assertEqual(sorted(reversed(order), key=pc.version_key), order)

    def test_only_preview_labels(self):
        for good in ("1.0.0", "1.0.0-preview.1", "2.3.4-preview.12"):
            self.assertEqual(pc.version_errors(good), [], good)
        for bad in (
            "0.2.0",
            "1.0.0-preview.0",
            "1.0.0-draft.1",
            "1.0.0-rc.1",
            "1.0.0-preview",
            "1.0.0-preview.01",
            "01.0.0",
            "1.0",
            "1.0.0+build",
        ):
            self.assertTrue(pc.version_errors(bad), bad)

    def test_a_preview_receipt_cites_major_one(self):
        for asset in ASSETS:
            self.assertEqual(pc.major_of(pack_of(asset)["version"]), 1)


class Retired(unittest.TestCase):
    def test_the_drafts_are_retired_with_their_digests(self):
        retired = pc.load_retired(ROOT)
        self.assertEqual(
            {(x["policy_id"], x["label"]) for x in retired},
            {
                ("loquitur.policy.fund_nav", "1.0.0"),
                ("loquitur.policy.property", "1.0.0"),
                ("loquitur.policy.fund_nav", "1.0.0-preview.1"),
                ("loquitur.policy.property", "1.0.0-preview.1"),
                ("loquitur.policy.fund_nav", "1.0.0-preview.2"),
            },
        )
        digests = {x["policy_pack_sha256"] for x in retired}
        self.assertIn("sha256:5a110dbb53e39dfb30b3d01f078cd8ca03b06d78112ffd0eac1774c9c7204f41", digests)
        self.assertIn("sha256:6ef99e56aaa35476a5ca3a495c635276751fca17cc3e98fa43a4c739fdce222e", digests)
        self.assertIn("sha256:09c4da5e4c685ca1bc3f8b12205acd178aeabbc999269c8feefe3c24f1870c00", digests)
        self.assertIn("sha256:3884fb9b7f60166b3a94674dbcb85aea8a2926d01ddcd4e72baa7b1b65501d96", digests)
        # fund_nav 1.0.0-preview.2, retired when units_outstanding became not negative
        self.assertIn("sha256:84a9c619cf75cd57e2ef08cbb10415fa14b4942bfe4c783e3dc981a5bd81b20e", digests)

    def test_a_release_with_a_retired_digest_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = copy_repo(Path(d), ("property",))
            pdir = root / "profiles" / "property"
            index = load(pdir / "index.json")
            doc = load(root / "profiles" / "retired.json")
            doc["retired"][0]["policy_pack_sha256"] = index["releases"][-1]["policy_pack_sha256"]
            (root / "profiles" / "retired.json").write_text(json.dumps(doc), encoding="utf-8")
            self.assertTrue(any("retired digest" in e for e in pc.check_profile(pdir)))

    def test_a_release_with_a_retired_preview_label_is_refused_under_any_digest(self):
        for policy_id, label, refused in (
            ("loquitur.policy.property", CURRENT["property"], True),
            ("loquitur.policy.fund_nav", CURRENT["property"], False),  # a label is retired for one profile
        ):
            with self.subTest(policy_id), tempfile.TemporaryDirectory() as d:
                root = copy_repo(Path(d), ("property",))
                doc = load(root / "profiles" / "retired.json")
                doc["retired"].append(
                    {
                        "policy_id": policy_id,
                        "label": label,
                        "policy_pack_sha256": "sha256:" + "0" * 64,
                        "evidence_model_sha256": "sha256:" + "1" * 64,
                        "reason": "test",
                    }
                )
                (root / "profiles" / "retired.json").write_text(json.dumps(doc), encoding="utf-8")
                errors = pc.check_profile(root / "profiles" / "property")
                self.assertEqual(any("retired label" in e for e in errors), refused, errors)
        self.assertNotIn(("loquitur.policy.property", "1.0.0"), pc.retired_labels(ROOT))

    def test_a_malformed_retired_list_fails_closed(self):
        for bad in (
            b"",
            b"{",
            b'{"schema_version": "loquitur.profile_retired.v1", "note": "x", "retired": [{}]}',
            b'{"schema_version": "x", "note": "x", "retired": []}',
        ):
            with self.subTest(bad), tempfile.TemporaryDirectory() as d:
                root = copy_repo(Path(d), ("property",))
                (root / "profiles" / "retired.json").write_bytes(bad)
                self.assertTrue(pc.check_profile(root / "profiles" / "property"))
                self.assertTrue(pc.check_repo(root, None))


class AgainstTheBaseWithRetiredLabels(unittest.TestCase):
    """A release of the base may leave the lock only into the retired list, with its digests."""

    def git(self, root, *args):
        subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.com",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            check=True,
            capture_output=True,
        )

    def base_with_a_release(self, d: Path):
        root = copy_repo(d)
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        self.git(root, "add", "-A")
        self.git(root, "commit", "-q", "-m", "base")
        return root, subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()

    def test_removing_a_release_needs_a_retired_entry(self):
        with tempfile.TemporaryDirectory() as d:
            root, base = self.base_with_a_release(Path(d))
            lock = load(root / "tests" / "digests.lock.json")
            gone = lock["fund_nav"].pop(CURRENT["fund_nav"])
            (root / "tests" / "digests.lock.json").write_text(json.dumps(lock), encoding="utf-8")
            errors = pc.check_against_base(root, base)
            self.assertTrue(any("is not retired" in e for e in errors), errors)
            doc = load(root / "profiles" / "retired.json")
            doc["retired"].append(
                {
                    "policy_id": "loquitur.policy.fund_nav",
                    "label": CURRENT["fund_nav"],
                    "evidence_model_sha256": gone["digests"][0],
                    "policy_pack_sha256": gone["digests"][1],
                    "reason": "A test.",
                }
            )
            (root / "profiles" / "retired.json").write_text(json.dumps(doc), encoding="utf-8")
            self.assertFalse(any("is not retired" in e for e in pc.check_against_base(root, base)))

    def test_a_retired_entry_never_disappears(self):
        with tempfile.TemporaryDirectory() as d:
            root, base = self.base_with_a_release(Path(d))
            doc = load(root / "profiles" / "retired.json")
            doc["retired"].pop()
            (root / "profiles" / "retired.json").write_text(json.dumps(doc), encoding="utf-8")
            self.assertTrue(any("is gone or changed" in e for e in pc.check_against_base(root, base)))


# ------------------------------------------------------------------ the rule vectors


def half(text, precision):
    if precision == "exact":
        return Fraction(0)
    p = len(text.split(".")[1]) if "." in text else 0
    return Fraction(1, 2 * 10**p)


def rational_ratio(n, d, r, pn, pd):
    """The ratio rule with exact rationals and intervals: an implementation apart from the integers of the format."""
    hn, hd, hr = half(n, pn), half(d, pd), half(r, "as_written")
    if Fraction(d) - hd <= 0:
        return "review"
    lo = 10000 * (Fraction(n) - hn) / (Fraction(d) + hd)
    hi = 10000 * (Fraction(n) + hn) / (Fraction(d) - hd)
    return "pass" if Fraction(r) - hr <= hi and Fraction(r) + hr >= lo else "review"


def reader_horizon(issued, effective, days, clock):
    """The verdict horizon of section 14, as a reader computes it."""
    form = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
    for x in (issued, clock) + ((effective,) if effective is not None else ()):
        if not form.fullmatch(x):
            return {"refusal": "instant_malformed"}
    base = min(datetime.date.fromisoformat(x[:10]) for x in (issued, effective) if x is not None)
    stale_on = base + datetime.timedelta(days=days)
    state = "current" if datetime.date.fromisoformat(clock[:10]) <= stale_on else "stale"
    return {"refusal": None, "base": base.isoformat(), "stale_on": stale_on.isoformat(), "state": state}


class RuleVectors(unittest.TestCase):
    def test_the_corpus_is_what_the_generator_writes(self):
        out = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "make_rule_vectors.py"), "--check"], capture_output=True, text=True
        )
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_profilecheck_accepts_the_vectors(self):
        self.assertEqual(pc.check_vectors(ROOT, validate=HAVE_JSONSCHEMA), [])

    def test_the_arithmetic_outcomes_follow_from_exact_rationals(self):
        checked = 0
        for path in VECTORS:
            v = load(path)
            if (
                v["vector_format"] != "loquitur.profile_rule_vector.v1"
                or v["expected"]["refusal"] is not None
                or not v["profile"]["policy_id"].endswith("property")
            ):
                continue
            c = {k: x["value"] for k, x in v["canonical_input"]["claims"].items()}
            exp = {r["rule_id"]: r["result"] for r in v["expected"]["rules"]}
            if "PR-012" in exp:
                basis = c.get("occupancy_basis")
                if basis == "area" and {"occupancy_bps", "let_area", "lettable_area"} <= set(c):
                    got = rational_ratio(
                        c["let_area"], c["lettable_area"], c["occupancy_bps"], "as_written", "as_written"
                    )
                elif basis == "units" and {"occupancy_bps", "units_let", "units_total"} <= set(c):
                    got = rational_ratio(c["units_let"], c["units_total"], c["occupancy_bps"], "exact", "exact")
                else:
                    got = "not_applicable"
                self.assertEqual(got, exp["PR-012"], path.name)
                checked += 1
            if "PR-013" in exp:
                if c.get("ltv_basis") != "gross_secured" or not {
                    "ltv_bps",
                    "outstanding_debt",
                    "appraised_value",
                } <= set(c):
                    got = "not_applicable"
                elif c["debt_currency"] != c["reporting_currency"]:
                    got = "review"
                else:
                    got = rational_ratio(
                        c["outstanding_debt"], c["appraised_value"], c["ltv_bps"], "as_written", "as_written"
                    )
                self.assertEqual(got, exp["PR-013"], path.name)
                checked += 1
            if "PR-011" in exp:
                res = [
                    Fraction(c[p]) - half(c[p], pr) <= Fraction(c[w]) + half(c[w], pr)
                    for p, w, pr in (("let_area", "lettable_area", "as_written"), ("units_let", "units_total", "exact"))
                    if p in c and w in c
                ]
                got = "not_applicable" if not res else ("pass" if all(res) else "review")
                self.assertEqual(got, exp["PR-011"], path.name)
                checked += 1
        self.assertGreaterEqual(checked, 40)

    def test_the_worked_examples_of_the_format(self):
        # docs/design/01-profile-format.md section 11.8
        self.assertEqual(rational_ratio("750.00", "1000.00", "7500", "as_written", "as_written"), "pass")
        for r in ("7499", "7505"):
            self.assertEqual(rational_ratio("750.00", "1000.00", r, "as_written", "as_written"), "review")
        self.assertEqual(rational_ratio("1", "3", "3333", "exact", "exact"), "pass")
        self.assertEqual(rational_ratio("1", "3", "3334", "exact", "exact"), "review")
        self.assertEqual(rational_ratio("0", "0", "0", "as_written", "as_written"), "review")
        for debt, ltv, want in (
            ("650000.00", "6500", "pass"),
            ("650050.00", "6500", "pass"),
            ("650050.00", "6501", "pass"),
            ("650060.00", "6500", "review"),
            ("650060.00", "6501", "pass"),
            ("1200000.00", "12000", "pass"),
        ):
            self.assertEqual(rational_ratio(debt, "1000000.00", ltv, "as_written", "as_written"), want, (debt, ltv))
        self.assertEqual(rational_ratio("650000", "1000000", "6500", "as_written", "as_written"), "pass")

    def test_the_horizon_vectors_follow_from_the_reader_rule(self):
        n = 0
        for path in VECTORS:
            v = load(path)
            if v["vector_format"] != "loquitur.verdict_horizon_vector.v1":
                continue
            i = v["input"]
            self.assertEqual(
                reader_horizon(i["issued_at"], i["effective_at"], i["horizon_days"], i["clock"]),
                v["expected"],
                path.name,
            )
            n += 1
        self.assertGreaterEqual(n, 8)

    def test_a_vector_with_a_wrong_expectation_is_caught_by_the_schema_check(self):
        if not HAVE_JSONSCHEMA:
            self.skipTest("jsonschema is not installed")
        with tempfile.TemporaryDirectory() as d:
            root = copy_repo(Path(d))
            path = root / "tests" / "rule-vectors" / "part_of_whole" / "malformed_negative.json"
            v = load(path)
            v["expected"] = {"refusal": "input_shape"}
            path.write_text(json.dumps(v, indent=2) + "\n", encoding="utf-8")
            self.assertTrue(any("malformed_negative" in e for e in pc.check_vectors(root, validate=True)))

    def test_coverage_of_the_categories_is_checked(self):
        with tempfile.TemporaryDirectory() as d:
            root = copy_repo(Path(d))
            for p in (root / "tests" / "rule-vectors" / "claim_conflict").glob("malformed*.json"):
                p.unlink()
            self.assertTrue(any("lack the categories" in e for e in pc.check_vectors(root, validate=False)))


if __name__ == "__main__":
    unittest.main()

"""The worked examples of docs/design/examples/ as series of runs, and their complete outcomes.

The examples are bundles built by the reference producer (`tools/make_profile_examples.py` of loquitur-producer,
whose tests rebuild them byte for byte); this repository keeps their canonical inputs, their summaries and the
sidecar of each manifest. These tests join each run to the one its predecessor block names, and state every code
and every rule result of each example, so that a code no example should cite is caught as well as a missing one.
"""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "docs" / "design" / "examples"
DATE_CLAIMS = ("valuation_date", "report_date", "reporting_date", "debt_as_of")
INFO = ["INTEGRITY_OK", "REQUIRED_CLAIMS_PRESENT"]

# name: (predecessor, status, reason codes, the rules whose result is not `pass` or `not_applicable`)
EXPECTED = {
    "fund_nav": {
        "e1_initial_pass": (None, "pass", ["FRESHNESS_OK", *INFO, "REQUIRED_EVIDENCE_PRESENT"], {}),
        "e2_update_material_change": (
            "e1_initial_pass",
            "warning",
            ["FRESHNESS_OK", "INTEGRITY_OK", "MATERIAL_CHANGE_DETECTED", "REQUIRED_CLAIMS_PRESENT",
             "REQUIRED_EVIDENCE_PRESENT"],
            {"FN-011": ("warn", ["MATERIAL_CHANGE_DETECTED"])},
        ),
        "e3_update_stale_statement": (
            "e2_update_material_change",
            "review",
            ["INTEGRITY_OK", "MARK_STALE", "NEEDS_REVIEW", "REQUIRED_CLAIMS_PRESENT", "REQUIRED_EVIDENCE_PRESENT"],
            {"FN-008": ("review", ["MARK_STALE", "NEEDS_REVIEW"])},
        ),
        "e4_update_conflicting_sources": (
            "e2_update_material_change",
            "review",
            ["CONFLICTING_EVIDENCE_DETECTED", "FRESHNESS_OK", *INFO, "REQUIRED_EVIDENCE_PRESENT"],
            {"FN-006": ("review", ["CONFLICTING_EVIDENCE_DETECTED"])},
        ),
        "e5_update_missing_required_class": (
            "e2_update_material_change",
            "review",
            ["FRESHNESS_OK", "INTEGRITY_OK", "METHOD_BINDING_MISSING", "NEEDS_REVIEW", "REQUIRED_CLAIMS_PRESENT",
             "UNSUPPORTED_KEY_CLAIM"],
            {
                "FN-003": ("review", ["NEEDS_REVIEW"]),
                "FN-004": ("review", ["UNSUPPORTED_KEY_CLAIM"]),
                "FN-005": ("review", ["METHOD_BINDING_MISSING"]),
            },
        ),
    },
    "property": {
        "p1_2026_03_pre_listing_pass": (None, "pass", ["FRESHNESS_OK", *INFO, "REQUIRED_EVIDENCE_PRESENT"], {}),
        "p2_2026_06_review_material_change": (
            "p1_2026_03_pre_listing_pass",
            "warning",
            ["FRESHNESS_OK", "INTEGRITY_OK", "MATERIAL_CHANGE_DETECTED", "REQUIRED_CLAIMS_PRESENT",
             "REQUIRED_EVIDENCE_PRESENT"],
            {"PR-010": ("warn", ["MATERIAL_CHANGE_DETECTED"])},
        ),
        "p3_2026_09_review_missing_required_class": (
            "p2_2026_06_review_material_change",
            "review",
            ["FRESHNESS_OK", "INTEGRITY_OK", "NEEDS_REVIEW", "REQUIRED_CLAIMS_PRESENT", "UNSUPPORTED_KEY_CLAIM"],
            {"PR-003": ("review", ["NEEDS_REVIEW"]), "PR-004": ("review", ["UNSUPPORTED_KEY_CLAIM"])},
        ),
    },
}  # fmt: skip


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class Examples(unittest.TestCase):
    def part(self, asset: str, name: str, member: str):
        return load(EXAMPLES / asset / f"{name}.{member}.json")

    def test_the_examples_are_the_expected_ones(self):
        for asset, expected in EXPECTED.items():
            names = sorted({p.name.split(".", 1)[0] for p in (EXAMPLES / asset).iterdir()})
            self.assertEqual(names, sorted(expected), asset)
            for name in expected:
                with self.subTest(example=name):
                    self.assertTrue((EXAMPLES / asset / f"{name}.canonical_input.json").is_file())
                    self.assertTrue((EXAMPLES / asset / f"{name}.manifest.sha256").is_file())

    def test_every_outcome_is_stated_in_full(self):
        for asset, expected in EXPECTED.items():
            for name, (_, status, codes, rules) in expected.items():
                with self.subTest(example=name):
                    v = self.part(asset, name, "verification_summary")
                    self.assertEqual(v["status"], status)
                    self.assertEqual(v["reason_codes"], codes)  # no code more, no code less
                    others = {
                        r["rule_id"]: (r["result"], r["codes"])
                        for r in v["policy_checks"]["rules"]
                        if r["result"] not in ("pass", "not_applicable")
                    }
                    self.assertEqual(others, rules)
                    cited = {c for r in v["policy_checks"]["rules"] for c in r["codes"]}
                    self.assertEqual(cited | {"INTEGRITY_OK"}, set(codes))

    def test_each_run_names_the_run_before_it(self):
        for asset, expected in EXPECTED.items():
            for name, (before, *_) in expected.items():
                with self.subTest(example=name):
                    ci = self.part(asset, name, "canonical_input")
                    lineage = self.part(asset, name, "lineage_summary")
                    bundle_id = self.part(asset, name, "verification_summary")["bundle_id"]
                    self.assertEqual(lineage["current_bundle_id"], bundle_id)
                    if before is None:
                        self.assertIsNone(ci["predecessor"])
                        self.assertEqual(lineage["current_snapshot_seq"], 1)
                        self.assertFalse((EXAMPLES / asset / f"{name}.change_summary.json").exists())
                        continue
                    pred = ci["predecessor"]
                    prev_ci = self.part(asset, before, "canonical_input")
                    prev_lineage = self.part(asset, before, "lineage_summary")
                    sidecar = (EXAMPLES / asset / f"{before}.manifest.sha256").read_text(encoding="ascii").strip()
                    self.assertEqual(pred["bundle_id"], prev_lineage["current_bundle_id"])
                    self.assertEqual(pred["snapshot_seq"], prev_lineage["current_snapshot_seq"])
                    self.assertEqual(pred["manifest_sha256"], "sha256:" + sidecar)
                    self.assertEqual(pred["parameter_set"], prev_ci["parameter_set"])
                    values = {k: c["value"] for k, c in prev_ci["claims"].items()}
                    for header in set(pred) & set(DATE_CLAIMS):
                        self.assertEqual(pred[header], values.get(header), header)
                    self.assertEqual(pred["claims"], {k: v for k, v in values.items() if k not in DATE_CLAIMS})
                    self.assertEqual(lineage["previous_bundle_id"], pred["bundle_id"])
                    self.assertEqual(lineage["current_snapshot_seq"], pred["snapshot_seq"] + 1)
                    self.assertEqual(lineage["continuity_status"], "linked")
                    change = self.part(asset, name, "change_summary")
                    self.assertEqual(change["supersedes_bundle_id"], pred["bundle_id"])
                    self.assertEqual(ci["subject"], prev_ci["subject"])

    def test_the_property_series_is_one_asset_quarter_by_quarter(self):
        names = list(EXPECTED["property"])
        inputs = [self.part("property", n, "canonical_input") for n in names]
        self.assertEqual(
            [ci["claims"]["valuation_date"]["value"] for ci in inputs], ["2026-03-31", "2026-06-30", "2026-09-30"]
        )
        self.assertEqual([ci["workflow"] for ci in inputs], ["property_pre_listing", *["property_review"] * 2])
        self.assertEqual({ci["subject"]["id"] for ci in inputs}, {"example-property-p"})
        for ci in inputs:
            clock = ci["evaluation_clock"][:10]
            for doc in ci["documents"].values():
                self.assertLessEqual(doc["as_of"], clock)
            for claim in DATE_CLAIMS:
                if claim in ci["claims"]:
                    self.assertLessEqual(ci["claims"][claim]["value"], clock, claim)
        change = self.part("property", names[1], "change_summary")
        self.assertIs(change["material_change"], True)
        self.assertEqual(change["materiality_basis"], {"claim_type": "appraised_value", "delta_bps": 600})


if __name__ == "__main__":
    unittest.main()

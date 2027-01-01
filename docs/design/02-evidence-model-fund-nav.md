# 02. Evidence model: fund_nav

Status: design document of the reference profiles (preview).

Preview: this is a reference profile, released in preview while the protocol is in preview Alpha. The current
release is labelled `1.0.0-preview.3`: a preview label, not a validated version; a receipt cites `policy_version` 1.
It does not mean that the rules are stable or final, and the profile is not an endorsed or industry rulebook. Every
number states its basis (`01-profile-format.md` section 9); a number marked `example_without_source` is an **example
parameter**: not an industry standard and not advice, and the thresholds of change taken from the CSSF circular are
an **analogy**, declared as such (section 11).

Profile id `loquitur.profile.fund_nav`, policy id `loquitur.policy.fund_nav`, current release `1.0.0-preview.3`
(see `01-profile-format.md`; the first draft, labelled `1.0.0`, and the previews labelled `1.0.0-preview.1` and
`1.0.0-preview.2` were never published and are retired).
This release changes only what the second pack format imposes: parameter sets by category of fund, the input schema,
the verdict horizon and the closed reading of `required_when`. The domain changes of the fund_nav research
(enumerations, NAV status, price basis, offering document, quarterly bands) are left to a separate proposal before
fund_nav is published. Asset type `fund_nav`. Workflows `fund_nav_initial` and `fund_nav_update`.

## 1. What this profile is about

The subject is the **net asset value of one share class of a fund at one valuation date**, as stated
by the party that calculates it. An issuer assembles a private bundle of documents and a canonical
input, and the profile says what makes that bundle a complete, current, internally consistent body of
evidence for the figures the issuer declares.

The profile never says the figures are right. The support scale of section 5 has four steps and none
is called "correct". A `PASS` under this profile means: the required claims are declared, the
required documents are present, dated and fresh, every required claim can be traced to a place in a
document, and nothing in the bundle contradicts it. It does not mean the NAV is true.

| Workflow | Use | Predecessor |
| --- | --- | --- |
| `fund_nav_initial` | first body of evidence for a share class | none; lineage is `first`, no materiality |
| `fund_nav_update` | a later valuation date of the same share class | required; lineage and materiality are evaluated |

## 2. Claims

A **claim** is one declared fact, identified by `claim_type`. All ten claims are required in both
workflows, and a required claim is a **key claim**. (A claim added later as optional is a `MINOR`
release.)

| `claim_type` | Value | Meaning | May be supported by |
| --- | --- | --- | --- |
| `share_class_id` | string | the share class, as the administrator names it | `administrator_nav_statement` |
| `valuation_date` | date `YYYY-MM-DD` | the date the NAV refers to | `administrator_nav_statement` |
| `reporting_currency` | currency, 3 upper-case letters | currency of the NAV | `administrator_nav_statement` |
| `nav_frequency` | `daily`, `weekly`, `monthly`, `quarterly` | how often a NAV is struck | `fund_valuation_policy` |
| `nav_per_unit` | decimal string | NAV per unit of the class (the "mark" of the catalog) | `administrator_nav_statement` |
| `units_outstanding` | decimal string, not negative | units in issue at the valuation date | `administrator_nav_statement`, `unit_register_extract` |
| `net_assets_total` | decimal string | net assets stated | `administrator_nav_statement` |
| `net_assets_scope` | `share_class` or `fund` | what `net_assets_total` covers | `administrator_nav_statement` |
| `valuation_method_basis` | one of the methods in section 11 | how the figure is determined | `fund_valuation_policy`, `administrator_nav_statement`, `independent_valuation_report` |
| `calculating_party_class` | `administrator`, `manager`, `third_party_valuer`, `other_disclosed` | the kind of party that struck the NAV | `administrator_nav_statement` |

Mark fields, in the sense of the catalog code `MISSING_MARK_FIELDS`: `nav_per_unit`,
`reporting_currency`, `valuation_method_basis`, `valuation_date`.

No claim carries a name. The fund's and the administrator's names appear only inside documents,
which are private.

## 3. The canonical input

`canonical_input.json` is a private bundle member and any JSON object under the protocol
(`document-contracts.md` §5). For this profile it must have the shape below. The producer of bundles
builds it. Its first member is `schema_version` `loquitur.fund_nav.input.v2`, and it is valid against the
release's `input.schema.json` (`01-profile-format.md` section 12).

```json
{
  "schema_version": "loquitur.fund_nav.input.v2",
  "workflow": "fund_nav_update",
  "evaluation_clock": "2026-10-12T09:00:00Z",
  "parameter_set": "equity_other",
  "subject": {"scheme": "issuer_class_ref", "id": "example-fund-a-class-x"},
  "claims": {
    "nav_per_unit": {
      "value": "10.2345",
      "support": [{"document": "documents/nav_statement_2026_09.pdf", "locator": "p.1, table 1, row 1", "found": "10.2345"}]
    }
  },
  "documents": {
    "documents/nav_statement_2026_09.pdf": {"class": "administrator_nav_statement", "as_of": "2026-09-30"}
  },
  "predecessor": null
}
```

Rules of the shape:

- `value` of a numeric claim is a **decimal string** with its stated precision: `"9.6450"` has four
  decimals and keeps the trailing zero. Numbers are never JSON numbers.
- `support` is a list; each entry names a `documents` key, a `locator` (page, table, row, section: free
  text, not empty to count as located), and `found`, the value **as written in that document**.
- `documents` maps each document to its `class` and its `as_of` date. Every key is a portable member
  name declared in `manifest.files`. The map is the evidence index; it lives here because
  `document_index.json` is a reserved bundle member name in 0.1.
- `parameter_set` names the set of numbers the issuer chooses (section 11); there is no default, and a name that is
  not a set of the pack is refused (`parameter_set_unknown`).
- `predecessor` is `null` for `fund_nav_initial`, and for `fund_nav_update` an object with
  `bundle_id`, `snapshot_seq`, `valuation_date`, `parameter_set` (the set of the run before), `manifest_sha256`
  (the previous bundle's manifest digest, equal to the previous entry's `manifest_hash`), and the previous `claims`
  as plain values.
  The current `snapshot_seq` is `predecessor.snapshot_seq + 1`, and `1` when `predecessor` is `null`.
- `subject.scheme` is `isin` (share class ISIN) or `issuer_class_ref`; the pack lists these two and any other
  scheme is refused, not passed through. It is the input of
  `subject_ref_hash` (`registry-entry.md` §4); the salt is the issuer's and is never in the pack.
  A salt per share class series is the issuer's choice.
- The input is committed whole (`p1.json` without `ik`).

What the profile can and cannot check about `found`: it checks that `found` agrees with the declared
`value`, and that the cited document is in the bundle, declared, of an allowed class and correctly dated.
**It does not read the document.** That `found` is what the PDF says at `locator` is a property of how
the producer extracted it; a reviewer re-checks it by opening the committed document at the locator.
This limit is stated in the receipt's terms in section 9.

## 4. Document classes

Class ids are free strings in the coverage summary; this profile fixes them.

| Class | `fund_nav_initial` | `fund_nav_update` | Date rule | Freshness, example (days; see section 11) |
| --- | --- | --- | --- | --- |
| `administrator_nav_statement` | required | required | `as_of` equals the claim `valuation_date` | by `nav_frequency` |
| `fund_valuation_policy` | required | required | `as_of` not after the valuation date | 400 / 550 |
| `unit_register_extract` | recommended | recommended | `as_of` equals the valuation date | by `nav_frequency` |
| `portfolio_holdings_report` | recommended | recommended | `as_of` equals the valuation date | by `nav_frequency` |
| `audited_financial_statements` | recommended | recommended | `as_of` not after the valuation date | 460 / 640 |
| `independent_valuation_report` | recommended; **required** when `valuation_method_basis` is `mark_to_model` or `third_party_valuation`, or has no valid value (fail closed) | same | `as_of` not after the valuation date | 135 / 210 |

`fund_valuation_policy` is required in `fund_nav_update` too, because it is the only class that can support
the key claim `nav_frequency`: without it the claim stays `asserted` and the verdict is `review` in any case.
A missing required class cites `NEEDS_REVIEW` (gap G-03).

The required set is resolved at evaluation time. A condition whose claim is missing, or for the method claim
outside its list, holds (`01-profile-format.md` section 11.2): with `valuation_method_basis` missing the independent
valuation report is required. The verdict is the same as in the draft (the missing claim already gives `review`); the
trace now also shows FN-003. The coverage summary lists the **effective** required
and recommended classes for the bundle in hand.

A bundle member that is not in `documents` is an unclassified document (rule FN-009), except these, which
the pack lists as exempt **by name**: `policy/policy-pack.json`, `coverage_summary.json`,
`change_summary.json`, `lineage_summary.json`, `verification_summary.json`, `canonical_input.json`,
`p1.json`, `p1.sha256`, `subject_ref_opening.json` (written only when the issuer asks to disclose the subject
opening). The structural members of `bundle-objects.md` §1 are never inventory.

## 5. The support scale

Each claim reaches one of four levels. A level includes the ones below it.

| Level | Reached when |
| --- | --- |
| `asserted` | the claim has a value in the canonical input and nothing more. (The catalog's `declared_only`.) |
| `document_supported` | at least one support entry cites a document that is in `documents` and declared in the manifest, whose class is allowed for the claim, whose `as_of` passes the date rule of its class, and whose `found` agrees with the declared `value` |
| `located` | `document_supported`, and the entry has a non-empty `locator` |
| `consistent` | `located`, and the claim took part in at least one cross-check that held: a second source for the claim that agrees, the reconciliation of section 6 (FN-007), or the alignment of `valuation_date` with the statement's `as_of`; and no source conflict |

Two honest limits:

1. `consistent` means **no contradiction was found among the evidence supplied**. A claim with one source and
   no cross-check stays at `located`. It never means correct.
2. A predecessor comparison does not lift a claim to `consistent`: the predecessor block is the issuer's own
   assertion. It is used for lineage and materiality only.

Required level: every key claim must reach at least `located`. A key claim below it raises
`UNSUPPORTED_KEY_CLAIM`. The catalog narrative of that code asks for a document, page and section, which is
exactly `located`. "Agreement" of two numbers means they differ by at most half a unit in the last
place of the coarser of the two; no rounding mode is involved. Identifiers, currencies and dates agree
only when equal.

## 6. Rules

Eleven rules. A rule never raises a code for a claim FN-001 reported missing. Codes are the reason
codes of the 0.1.0 catalog (`loquitur.reason_codes.v1`, catalog `2.0.0`); severities are the
catalog's.

| Rule | Name | Workflows | Condition | Code(s) cited | Severity |
| --- | --- | --- | --- | --- | --- |
| FN-001 | required_claims | both | every key claim has a value, and for `fund_nav_update` a predecessor block is present | on success `REQUIRED_CLAIMS_PRESENT`; otherwise `MISSING_REQUIRED_INPUTS`, and also `MISSING_MARK_FIELDS` when a mark field is among those missing (a value that is not of its value type, such as a date that does not parse, is refused as `input_value_type` before any rule runs) | info; review; review |
| FN-002 | valuation_date_coherence | both | `valuation_date` is not after the evaluation clock's date, and no document `as_of` is | otherwise `NEEDS_REVIEW` | review |
| FN-003 | required_evidence | both | every effective required class has at least one document in `documents` | on success `REQUIRED_EVIDENCE_PRESENT`; otherwise `NEEDS_REVIEW` (gap G-03) | info; review |
| FN-004 | support_level | both | each key claim is at least `located` | otherwise `UNSUPPORTED_KEY_CLAIM` | review |
| FN-005 | method_binding | both | `valuation_method_basis` is one of the listed methods and is supported at `located` by a document of an allowed class | otherwise `METHOD_BINDING_MISSING` | review |
| FN-006 | source_conflicts | both | for each claim with two or more sources in different documents, all agree | otherwise `CONFLICTING_EVIDENCE_DETECTED` | review |
| FN-007 | reconciliation | both | when `net_assets_scope` is `share_class`: `abs(nav_per_unit * units_outstanding - net_assets_total)` is at most `units_outstanding * 0.5 * 10^-d_nav + 0.5 * 10^-d_na`, where `d_nav` and `d_na` are the decimals as written; computed in exact integers (`01-profile-format.md` section 11.5) | otherwise `NEEDS_REVIEW` | review |
| FN-008 | freshness | both | see below | `FRESHNESS_OK`, `FRESHNESS_WARNING`, `MARK_STALE`, `NEEDS_REVIEW`, `MARK_ASOF_UNPARSEABLE` | info, warn, warn, review, warn |
| FN-009 | inventory | both | every non-structural member is a classified document | otherwise `POLICY_BUNDLE_EXTRA_FILES` | warn |
| FN-010 | lineage | update | the predecessor is the same share class, earlier by date | `restated` (same date) or `broken` raise `NEEDS_REVIEW`; `linked` and `gap` raise nothing | review |
| FN-011 | material_change | update | see below | `MATERIAL_CHANGE_DETECTED` | warn |

**FN-008 freshness.** For each classified document with a freshness band, the age is the whole days from its
`as_of` to the evaluation clock's date. With a band `fresh / stale` in days:

- age at most `fresh`: fresh;
- age above `fresh` and at most `stale`: in the warning band, cites `FRESHNESS_WARNING`;
- age above `stale`: stale, cites `MARK_STALE`; and when the document belongs to an effective **required**
  class, also `NEEDS_REVIEW`. A stale recommended document warns and does not block.
- A document with a missing or unparseable `as_of` cites `MARK_ASOF_UNPARSEABLE`; when its class is required
  it is treated as stale.
- `FRESHNESS_OK` is cited when at least one document has a band and none is in the warning band or stale
  and none is unparseable. It is the affirmative ground for freshness. When no document has a band,
  `FRESHNESS_OK` is not cited and FN-008 is `not_applicable`.

**FN-011 material change** (update only). Against the predecessor's plain values, material when any of:
`nav_per_unit` moved by at least `nav_move_bps` of the selected set (basis points of the predecessor
value, exact integer arithmetic); `units_outstanding` moved by at least `units_move_bps`;
`calculating_party_class`, `valuation_method_basis`, `reporting_currency` or `nav_frequency` differs.
The change summary records which (section 7). **The verdict consequence is not what the catalog says:**
`MATERIAL_CHANGE_DETECTED` has severity `warn`, so VG-3 makes the status at least `warning`, while the
catalog narrative says materiality alone does not affect the verdict. This profile follows the severity
(a rule cannot do otherwise) and records the wording conflict as gap G-05.

**Why the profile never cites `fail`.** The only `fail` codes of the catalog are integrity, offline and
authorization findings, and vocabulary invalidity. They belong to the verifier layers. An evidential
weakness (missing, stale, unsupported, conflicting) is "not shown", and the highest answer this profile
gives is `review`. If a maintainer wants a missing or stale required document to `fail`, no existing policy
code can express it (gap G-04). Recommendation: keep `review`.

### Codes the profile raises, and codes it does not

Raised (14 of 57): `REQUIRED_CLAIMS_PRESENT`, `REQUIRED_EVIDENCE_PRESENT`, `FRESHNESS_OK` (info);
`FRESHNESS_WARNING`, `MARK_STALE`, `MARK_ASOF_UNPARSEABLE`, `MATERIAL_CHANGE_DETECTED`,
`POLICY_BUNDLE_EXTRA_FILES` (warn); `MISSING_REQUIRED_INPUTS`, `MISSING_MARK_FIELDS`,
`UNSUPPORTED_KEY_CLAIM`, `CONFLICTING_EVIDENCE_DETECTED`, `METHOD_BINDING_MISSING`, `NEEDS_REVIEW` (review).

Not raised, and why:

- `MARK_OUTSIDE_RANGE`, `MARK_FAR_OUTSIDE_RANGE`, `MARK_NEAR_BOUNDARY`, `MARK_OFFSET_FROM_MIDPOINT`: they
  compare the figure with a reference range. This profile has no independent reference, and a range
  check built from the issuer's own previous value is a judgment on the figure. The last two are
  "informational" in the catalog but have severity `warn`, so citing them would turn most bundles into
  `WARN` (gap G-05). A later release may add the range codes if a maintainer wants them.
- `FRESHNESS_P1_TIMESTAMP_OOW`, `P1_TIMESTAMP_OUT_OF_WINDOW`: their narrative reads `p1.timestamp`, a member
  that 0.1 `p1.json` does not have. The envelope's `ts` is unauthenticated. (Gap G-07.)
- `BUNDLE_EXTRA_FILES` (undeclared members, a verifier finding, as against the policy inventory of
  FN-009), `INTEGRITY_*`, `COMPLETENESS_OFFLINE_*`, `OFFLINE_*`, `VOCABULARY_*`: verifier
  layers, never raised by a pack.

## 7. Summaries

The summaries are written as declared bundle members at the root (`coverage_summary.json`,
`change_summary.json` for an update, `lineage_summary.json`, `verification_summary.json`). They are published
objects no verifier loads (`document-contracts.md` §13). Their open members
are free in the schemas, so the profile fixes their content. Examples that validate against the 0.1.0
schemas are in `examples/fund_nav/`.

### 7.1 Coverage summary (`coverage_summary`)

| Member | Content |
| --- | --- |
| `required_document_classes`, `recommended_document_classes` | the effective sets of section 4 for this bundle |
| `present_document_classes`, `missing_*` | by class id, from `documents` |
| `stale_document_classes` | classes with a stale document (rule FN-008) |
| `conflicting_document_classes`, `conflicting_source_groups` | classes in a conflict; groups are `{claim_type, document_classes}` |
| `stale_documents` | empty: document names are private |
| `coverage` | counts and `required_pct`, `recommended_pct` to one decimal |
| `coverage_status` | `incomplete` (a required class or claim missing), `blocked` (a review code from FN-002 to FN-008 or FN-010), `ready_with_warnings` (only warn codes), `ready` |
| `readiness.status` | the verification status word of the bundle |
| `readiness.verify_ready` | no required class and no required claim missing |
| `readiness.publish_ready` | status is `pass` |
| `readiness.blockers`, `warnings` | one short English sentence per review, respectively warn, finding; no figures, no names |
| `class_posture` | one entry per effective class |

### 7.2 Change summary (`change_summary`, update only)

`mark_*` members refer to `nav_per_unit`.

| Member | Content |
| --- | --- |
| `mark_changed` | `nav_per_unit` differs from the predecessor |
| `mark_delta_pct` | signed ratio of change, four decimals |
| `mark_delta_k` | `null`. "k" suggests thousands of a currency amount, which is meaningless for a per-unit NAV (gap G-06) |
| `verdict_current` | the verdict of this bundle |
| `verdict_previous`, `verdict_changed` | `null`: the predecessor block carries no verdict |
| `evidence_added`, `evidence_removed` | empty arrays: the predecessor block carries no document classes, so empty means unknown, not none |
| `evidence_count_delta`, `claims_coverage_delta`, `freshness_changes` | `null`, for the same reason |
| `fields_changed` | key claims found changed against the predecessor, except `valuation_date`; a claim the predecessor does not carry, or whose value cannot be read, is not in it |
| `material_change` | result of FN-011: `true`, `false`, or `null` when a comparison with the predecessor is not evaluable and nothing is material (`01-profile-format.md` section 11.13) |
| `materiality_basis` | `{claim_type, delta_bps}` of the first material move in the order of the pack (NAV per unit, then units), or `{claim_type}` for a structural change; present only when `material_change` is true, otherwise `null` |
| `materiality_threshold` | `{metric, threshold, unit, frequency}`; `unit` is `bps`; present only when `material_change` is true, otherwise `null` |

`mark_delta_pct`, `materiality_basis` and `fields_changed` reveal movement of the figure and are
**private by default**; see section 9.

### 7.3 Lineage summary (`lineage_summary`)

`continuity_status` takes these values, fixed by the profile:

| Value | Meaning | FN-010 |
| --- | --- | --- |
| `first` | `fund_nav_initial`, no predecessor | not applicable |
| `linked` | same share class, predecessor earlier, within `gap_after_days` | pass |
| `gap` | same share class, predecessor earlier by more than `gap_after_days`: periods missing | pass, visible here only |
| `restated` | same share class, same valuation date as the predecessor | `NEEDS_REVIEW` |
| `broken` | another share class, or a predecessor dated after the current valuation date | `NEEDS_REVIEW` |

`snapshot_seq` is not an input of the lineage rule: the current one is derived, `predecessor.snapshot_seq + 1`
(`1` with no predecessor), so it always increases.

`effective_date_*` are the valuation dates. The public registry entry has no field for a predecessor.
In public, continuity is only the order of entries sharing a `subject_ref_hash` (one salt per series),
by `effective_at`. The lineage summary is the private, complete view.

### 7.4 Verification summary (`verification_summary` members the profile fills)

| Member | Content |
| --- | --- |
| `policy_id`, `policy_version` (integer `MAJOR`), `policy_pack_sha256` | identity, per `01-profile-format.md` |
| `policy_checks` | `evaluation_clock_iso` and `rules`: one `{rule_id, name, result, codes}` per rule, `result` in `pass`, `warn`, `review`, `not_applicable` |
| `policy_surface` | `{material_change_detected, parameter_set, parameter_set_changed}`: the set of the run, whether the predecessor ran under another set (`null` with no predecessor), and whether a material change was found (`null` when the predecessor does not state a value to compare and no move is material) |
| `freshness_posture` | `{status, stale_document_classes, warning_document_classes}` |
| `required_claims_status` | `{required_total, missing_count, missing}` (claim ids) |
| `supported_vs_declared_summary` | `{supported_count, declared_only_count, conflicted_count, by_level}` |
| `key_metrics` | `{claim_type, support_status}` per claim; `support_status` is a level of section 5 |
| `warnings` | the one-sentence findings of 7.1 (`readiness.warnings`, `readiness.blockers`) |
| `key_checks` | `structure` and `integrity` only, each `{check_id, status}`. They are the issuer's statements about its own bundle, made after recomputing the declared digests, **not outcomes of a verifier**; no check of `link` or `authorization` is claimed |
| `reason_context` | one entry per cited `review` code, per VG-6: `subject`, `observed`, `expected`, `window` as short statements without figures where the summary is shared |

## 8. Worked examples (synthetic)

All data is invented: "Example Fund A", class "Example Class X", no real fund, administrator, figure or
identifier. Each example is a bundle built by the reference producer from its canonical input
(`tools/make_profile_examples.py` of `loquitur-producer`, whose tests rebuild every file byte for byte); the
directory keeps the canonical input, the summaries of the bundle and `<name>.manifest.sha256`, the sidecar of its
manifest. The ids, the nonce and the subject salt are derived from fixed labels, so they are not secret. The
`policy_pack_sha256` in the examples is the digest of the current release pack (`profiles/fund_nav/index.json`).
The examples use the set `equity_other`. `tools/profilecheck.py` checks them against the 0.1.0 schemas of
`verification_summary`, `coverage_summary`, `change_summary` and `lineage_summary` and against VG-1 to VG-7 and the
severity map; `tests/test_examples.py` joins each update to the run its predecessor block names and states every
code and every rule result of each example.

E1 and E2 are two months of one share class. E3, E4 and E5 are three alternative October updates: each names E2 as
its predecessor, with its bundle id, its `snapshot_seq` 2 and the digest of its manifest.

| Example | Scenario | Rules that matter | Codes | Status |
| --- | --- | --- | --- | --- |
| E1 `fund_nav_initial` | monthly share class, valuation date 2026-08-31, evaluated 2026-09-14; statement and valuation policy present | FN-001, 003, 008 pass; statement age 14 days against 45; policy 242 against 400 | `REQUIRED_CLAIMS_PRESENT`, `REQUIRED_EVIDENCE_PRESENT`, `FRESHNESS_OK` (+ `INTEGRITY_OK`) | `pass` |
| E2 `fund_nav_update` | valuation date 2026-09-30, evaluated 2026-10-12; NAV per unit 9.6450 to 10.2345 | FN-011: move of 611 bps against 100 (set `equity_other`) | as E1 plus `MATERIAL_CHANGE_DETECTED` | `warning` |
| E3 `fund_nav_update` | valuation date 2026-10-31, evaluated 2027-01-20; NAV per unit 10.2400 | FN-008: statement age 81 days against stale after 75; required class | `REQUIRED_CLAIMS_PRESENT`, `REQUIRED_EVIDENCE_PRESENT`, `MARK_STALE`, `NEEDS_REVIEW`; no `FRESHNESS_OK` | `review` |
| E4 `fund_nav_update` | valuation date 2026-10-31, evaluated 2026-11-12; the statement states 1000000.0000 units and the unit register 1000500.0000; NAV per unit 10.2959, a move of 59 bps | FN-006 | as E1 plus `CONFLICTING_EVIDENCE_DETECTED` | `review` |
| E5 `fund_nav_update` | as E4 without the register, NAV per unit 10.2400; no valuation policy in the bundle | FN-003, FN-004, FN-005 | `REQUIRED_CLAIMS_PRESENT`, `FRESHNESS_OK`, `NEEDS_REVIEW`, `UNSUPPORTED_KEY_CLAIM`, `METHOD_BINDING_MISSING`; no `REQUIRED_EVIDENCE_PRESENT` | `review` |

E1 arithmetic for FN-007: `9.6450 * 1000000.0000 = 9645000`, stated `9645000.00`; the difference is 0, the
bound is `1000000 * 0.00005 + 0.005 = 50.005`. The claims `nav_per_unit`, `units_outstanding`,
`net_assets_total` and `valuation_date` reach `consistent`; the other six stay at `located`.

E2's change summary shows `verdict_previous` null (the predecessor block carries no verdict), `verdict_current`
`WARN`, `mark_delta_pct` 0.0611, `mark_delta_k` null, `materiality_basis` `{nav_per_unit, 611}`, lineage `linked`.

E3: only the administrator statement is stale. Everything else is fresh, so FN-008 cites `MARK_STALE` and
`NEEDS_REVIEW`. The `reason_context` for `NEEDS_REVIEW` names the class and says that the document is older than
the stale band of its class; it states no age and no figure.

E4: the conflict is on `units_outstanding` only, which stays `located`; `nav_per_unit` and `net_assets_total` are
`consistent` through the reconciliation, which holds with the units the statement declares. `conflicted_count` is
1, and the NAV move is below the threshold, so `material_change` is `false`.

E5: without the valuation policy, `nav_frequency` and `valuation_method_basis`, which only the policy supports, are
`asserted`; FN-004 cites `UNSUPPORTED_KEY_CLAIM` and FN-005 `METHOD_BINDING_MISSING`.

Files (all in `examples/fund_nav/`): for each of `e1_initial_pass`, `e2_update_material_change`,
`e3_update_stale_statement`, `e4_update_conflicting_sources` and `e5_update_missing_required_class`, the canonical
input, the summaries of the bundle (no change summary for E1) and the manifest sidecar.

## 9. What becomes public, and what the profile never decides

A registry entry exposes `policy_id`, `policy_version`, the verdict and the reason codes, besides the
fields of `public-private-boundary.md` §1. Those cannot be withdrawn. Under this profile a reader of an
entry learns more than the verdict:

| Public code | What it tells a reader |
| --- | --- |
| `FRESHNESS_OK` | the dated documents were inside the freshness bands |
| `MARK_STALE` | a document was older than the stale age for its class |
| `MATERIAL_CHANGE_DETECTED` | a tracked claim moved by at least the threshold, or a structural fact changed |
| `CONFLICTING_EVIDENCE_DETECTED` | two documents disagreed on a claim |
| `UNSUPPORTED_KEY_CLAIM`, `NEEDS_REVIEW`, `MISSING_*` | something required was not shown |

Reason codes are mandatory in every entry, including under the `minimal_public` disclosure profile, so
this coarse disclosure is a property of the protocol and not of the profile. It matters for the profile
because the profile chooses which codes to raise: for example, citing `MATERIAL_CHANGE_DETECTED`
discloses that the NAV moved by at least a stated threshold, which an issuer may prefer not to publish.

Never public from this profile: any NAV, unit count, net asset figure, document name, document content,
locator, administrator or fund name, share class identifier, salt, or the canonical input. The summaries
that the profile defines carry no figure except `mark_delta_pct`, `materiality_basis` and `fields_changed`
in the change summary; those three are **private by default** and a disclosure profile that publishes a
change summary must leave them out.

**The profile never decides:**

- whether a figure is correct, fair, or in line with the fund's rules or any accounting standard;
- whether a document is genuine, or whether the extraction in the canonical input is faithful to it;
- whether the administrator or valuer is independent, authorized or competent;
- any legal or regulatory conclusion about the fund, the share class or the issuer;
- whether the assets exist or are held (no custodian check in this release).

The verdict path contains no AI: evaluation is a pure function of the pack and the inputs of
`01-profile-format.md` §7. How `found` and `locator` are produced is upstream of the pack and is not
covered by that statement.

Verification so far is internal and AI-assisted and is not an audit; nothing in this profile says
otherwise.

## 10. Gaps found while writing this model

Details and proposals in `spec-gaps.md`: G-01 and G-02 (pack digest not in the entry and the pack
undefined), G-03 (no code for a missing required document class), G-04 (no policy code of severity
`fail`), G-05 (catalog narratives for `warn` codes that claim no verdict effect), G-06 (`mark_delta_k`),
G-07 (P1 timestamp codes), G-08 (support scale not defined in the specification).

## 11. Parameter sets

Three sets, by category of fund, with the thresholds of change of the NAV per unit taken from CSSF Circular 24/856,
point 35. The circular sets thresholds of **NAV calculation error**, not thresholds of change between two dates: the
numbers are used by **analogy**, and the pack says so (`basis.kind` `analogy`). With 100 basis points a daily equity
fund will often give `MATERIAL_CHANGE_DETECTED` (warn) for normal market moves; an expert in fund valuation reads this
before fund_nav is published. There is no set for reserved funds (point 35(d): the threshold is set by the managers
after an analysis, with a ceiling of 5% never used as a default): a number there would be invented.

| Set | `nav_move_bps` | Basis |
| --- | --- | --- |
| `money_market` | 20 | analogy: CSSF 24/856 point 35, Table 1 (money market funds) |
| `bond_mixed` | 50 | analogy: Tables 2 and 3 (bond and mixed funds) |
| `equity_other` | 100 | analogy: Tables 2 and 3 (equity and other eligible assets) |

The other numbers are equal in the three sets and unchanged from the draft, each marked `example_without_source`,
except the horizon:

| Parameter | Value |
| --- | --- |
| `nav_dated_document_fresh_days` / `_stale_days`, keyed by `nav_frequency`, for `administrator_nav_statement`, `unit_register_extract`, `portfolio_holdings_report` | daily 5 / 10; weekly 10 / 21; monthly 45 / 75; quarterly 105 / 150 |
| `fund_valuation_policy_fresh_days` / `_stale_days` | 400 / 550 |
| `audited_financial_statements_fresh_days` / `_stale_days` | 460 / 640 |
| `independent_valuation_report_fresh_days` / `_stale_days` | 135 / 210 |
| `units_move_bps` | 2000 |
| `gap_after_days`, keyed by `nav_frequency` | daily 7; weekly 14; monthly 45; quarterly 135 |
| `verdict_horizon_days`, keyed by `nav_frequency` | equal to `gap_after_days`, basis `derived` from it |

Methods for `valuation_method_basis`: `administrator_calculated`, `mark_to_market`, `mark_to_model`,
`third_party_valuation`, `cost_or_amortised_cost`, `other_disclosed`. Methods that make
`independent_valuation_report` required: `mark_to_model`, `third_party_valuation`.

## 12. Design choices

1. **Cap at `review`.** The profile never cites a code that can fail a bundle. A `fail`-severity policy
   code would be a protocol change (`spec-gaps.md`, G-04).
2. **A material change gives `WARN`.** The severity of `MATERIAL_CHANGE_DETECTED` forces it (VG-3). The
   alternative is not to cite the code and to keep the signal in the private change summary only.
3. **No range codes.** A range check needs an independent reference, and the profile has none (section 6).
4. **`gap` in lineage raises nothing.** The lineage summary shows it.
5. **`restated` and `broken` raise `NEEDS_REVIEW`.**
6. **The parameter sets of section 11.**
7. **One policy id per asset type.** The workflow is already in the registry entry.

# Evidence model: fund_nav

Profile `loquitur.profile.fund_nav`, policy `loquitur.policy.fund_nav`, release 1.0.0-preview.3.

Released as a reference preview while the protocol is in preview Alpha. 1.0.0-preview.3 is a preview label: the rules are not validated.
Every number in this pack states its basis. A number marked example_without_source is an example parameter: it is not an industry standard and not advice.

In this document "profile" means only the vertical rulebook. The other uses of the word in the 0.1.0
specification are written in full: conformance profile, capability profile, disclosure profile.

The format of the pack is `loquitur.policy_pack.v2`, described in `docs/design/01-profile-format.md` of the
repository: the arithmetic (exact integers, half a unit of the written precision, rounding to the nearest only, no
conversion of currency or unit), the conditions (`required_when`, fail closed), the date rules, the fifteen rule
kinds and the input schema are defined there and apply here unchanged.

The rules of this profile have one implementation, the reference producer; the verifiers do not rerun them. The
rule vectors of the repository (`tests/rule-vectors/`) are written for a second evaluator.

This release changes only what the second pack format imposes on the retired draft: parameter sets by category of
fund, the input schema, the verdict horizon and the closed reading of `required_when`.
From the retired preview `1.0.0-preview.2` it changes one thing: `units_outstanding` is not negative, so the input
schema refuses a negative count of units (`MIGRATION.md`).

## 1. Scope

The subject is the net asset value of one share class of a fund at one valuation date, as stated by the party that
produced it, and the documents that support what the issuer declares. The profile never says that a figure or a fact
is correct. A `PASS` means: the required claims are declared, the required documents are present, dated and fresh,
every required claim is traced to a place in a document, and nothing in the bundle contradicts it.

Workflows: `fund_nav_initial` (first body of evidence, no predecessor) and `fund_nav_update` (a later date, predecessor required).

## 2. Claims

| Claim | Value type | Allowed values or range | Key | Mark field | Required | May be supported by |
| --- | --- | --- | --- | --- | --- | --- |
| `share_class_id` | string | - | yes | no | always | `administrator_nav_statement` |
| `valuation_date` | date | - | yes | yes | always | `administrator_nav_statement` |
| `reporting_currency` | currency | - | yes | yes | always | `administrator_nav_statement` |
| `nav_frequency` | enum | `daily`, `weekly`, `monthly`, `quarterly` | yes | no | always | `fund_valuation_policy` |
| `nav_per_unit` | decimal | - | yes | yes | always | `administrator_nav_statement` |
| `units_outstanding` | decimal | not negative | yes | no | always | `administrator_nav_statement`, `unit_register_extract` |
| `net_assets_total` | decimal | - | yes | no | always | `administrator_nav_statement` |
| `net_assets_scope` | enum | `share_class`, `fund` | yes | no | always | `administrator_nav_statement` |
| `valuation_method_basis` | enum | `administrator_calculated`, `mark_to_market`, `mark_to_model`, `third_party_valuation`, `cost_or_amortised_cost`, `other_disclosed` | yes | yes | always | `fund_valuation_policy`, `administrator_nav_statement`, `independent_valuation_report` |
| `calculating_party_class` | enum | `administrator`, `manager`, `third_party_valuer`, `other_disclosed` | yes | no | always | `administrator_nav_statement` |

## 3. Canonical input

`canonical_input.json` has `schema_version` `loquitur.fund_nav.input.v2`, `workflow`, `evaluation_clock` (an
instant `YYYY-MM-DDTHH:MM:SSZ`, equal to the receipt's `verified_at`), `parameter_set`, `subject` (`scheme`, `id`),
`claims`, `documents` and `predecessor`, and is valid against `input.schema.json` of this release, whose digest the
pack pins (`input_contract.input_schema_sha256`).

- A claim is `{value, support}`; a missing claim is an absent member. `value` of a numeric claim is a decimal string
  with its stated precision. `support` entries are `{document, locator, found}`.
- `documents` maps each portable member name to `{class, as_of}`; it is the evidence index.
- **Value types**: as `docs/design/01-profile-format.md` section 10.1; ASCII digits only; leading zeros accepted in a
  decimal.
- A value that is not of its value type is refused as `input_value_type`. The one exception is the method claim
  (`valuation_method_basis`): a value outside its listed values is a finding of the method binding rule, not a
  refusal. A `parameter_set` that is not a set of this pack is refused as `parameter_set_unknown`.
- **Claims read by role.** Date and lineage date: `valuation_date`. Method: `valuation_method_basis`. Identity:
  `share_class_id`. Mark: `nav_per_unit`. Frequency: `nav_frequency`, which keys the parameters given by frequency.
- **Reconciliation claims** (FN-007): price `nav_per_unit`, quantity `units_outstanding`, total `net_assets_total`,
  applied when `net_assets_scope` is `share_class`.
- **Workflows that take a predecessor:** `fund_nav_update`. Any other workflow with a predecessor is refused.
- `subject.scheme` is one of `isin`, `issuer_class_ref`. Any other scheme is refused.
- `predecessor` is `null` for the first workflow. For the second it holds `bundle_id`, `snapshot_seq`,
  `valuation_date`, `parameter_set`, `manifest_sha256` and the previous plain values of the claims. The current
  `snapshot_seq` is `predecessor.snapshot_seq + 1`, and `1` when `predecessor` is `null`. When the previous values
  also carry `valuation_date`, it equals the header member; a block that states two valuation dates is refused as
  `input_shape`.
- The whole input is committed (`p1.json` has no `ik`).

The profile checks that `found` agrees with the declared value and that the cited document is present,
declared, of an allowed class and correctly dated. It does not read the document.

## 4. Document classes

| Class | Required in | Condition | Recommended in | Date rules | Freshness parameters |
| --- | --- | --- | --- | --- | --- |
| `administrator_nav_statement` | `fund_nav_initial`, `fund_nav_update` | - | - | `equals_claim` `valuation_date` | `nav_dated_document_fresh_days` / `nav_dated_document_stale_days` |
| `fund_valuation_policy` | `fund_nav_initial`, `fund_nav_update` | - | - | `not_after_claim` `valuation_date` | `fund_valuation_policy_fresh_days` / `fund_valuation_policy_stale_days` |
| `unit_register_extract` | - | - | `fund_nav_initial`, `fund_nav_update` | `equals_claim` `valuation_date` | `nav_dated_document_fresh_days` / `nav_dated_document_stale_days` |
| `portfolio_holdings_report` | - | - | `fund_nav_initial`, `fund_nav_update` | `equals_claim` `valuation_date` | `nav_dated_document_fresh_days` / `nav_dated_document_stale_days` |
| `audited_financial_statements` | - | - | `fund_nav_initial`, `fund_nav_update` | `not_after_claim` `valuation_date` | `audited_financial_statements_fresh_days` / `audited_financial_statements_stale_days` |
| `independent_valuation_report` | `fund_nav_initial`, `fund_nav_update` | `valuation_method_basis` in `mark_to_model`, `third_party_valuation` | `fund_nav_initial`, `fund_nav_update` | `not_after_claim` `valuation_date` | `independent_valuation_report_fresh_days` / `independent_valuation_report_stale_days` |

`independent_valuation_report` is required when `valuation_method_basis` is `mark_to_model` or
`third_party_valuation`, and, failing closed, when the method is missing or outside its list; otherwise it is
recommended. The verdict is the same as in the retired draft (the missing or unlisted method already gives `review`);
the trace now also shows FN-003.

A class that is both required and recommended in a run is listed once, as required.

Members exempt from the inventory rule, by name: `policy/policy-pack.json`, `coverage_summary.json`, `change_summary.json`, `lineage_summary.json`, `verification_summary.json`, `canonical_input.json`, `p1.json`, `p1.sha256`, `subject_ref_opening.json`.
`subject_ref_opening.json` is written only when the issuer asks to disclose the subject opening.
The structural members of `bundle-objects.md` section 1 are never inventory.

## 5. Support scale

| Level | Reached when |
| --- | --- |
| `asserted` | the claim has a value and nothing more |
| `document_supported` | a support entry cites a document that is in `documents`, of a class the claim may be supported by, whose date rules hold, and `found` agrees with the declared value |
| `located` | `document_supported`, and the entry has a non-empty `locator` |
| `consistent` | `located`, and the claim took part in a cross-check that held (an agreeing second source, a reconciliation, a ratio, a part of a whole, or the alignment of a date claim with the `as_of` of a supporting document through `equals_claim`), and is in no conflict and in no cross-check that failed |

`consistent` means that no contradiction was found among the evidence supplied; it never means correct. A
predecessor comparison does not lift a claim to `consistent`. Two decimals agree when they differ by at most half a
unit in the last place of the coarser one; other values agree only when equal. Agreement follows the value type
the pack declares for the claim, not the look of the value: only a `decimal` claim is compared as a decimal, so the
identifiers `12.10` and `12.1`, or `007` and `7`, differ, and a `found` with a fraction never supports an
`integer_string` value. Every required key claim with a value must reach `located`; a declaration (a claim whose key
is false) is not on the scale.

Agreement applies to every decimal-typed claim, in the source-conflict rule and in the structural comparison of the
material change rule and of `fields_changed`: `1200.50` and `1200.5` agree, so that difference is not a change.

## 6. Rules

A rule never raises a code for a claim the first rule reported missing. Codes are those of the reason-code
catalog 2.0.0 (`loquitur.reason_codes.v1`). The profile never cites a code of severity `fail`.

| Rule | Name | Kind | Workflows | Condition | Outcome: codes cited |
| --- | --- | --- | --- | --- | --- |
| FN-001 | `required_claims` | `required_claims` | `fund_nav_initial`, `fund_nav_update` | Every required claim has a value; a later workflow has a predecessor block. | ok: `REQUIRED_CLAIMS_PRESENT`; missing: `MISSING_REQUIRED_INPUTS`; mark_field_missing: `MISSING_REQUIRED_INPUTS`, `MISSING_MARK_FIELDS` |
| FN-002 | `valuation_date_coherence` | `date_coherence` | `fund_nav_initial`, `fund_nav_update` | The date claims listed and every document as-of date are not after the evaluation clock. | violated: `NEEDS_REVIEW` |
| FN-003 | `required_evidence` | `required_evidence` | `fund_nav_initial`, `fund_nav_update` | Every effective required document class has at least one document. | ok: `REQUIRED_EVIDENCE_PRESENT`; missing: `NEEDS_REVIEW` |
| FN-004 | `support_level` | `support_level` | `fund_nav_initial`, `fund_nav_update` | Every required key claim with a value reaches at least the located level. | below_located: `UNSUPPORTED_KEY_CLAIM` |
| FN-005 | `method_binding` | `method_binding` | `fund_nav_initial`, `fund_nav_update` | The valuation method is a listed method and is located in a document of an allowed class. | unbound: `METHOD_BINDING_MISSING` |
| FN-006 | `source_conflicts` | `source_conflicts` | `fund_nav_initial`, `fund_nav_update` | Sources of one claim in different documents agree. | conflict: `CONFLICTING_EVIDENCE_DETECTED` |
| FN-007 | `reconciliation` | `reconciliation` | `fund_nav_initial`, `fund_nav_update` | When net assets are those of the share class, they equal NAV per unit times units outstanding within the rounding of the stated decimals. | mismatch: `NEEDS_REVIEW` |
| FN-008 | `freshness` | `freshness` | `fund_nav_initial`, `fund_nav_update` | Each classified document is inside the fresh band of its class in the selected parameter set. | ok: `FRESHNESS_OK`; warning_band: `FRESHNESS_WARNING`; stale: `MARK_STALE`; stale_required_class: `MARK_STALE`, `NEEDS_REVIEW`; asof_unparseable: `MARK_ASOF_UNPARSEABLE`; asof_unparseable_required_class: `MARK_ASOF_UNPARSEABLE`, `MARK_STALE`, `NEEDS_REVIEW` |
| FN-009 | `inventory` | `inventory` | `fund_nav_initial`, `fund_nav_update` | Every bundle member is a classified document or an exempt name. | unclassified: `POLICY_BUNDLE_EXTRA_FILES` |
| FN-010 | `lineage` | `lineage` | `fund_nav_update` | The predecessor is the same share class and earlier by valuation date. | restated: `NEEDS_REVIEW`; broken: `NEEDS_REVIEW`; not_evaluable: `NEEDS_REVIEW` |
| FN-011 | `material_change` | `material_change` | `fund_nav_update` | A tracked claim moved by at least its threshold or a structural claim differs from the predecessor. | material: `MATERIAL_CHANGE_DETECTED`; not_evaluable: `NEEDS_REVIEW` |

**Freshness.** The age of a document is the whole days from its `as_of` to the date of the evaluation
clock. The bands are the values of the class's fresh and stale parameters in the selected set. Age up to fresh:
fresh. Above fresh and up to stale: warning band. Above stale: stale; when the class is required in the run,
`NEEDS_REVIEW` is cited too. A document with an unparseable `as_of` cites `MARK_ASOF_UNPARSEABLE`; when its class is
required it also counts as stale and cites `MARK_STALE` and `NEEDS_REVIEW`. `FRESHNESS_OK` is cited when at least one
document has a band and none is in the warning band, stale or unparseable. If no document has a band, `FRESHNESS_OK`
is not cited and the freshness rule is `not_applicable`. When the claim that keys a parameter is missing, the class
has no band in that run: it contributes neither to `FRESHNESS_OK` nor to a warning (the missing claim is reported by
the required-claims rule).

**Reconciliation (FN-007).** When `net_assets_scope` is `share_class`: `abs(nav_per_unit * units_outstanding -
net_assets_total)` is at most `units_outstanding * 0.5 * 10^-d_nav + 0.5 * 10^-d_na`, where `d_nav` and `d_na`
are the decimals as written, computed in exact integers. When it does not hold, the three claims are in a
cross-check that failed and none of them is `consistent`.

**Lineage (FN-010).** `first` (no predecessor), `linked` (same subject, earlier date, within `gap_after_days`), `gap`
(earlier by more than `gap_after_days`: reported, no code), `restated` (same valuation date) and `broken`
(another `share_class_id`, or a predecessor dated after the current valuation date or whose valuation date does
not parse). `restated` and `broken` cite `NEEDS_REVIEW`. The outcome `not_evaluable` of the format, for a date claim
that is not the lineage date, cannot arise here, because `valuation_date` is both; the pack lists it with
`NEEDS_REVIEW`.

**Material change (FN-011).** Against the predecessor: `nav_per_unit` moved by at least `nav_move_bps` basis points of
the predecessor value; `units_outstanding` moved by at least `units_move_bps` basis points of the predecessor value;
or one of `calculating_party_class`, `valuation_method_basis`, `reporting_currency`, `nav_frequency` differs. When
both moves are material, the basis is the first in the pack's order. `MATERIAL_CHANGE_DETECTED` has severity `warn`,
so the status is at least `warning` (the catalog narrative says otherwise; recorded as a gap). Every comparison is
changed, unchanged or not evaluable (format section 11.13): a comparison applies when the claim has a value in this
run and was required in the run before, and it is not evaluable when the predecessor does not carry the value or, for
a move, carries one that is not a decimal. A comparison that is not evaluable cites `NEEDS_REVIEW` (`not_evaluable`)
with a context naming the claims, so the result is `review`, never a silent pass; it is never the basis of the
materiality, and with nothing material `material_change` is `null`.

**Method binding (FN-005).** `valuation_method_basis` is one of its listed values and is supported at `located` by a
document of class `fund_valuation_policy` or `administrator_nav_statement` or `independent_valuation_report`.

**Source conflicts (FN-006).** Every support entry of a key claim is compared with every entry that cites another
document, whatever their order; one pair that disagrees is a conflict. Two entries of one document are not compared
with each other, and an entry whose `found` does not agree with the declared value supports nothing. Conflicts are
reported and never resolved: the profile does not say which document is right.

## 7. Summaries

Written as declared bundle members at the root: `coverage_summary.json`, `lineage_summary.json`,
`verification_summary.json`, and `change_summary.json` for the second workflow.

- `coverage_status`: `incomplete` (a required class or claim missing), `blocked` (a review code), `ready_with_warnings` (only warn codes), `ready`.
- `readiness.status` is the verification status word; `verify_ready` means no required class or claim is missing; `publish_ready` means status `pass`.
- `continuity_status`: `first`, `linked`, `gap`, `restated`, `broken`.
- `policy_checks.rules` lists every rule with `rule_id`, `name`, `result` (`pass`, `warn`, `review`, `not_applicable`) and `codes`.
- `policy_surface` records the parameter set of the run, `{"parameter_set": "<id>"}`, and
  `parameter_set_changed`: `true` when the predecessor ran under another set, `false` when under the same, `null`
  without a predecessor. A change of set changes no rule outcome.
- `key_checks` has `structure` and `integrity` only; they are the issuer's statements about its own bundle, not outcomes of a verifier.
- `warnings` holds one short sentence per finding, without figures or names.
- `asset_id` is optional in the protocol schemas of the verification, change and lineage summaries and is not a
  member of the coverage summary; the profile neither requires nor defines it, and a producer may omit it.
- `mark_delta_k` is `null`. `mark_delta_pct` has four decimals.
- `materiality_basis` and `materiality_threshold` are present **only when `material_change` is true**; when the change
  is not material both are `null`. `material_change` is `null` when a comparison is not evaluable and nothing is
  material.
- The predecessor block carries no verdict and no documents, so these change-summary members are `null`:
  `verdict_previous`, `verdict_changed`, `evidence_count_delta`, `claims_coverage_delta`, `freshness_changes`.
  `evidence_added` and `evidence_removed` are empty arrays: empty there means unknown, not none.
- The order of the lists (`present_document_classes`, `class_posture`, `key_metrics`), the wording of `blockers`,
  `warnings` and `reason_context`, and the presence of `asset_id` are not normative.
- `mark_delta_pct`, `materiality_basis`, `fields_changed`, `mark_delta_k` and `parameter_set_changed` are private by default.
- `mark_*` members of the change summary refer to `nav_per_unit`; `materiality_threshold` is
  `{metric, threshold, unit, frequency}`.

## 8. Parameter sets and the basis of each number

Three sets, by category of fund. `nav_move_bps` is taken from CSSF Circular 24/856, point 35, by **analogy**: the
circular sets thresholds of NAV calculation error, not thresholds of change between two dates. With 100 basis points
a daily equity fund will often give `MATERIAL_CHANGE_DETECTED` for normal market moves; an expert in fund valuation
reads this before fund_nav is published. There is no set for reserved funds (point 35(d): the managers set the
threshold after an analysis, with a ceiling of 5 per cent never used as a default): a number there would be invented.
Every other number is an example without source, unchanged from the retired draft, and the horizon is derived from
the gap.

| Parameter | Unit | Keyed by | Meaning |
| --- | --- | --- | --- |
| `nav_dated_document_fresh_days` | days | `nav_frequency` | age of a document dated at the valuation date up to which it is fresh |
| `nav_dated_document_stale_days` | days | `nav_frequency` | age of a document dated at the valuation date above which it is stale |
| `fund_valuation_policy_fresh_days` | days | - | age of the valuation policy up to which it is fresh |
| `fund_valuation_policy_stale_days` | days | - | age of the valuation policy above which it is stale |
| `audited_financial_statements_fresh_days` | days | - | age of the audited statements up to which they are fresh |
| `audited_financial_statements_stale_days` | days | - | age of the audited statements above which they are stale |
| `independent_valuation_report_fresh_days` | days | - | age of the independent valuation report up to which it is fresh |
| `independent_valuation_report_stale_days` | days | - | age of the independent valuation report above which it is stale |
| `nav_move_bps` | bps | - | move of the NAV per unit, in basis points of the predecessor value, that is a material change |
| `units_move_bps` | bps | - | move of the units outstanding, in basis points of the predecessor value, that is a material change |
| `gap_after_days` | days | `nav_frequency` | distance between valuation dates above which the lineage is a gap |
| `verdict_horizon_days` | days | `nav_frequency` | days after the base date of an entry up to which its verdict is current |

### Set `money_market`: Money market funds

| Parameter | Unit | Value | Basis |
| --- | --- | --- | --- |
| `nav_dated_document_fresh_days` (by `nav_frequency`) | days | daily 5; weekly 10; monthly 45; quarterly 105 | `example_without_source` |
| `nav_dated_document_stale_days` (by `nav_frequency`) | days | daily 10; weekly 21; monthly 75; quarterly 150 | `example_without_source` |
| `fund_valuation_policy_fresh_days` | days | 400 | `example_without_source` |
| `fund_valuation_policy_stale_days` | days | 550 | `example_without_source` |
| `audited_financial_statements_fresh_days` | days | 460 | `example_without_source` |
| `audited_financial_statements_stale_days` | days | 640 | `example_without_source` |
| `independent_valuation_report_fresh_days` | days | 135 | `example_without_source` |
| `independent_valuation_report_stale_days` | days | 210 | `example_without_source` |
| `nav_move_bps` | bps | 20 | `analogy`: `cssf_24_856_point35`. The circular sets thresholds of NAV calculation error by category of fund; the number is used here as a threshold of change of the NAV per unit between two valuation dates. |
| `units_move_bps` | bps | 2000 | `example_without_source` |
| `gap_after_days` (by `nav_frequency`) | days | daily 7; weekly 14; monthly 45; quarterly 135 | `example_without_source` |
| `verdict_horizon_days` (by `nav_frequency`) | days | daily 7; weekly 14; monthly 45; quarterly 135 | `derived` from `gap_after_days`. Equal to gap_after_days of the same frequency: a verdict is stale when its successor would already be a gap. |

### Set `bond_mixed`: Bond and mixed funds

| Parameter | Unit | Value | Basis |
| --- | --- | --- | --- |
| `nav_dated_document_fresh_days` (by `nav_frequency`) | days | daily 5; weekly 10; monthly 45; quarterly 105 | `example_without_source` |
| `nav_dated_document_stale_days` (by `nav_frequency`) | days | daily 10; weekly 21; monthly 75; quarterly 150 | `example_without_source` |
| `fund_valuation_policy_fresh_days` | days | 400 | `example_without_source` |
| `fund_valuation_policy_stale_days` | days | 550 | `example_without_source` |
| `audited_financial_statements_fresh_days` | days | 460 | `example_without_source` |
| `audited_financial_statements_stale_days` | days | 640 | `example_without_source` |
| `independent_valuation_report_fresh_days` | days | 135 | `example_without_source` |
| `independent_valuation_report_stale_days` | days | 210 | `example_without_source` |
| `nav_move_bps` | bps | 50 | `analogy`: `cssf_24_856_point35`. The circular sets thresholds of NAV calculation error by category of fund; the number is used here as a threshold of change of the NAV per unit between two valuation dates. |
| `units_move_bps` | bps | 2000 | `example_without_source` |
| `gap_after_days` (by `nav_frequency`) | days | daily 7; weekly 14; monthly 45; quarterly 135 | `example_without_source` |
| `verdict_horizon_days` (by `nav_frequency`) | days | daily 7; weekly 14; monthly 45; quarterly 135 | `derived` from `gap_after_days`. Equal to gap_after_days of the same frequency: a verdict is stale when its successor would already be a gap. |

### Set `equity_other`: Equity funds and funds of other eligible assets

| Parameter | Unit | Value | Basis |
| --- | --- | --- | --- |
| `nav_dated_document_fresh_days` (by `nav_frequency`) | days | daily 5; weekly 10; monthly 45; quarterly 105 | `example_without_source` |
| `nav_dated_document_stale_days` (by `nav_frequency`) | days | daily 10; weekly 21; monthly 75; quarterly 150 | `example_without_source` |
| `fund_valuation_policy_fresh_days` | days | 400 | `example_without_source` |
| `fund_valuation_policy_stale_days` | days | 550 | `example_without_source` |
| `audited_financial_statements_fresh_days` | days | 460 | `example_without_source` |
| `audited_financial_statements_stale_days` | days | 640 | `example_without_source` |
| `independent_valuation_report_fresh_days` | days | 135 | `example_without_source` |
| `independent_valuation_report_stale_days` | days | 210 | `example_without_source` |
| `nav_move_bps` | bps | 100 | `analogy`: `cssf_24_856_point35`. The circular sets thresholds of NAV calculation error by category of fund; the number is used here as a threshold of change of the NAV per unit between two valuation dates. |
| `units_move_bps` | bps | 2000 | `example_without_source` |
| `gap_after_days` (by `nav_frequency`) | days | daily 7; weekly 14; monthly 45; quarterly 135 | `example_without_source` |
| `verdict_horizon_days` (by `nav_frequency`) | days | daily 7; weekly 14; monthly 45; quarterly 135 | `derived` from `gap_after_days`. Equal to gap_after_days of the same frequency: a verdict is stale when its successor would already be a gap. |

Sources:

| Source | Title | Locator | Nature | Jurisdiction | Consulted | Read in the primary text |
| --- | --- | --- | --- | --- | --- | --- |
| `cssf_24_856_point35` | CSSF Circular 24/856 | Point 35, Tables 1 to 3 | authority_guidance | LU | 2026-11-19 | yes |

- `cssf_24_856_point35`: https://cssf.lu/wp-content/uploads/CSSF24_856eng.pdf

## 9. What the profile never decides

- Whether a figure or fact is correct, fair or in line with any rule or standard; whether a ratio is high or low.
- Whether a document is genuine, or whether the extraction in the input is faithful to it.
- Whether a valuer, a lender or an administrator is independent, authorized or competent.
- Any legal or regulatory conclusion. A claim may transcribe what a document states; it never concludes from it.
- Whether the underlying assets exist, are held or are insured as stated.
- Which of two conflicting documents is right.

No number of a set is a limit on a value of the subject: the sets hold freshness bands, date windows, thresholds of
change and horizons only.

Reason codes are public and permanent in a registry entry. The verdict path contains no AI: evaluation is
a pure function of the pack and the input. Verification so far is internal and AI-assisted and is not an audit.

## 10. Limits

Every check reads transcriptions, not documents: an issuer who forges documents that agree with each other passes
every coherence rule. A set is chosen by the issuer: choosing the category with the widest threshold (`equity_other`
for a money market fund) is bound by the manifest, visible in the verification summary, and refused only by a relying
party that accepts the sets it expects.

The predecessor block is the issuer's own statement of the run before; the producer does not read the earlier bundle.
A block that omits a value a comparison needs, or states one that cannot be read, gives `review` (`not_evaluable`),
never an unchanged result. A holder of the earlier bundle can compare the block with it through `manifest_sha256`.

## 11. How the set is recorded, and the verdict horizon

The issuer names the set in `parameter_set` of the canonical input; there is no default, and an id that is not, byte
for byte, a set of this pack is refused (`parameter_set_unknown`). Under protocol 0.1 the receipt carries no member
for the set: `policy_pack_sha256` binds every set and its numbers, and `manifest_sha256` binds the canonical input that
names the set, so whoever holds the receipt and the bundle knows the pair (pack digest, set id). A reader of the public
entry sees neither under 0.1. The 0.1 verifiers do not read the set and do not apply a relying party's declaration of
accepted sets: under 0.1 that check is informative and belongs to the relying party's reader.

The verdict horizon is the parameter `verdict_horizon_days` (`verdict_horizon` of the pack). It is not a rule and
changes no verdict: a reader computes `stale_on` as the UTC date of the earlier of `effective_at` and `issued_at` plus
the horizon in days, and says `current` up to that date and `stale` after it.

## 12. Codes not raised

`MARK_OUTSIDE_RANGE`, `MARK_FAR_OUTSIDE_RANGE`, `MARK_NEAR_BOUNDARY`, `MARK_OFFSET_FROM_MIDPOINT` (no independent
reference range), `FRESHNESS_P1_TIMESTAMP_OOW`, `P1_TIMESTAMP_OUT_OF_WINDOW` (no authenticated P1 timestamp in
0.1), and every integrity, authorization, offline and vocabulary code, which belong to the verifier layers.

## 13. The subject reference and its salt

The salt of a subject is at least 256 bits drawn from a cryptographic generator of the system, never derived from the
subject reference, the issuer, a date or another identifier, and one per series of a subject. The protection against
enumeration depends on the salt, and a verifier cannot check that a salt is random. The salt is a secret of the
issuer: never in a summary, a log or an output, except in the opening (`subject_ref_opening.json`) when the issuer
decides to disclose it.

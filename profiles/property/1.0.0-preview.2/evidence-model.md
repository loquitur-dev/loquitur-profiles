# Evidence model: property

Profile `loquitur.profile.property`, policy `loquitur.policy.property`, release 1.0.0-preview.2.

Released as a reference preview while the protocol is in preview Alpha. 1.0.0-preview.2 is a preview label: the rules are not validated.
Every number in this pack states its basis. A number marked example_without_source is an example parameter: it is not an industry standard and not advice.

In this document "profile" means only the vertical rulebook. The other uses of the word in the 0.1.0
specification are written in full: conformance profile, capability profile, disclosure profile.

The format of the pack is `loquitur.policy_pack.v2`, described in `docs/design/01-profile-format.md` of the
repository: the arithmetic (exact integers, half a unit of the written precision, rounding to the nearest only, no
conversion of currency or unit), the conditions (`required_when`, fail closed), the date rules, the fifteen rule
kinds and the input schema are defined there and apply here unchanged.

The rules of this profile have one implementation, the reference producer; the verifiers do not rerun them. The
rule vectors of the repository (`tests/rule-vectors/`) are written for a second evaluator.

## 1. Scope

The subject is one real property: a stated value of it at a valuation date, the totals of its rent roll at a reporting
date, and, when it carries debt, the outstanding balance at a date, as stated by the parties that produced them, with
the documents that support what the issuer declares. The profile never says that a figure or a fact is correct, and
never that a loan-to-value ratio or an occupancy is high or low. A `PASS` means: the required claims are declared, the
required documents are present, dated and fresh, every required claim is traced to a place in a document, the
declared ratios follow from the totals they are computed from within the written precision, and nothing in the bundle
contradicts it.

Workflows: `property_pre_listing` (first body of evidence, no predecessor) and `property_review` (a later report,
predecessor required: a revaluation, or a periodic monthly or quarterly update that reuses the valuation while it is
fresh).

## 2. Claims

| Claim | Value type | Allowed values or range | Key | Mark field | Required | May be supported by |
| --- | --- | --- | --- | --- | --- | --- |
| `property_ref` | string | - | yes | no | always | `title_extract`, `valuation_report` |
| `property_use_class` | enum | `residential`, `commercial`, `mixed`, `land`, `other_disclosed` | yes | no | always | `valuation_report` |
| `area_sqm` | decimal | not negative | yes | no | always | `valuation_report`, `title_extract` |
| `valuation_date` | date | - | yes | yes | always | `valuation_report` |
| `report_date` | date | - | yes | no | always | `valuation_report` |
| `basis_of_value` | enum | `market_value`, `market_rent`, `fair_value`, `investment_value`, `other_disclosed` | yes | no | always | `valuation_report` |
| `special_assumptions_noted` | enum | `yes`, `no` | yes | no | always | `valuation_report` |
| `material_uncertainty_noted` | enum | `yes`, `no` | yes | no | always | `valuation_report` |
| `reporting_currency` | currency | - | yes | yes | always | `valuation_report` |
| `appraised_value` | decimal | not negative | yes | yes | always | `valuation_report`, `financial_analysis` |
| `valuation_method_basis` | enum | `market`, `income`, `cost`, `multiple`, `other_disclosed` | yes | yes | always | `valuation_report` |
| `valuer_class` | enum | `external_valuer`, `internal_valuer`, `other_disclosed` | yes | no | always | `valuation_report` |
| `encumbrances_noted` | enum | `yes`, `no` | yes | no | always | `title_extract` |
| `reporting_date` | date | - | yes | no | when `property_use_class` not in `land` | `rent_roll` |
| `occupancy_basis` | enum | `area`, `units`, `erv`, `other_disclosed` | yes | no | when `property_use_class` not in `land` | `rent_roll` |
| `occupancy_bps` | integer_string | 0 to 10000 | yes | no | when `property_use_class` not in `land` | `rent_roll` |
| `rent_roll_area_unit` | enum | `sqm`, `sqft` | yes | no | when `property_use_class` not in `land` and `occupancy_basis` in `area` | `rent_roll` |
| `lettable_area` | decimal | not negative | yes | no | when `property_use_class` not in `land` and `occupancy_basis` in `area` | `rent_roll` |
| `let_area` | decimal | not negative | yes | no | when `property_use_class` not in `land` and `occupancy_basis` in `area` | `rent_roll` |
| `units_total` | integer_string | 0 to no upper bound | yes | no | when `property_use_class` not in `land` and `occupancy_basis` in `units` | `rent_roll` |
| `units_let` | integer_string | 0 to no upper bound | yes | no | when `property_use_class` not in `land` and `occupancy_basis` in `units` | `rent_roll` |
| `debt_present` | enum | `yes`, `no` | no (a declaration) | no | always | - |
| `outstanding_debt` | decimal | not negative | yes | no | when `debt_present` in `yes` | `debt_statement` |
| `debt_currency` | currency | - | yes | no | when `debt_present` in `yes` | `debt_statement` |
| `debt_as_of` | date | - | yes | no | when `debt_present` in `yes` | `debt_statement` |
| `ltv_bps` | integer_string | 0 to no upper bound | yes | no | when `debt_present` in `yes` | `debt_statement`, `financial_analysis` |
| `ltv_basis` | enum | `gross_secured`, `other_disclosed` | yes | no | when `debt_present` in `yes` | `debt_statement`, `financial_analysis` |
| `debt_secured_on_property` | enum | `yes`, `no` | yes | no | when `debt_present` in `yes` | `debt_statement` |

- `property_ref` is the identifier of the property in the supporting register. `area_sqm` is the area of the
  valuation report or the extract and is never compared with the rent roll areas, which are measured on other bases.
- `report_date`, `basis_of_value`, `special_assumptions_noted` and `material_uncertainty_noted` transcribe the
  valuation report. The names of `basis_of_value` follow the bases of value of the valuation standards and of
  IFRS 13 by name only; the list is not confirmed against their primary texts.
- `valuation_method_basis` is the approach the report states (the market, income and cost approaches of IVS 103, or
  several), a transcription, not an assessment of the method. `valuer_class` is the status of the valuer the report
  states (external or internal); independence stays outside the profile.
- `encumbrances_noted` is what the extract of the register of rights notes at its date (title and charges), not a
  reading of the cadastral survey and not a legal conclusion.
- `occupancy_bps` is the occupancy on its declared basis, `occupancy_basis`: `area` (let area over lettable area, the
  vacancy definition (42) of ESRB/2016/14 by area), `units` (let units over units), `erv` (estimated rental value) or
  `other_disclosed`. The rent roll totals are `lettable_area`, `let_area` (in `rent_roll_area_unit`, never converted),
  `units_total` and `units_let`. No row of the rent roll is a claim.
- `debt_present` is the issuer's declaration; no document supports the absence of debt. `outstanding_debt` is in
  `debt_currency` at `debt_as_of`. `ltv_bps` is the declared loan to value on its basis `ltv_basis`; `gross_secured`
  is the loans charged on the property at the reference date over the current value (ESRB/2016/14 definition (7),
  LTV-C); above 10000 is possible. `debt_secured_on_property` is what the lender's statement says.

## 3. Canonical input

`canonical_input.json` has `schema_version` `loquitur.property.input.v2`, `workflow`, `evaluation_clock` (an
instant `YYYY-MM-DDTHH:MM:SSZ`, equal to the receipt's `verified_at`), `parameter_set`, `subject` (`scheme`, `id`),
`claims`, `documents` and `predecessor`, and is valid against `input.schema.json` of this release, whose digest the
pack pins (`input_contract.input_schema_sha256`).

- A claim is `{value, support}`; a missing claim is an absent member. `value` of a numeric claim is a decimal string
  with its stated precision. `support` entries are `{document, locator, found}`: a key of `documents`, a place in it,
  and the value as written there.
- `documents` maps each portable member name to `{class, as_of}`; it is the evidence index.
- **Value types**: `string` (1 to 512 characters, not only whitespace), `date` (a calendar date `YYYY-MM-DD`),
  `currency` (three upper-case ASCII letters), `decimal` (`^-?[0-9]{1,18}(\.[0-9]{1,12})?$`, without the minus for a
  claim that is not negative; leading zeros accepted), `integer_string` (`^(0|[1-9][0-9]{0,8})$`, leading zeros
  refused, within the claim's range), `enum` (one of the listed values). ASCII digits only.
- A value that is not of its value type is refused as `input_value_type`: a malformed input is not evidence a
  rule can judge. The one exception is the method claim (`valuation_method_basis`): a value outside its listed values
  is a finding of the method binding rule, not a refusal. A `parameter_set` that is not a set of this pack is refused
  as `parameter_set_unknown`; a document class that is not a class of this pack as `document_class_unknown`; any
  other violation of the schema as `input_shape`.
- **Claims read by role.** Date: `valuation_date`. Method: `valuation_method_basis`. Identity: `property_ref`. Mark:
  `appraised_value`. Lineage date: `reporting_date`, or `valuation_date` when the use is `land` (the first of
  `reporting_date`, `valuation_date` that is required in the run).
- **Workflows that take a predecessor:** `property_review`. Any other workflow with a predecessor is refused.
- `subject.scheme` is `cadastral_ref` or `issuer_property_ref`. A `cadastral_ref` is `jurisdiction:local[#unit]`
  with the table of jurisdictions version 1: `ES` (the referencia catastral, 20 upper-case letters and digits;
  the check characters are not checked) and `IT` (`comune/sezione/foglio/particella[#subalterno]`, numeric
  components without leading zeros, an empty section kept as an empty position, as in `IT:A058//12/345#6`; this
  layout is to be confirmed against a primary text). A jurisdiction without a row is refused; the issuer then uses
  `issuer_property_ref`. A `cadastral_ref` identifies a property and does not prove title. An issuer must not use
  `cadastral_ref` with the disclosure profile `minimal_public` for a property of a natural person without its own
  assessment; for such cases `issuer_property_ref` is preferred.
- `predecessor` is `null` for the first workflow. For the second it holds `bundle_id`, `snapshot_seq`,
  `valuation_date`, `reporting_date` (or `null`), `parameter_set`, `manifest_sha256` and the previous plain values of
  the claims. The current `snapshot_seq` is `predecessor.snapshot_seq + 1`, and `1` when `predecessor` is `null`.
  When the previous values also carry `valuation_date` or `reporting_date`, each equals the header member of the same
  name; a block that states two values for one date is refused as `input_shape`.
- The whole input is committed (`p1.json` has no `ik`).

The profile checks that `found` agrees with the declared value and that the cited document is present,
declared, of an allowed class and correctly dated. It does not read the document.

## 4. Document classes

| Class | Required in | Condition | Recommended in | Date rules | Freshness parameters |
| --- | --- | --- | --- | --- | --- |
| `valuation_report` | `property_pre_listing`, `property_review` | - | - | `equals_claim` `valuation_date` | `valuation_report_fresh_days` / `valuation_report_stale_days` |
| `title_extract` | `property_pre_listing`, `property_review` | - | - | `not_after_clock` | `title_extract_fresh_days` / `title_extract_stale_days` |
| `rent_roll` | `property_pre_listing`, `property_review` | `property_use_class` not in `land` | - | `equals_claim` `reporting_date`; `not_after_clock`; `within_days_before_claim` `valuation_date`, `rent_roll_window_days` (in `property_pre_listing` only) | `rent_roll_fresh_days` / `rent_roll_stale_days` |
| `debt_statement` | `property_pre_listing`, `property_review` | `debt_present` in `yes` | - | `equals_claim` `debt_as_of`; `not_before_claim` `valuation_date`; `not_after_clock` | `debt_statement_fresh_days` / `debt_statement_stale_days` |
| `financial_analysis` | - | - | `property_pre_listing`, `property_review` | `not_after_clock` | `financial_analysis_fresh_days` / `financial_analysis_stale_days` |
| `compliance_certificate` | - | - | `property_pre_listing`, `property_review` | none | no band |
| `insurance_schedule` | - | - | `property_pre_listing`, `property_review` | none | no band |

A class with a condition is required in the run when the workflow is in its required list and the condition holds; a
condition whose claim is missing holds (fail closed). `rent_roll` replaces the `occupancy_report` of the retired
draft. The debt statement may not predate the valuation: a debt of an earlier date is never divided by a newer value.
In `property_pre_listing` the rent roll is dated within `rent_roll_window_days` before the valuation date.
`compliance_certificate` and `insurance_schedule` have no band: their validity is their own.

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

A rule never raises a code for a claim the first rule reported missing: a rule with a missing operand is
`not_applicable`. Codes are those of the reason-code catalog 2.0.0 (`loquitur.reason_codes.v1`). The profile never
cites a code of severity `fail`. The rules that feed the support scale run first, in the order of the format; the
trace keeps the order below.

| Rule | Name | Kind | Workflows | Condition | Outcome: codes cited |
| --- | --- | --- | --- | --- | --- |
| PR-001 | `required_claims` | `required_claims` | `property_pre_listing`, `property_review` | Every required claim has a value; a later workflow has a predecessor block. | ok: `REQUIRED_CLAIMS_PRESENT`; missing: `MISSING_REQUIRED_INPUTS`; mark_field_missing: `MISSING_REQUIRED_INPUTS`, `MISSING_MARK_FIELDS` |
| PR-002 | `valuation_date_coherence` | `date_coherence` | `property_pre_listing`, `property_review` | The date claims listed and every document as-of date are not after the evaluation clock. | violated: `NEEDS_REVIEW` |
| PR-003 | `required_evidence` | `required_evidence` | `property_pre_listing`, `property_review` | Every effective required document class has at least one document. | ok: `REQUIRED_EVIDENCE_PRESENT`; missing: `NEEDS_REVIEW` |
| PR-004 | `support_level` | `support_level` | `property_pre_listing`, `property_review` | Every required key claim with a value reaches at least the located level. | below_located: `UNSUPPORTED_KEY_CLAIM` |
| PR-005 | `method_binding` | `method_binding` | `property_pre_listing`, `property_review` | The valuation approach is a listed approach and is located in the valuation report. | unbound: `METHOD_BINDING_MISSING` |
| PR-006 | `source_conflicts` | `source_conflicts` | `property_pre_listing`, `property_review` | Sources of one claim in different documents agree. | conflict: `CONFLICTING_EVIDENCE_DETECTED` |
| PR-007 | `freshness` | `freshness` | `property_pre_listing`, `property_review` | Each classified document is inside the fresh band of its class in the selected parameter set. | ok: `FRESHNESS_OK`; warning_band: `FRESHNESS_WARNING`; stale: `MARK_STALE`; stale_required_class: `MARK_STALE`, `NEEDS_REVIEW`; asof_unparseable: `MARK_ASOF_UNPARSEABLE`; asof_unparseable_required_class: `MARK_ASOF_UNPARSEABLE`, `MARK_STALE`, `NEEDS_REVIEW` |
| PR-008 | `inventory` | `inventory` | `property_pre_listing`, `property_review` | Every bundle member is a classified document or an exempt name. | unclassified: `POLICY_BUNDLE_EXTRA_FILES` |
| PR-009 | `lineage` | `lineage` | `property_review` | The predecessor is the same property, earlier by reporting date, with a valuation not older than its own. | restated: `NEEDS_REVIEW`; broken: `NEEDS_REVIEW`; not_evaluable: `NEEDS_REVIEW` |
| PR-010 | `material_change` | `material_change` | `property_review` | A tracked claim moved by at least its threshold or a structural claim differs from the predecessor. | material: `MATERIAL_CHANGE_DETECTED`; not_evaluable: `NEEDS_REVIEW` |
| PR-011 | `rent_roll_totals` | `part_of_whole` | `property_pre_listing`, `property_review` | In the rent roll totals no part exceeds its whole. | violated: `NEEDS_REVIEW` |
| PR-012 | `occupancy_from_rent_roll` | `ratio_consistency` | `property_pre_listing`, `property_review` | The declared occupancy follows from the rent roll totals of its basis within the stated precisions. | mismatch: `NEEDS_REVIEW`; undetermined: `NEEDS_REVIEW` |
| PR-013 | `loan_to_value_from_debt` | `ratio_consistency` | `property_pre_listing`, `property_review` | The declared loan to value follows from the outstanding debt over the appraised value within the stated precisions, in one currency. | mismatch: `NEEDS_REVIEW`; undetermined: `NEEDS_REVIEW`; currency_mismatch: `NEEDS_REVIEW` |
| PR-014 | `no_debt_evidence_without_debt` | `conditional_exclusion` | `property_pre_listing`, `property_review` | When no debt is declared, no debt claim has a value and no debt statement is in the bundle. | present_when_excluded: `CONFLICTING_EVIDENCE_DETECTED` |
| PR-015 | `charged_debt_against_extract` | `claim_conflict` | `property_pre_listing`, `property_review` | Debt charged on the property is not stated against an extract that notes no charge. | conflict: `CONFLICTING_EVIDENCE_DETECTED` |

**Freshness.** The age of a document is the whole days from its `as_of` to the date of the evaluation
clock. The bands are the values of the class's fresh and stale parameters in the selected set. Age up to fresh:
fresh. Above fresh and up to stale: warning band. Above stale: stale; when the class is required in the run,
`NEEDS_REVIEW` is cited too. A document with an unparseable `as_of` cites `MARK_ASOF_UNPARSEABLE`; when its class is
required it also counts as stale and cites `MARK_STALE` and `NEEDS_REVIEW`. `FRESHNESS_OK` is cited when at least one
document has a band and none is in the warning band, stale or unparseable. If no document has a band, `FRESHNESS_OK`
is not cited and the freshness rule is `not_applicable`. When the claim that keys a parameter is missing, the class
has no band in that run: it contributes neither to `FRESHNESS_OK` nor to a warning (the missing claim is reported by
the required-claims rule).

**Lineage (PR-009).** `first` (no predecessor); `broken` (another `property_ref`, a predecessor whose lineage date is
`null`, does not parse or is after the current one, or a current `valuation_date` before the predecessor's: a
valuation older than the one already used); `restated` (the same lineage date); `gap` (lineage dates more than
`gap_after_days` apart: reported, no code); `linked` otherwise, including the same `valuation_date` with a later
`reporting_date`. `restated` and `broken` cite `NEEDS_REVIEW`. When the lineage date is `reporting_date` and the
predecessor's `valuation_date` does not parse, the comparison of the two valuation dates is not evaluable: it is not a
reason for `broken`, the status follows the reporting dates, and the rule cites `NEEDS_REVIEW` (`not_evaluable`).

**Material change (PR-010).** Against the predecessor: `appraised_value` moved by at least `value_move_bps` basis
points of the predecessor value (`bps_of_predecessor`: `|now - before| * 10000 >= threshold * |before|`; with a
predecessor of zero any change is material); `occupancy_bps` moved by at least `occupancy_move_points` and `ltv_bps` by
at least `ltv_move_points`, each the absolute difference of the two values (`difference`), which are already basis
points, so the move is in points: from `"5000"` to `"4400"` is 600 points; or a structural claim differs: `property_use_class`, `valuation_method_basis`, `valuer_class`, `reporting_currency`, `encumbrances_noted`, `area_sqm`, `basis_of_value`, `special_assumptions_noted`, `material_uncertainty_noted`, `occupancy_basis`, `rent_roll_area_unit`, `debt_present`, `debt_currency`, `ltv_basis`, `debt_secured_on_property` (a decimal beyond
agreement). When several moves are material, the basis is the first in the pack's order; a structural change is the
basis only when no move is material. `MATERIAL_CHANGE_DETECTED` has severity `warn`, so the status is at least
`warning` (the catalog narrative says otherwise; recorded as a gap). In the change summary a move in basis points of
the predecessor is `{claim_type, delta_bps}` with the metric `<claim>_delta_bps` and the unit `bps`; a move in points
is `{claim_type, delta_points}` with the metric `occupancy_points` or `ltv_points` and the unit `points`; a structural
change is `{claim_type}` with the metric `structural_change`. `delta_bps` and `delta_points` are rounded down.
Every comparison is changed, unchanged or not evaluable (format section 11.13). A move or a structural claim is
compared when it has a value in this run and was required in the run before, read from the predecessor's values with
the conditions of section 2, failing closed; a claim the run before did not require and does not carry is newly
applicable and not compared (a debt declared for the first time is the structural change of `debt_present`). A
comparison is not evaluable when the predecessor does not carry the value, or, for a move or a decimal, carries one
that is not a decimal. It cites `NEEDS_REVIEW` (`not_evaluable`) with a context naming the claims, so the result is
`review`, never a silent pass; it is never the basis of the materiality, and with nothing material
`material_change` is `null`.

**Rent roll totals (PR-011).** `let_area` does not exceed `lettable_area` beyond the half units of the written
precision (`part - h <= whole + h`), and `units_let` does not exceed `units_total` (exact counts, no half unit). A
constraint with a missing operand is skipped.

**Occupancy (PR-012).** `occupancy_bps` (as written: a half unit of 0.5 bps) agrees with the ratio of the totals of
its basis: `area`, `let_area` over `lettable_area`; `units`, `units_let` over `units_total`; `erv` and
`other_disclosed` are not reconcilable with the totals, so the rule is `not_applicable` and the claim stays
`located`. The rule passes when the interval of ratios compatible with the written totals meets the interval of the
declared value (rounding to the nearest; truncation is not admitted); a denominator not distinguishable from zero is
`undetermined`. Examples: `750.00` over `1000.00` gives 7500, which passes, and 7499 or 7505 do not; one unit let of
three gives 3333, and 3334 does not.

**Loan to value (PR-013).** When `ltv_basis` is `gross_secured`, `ltv_bps` agrees with `outstanding_debt` over
`appraised_value` in the same way, with `debt_currency` equal to `reporting_currency` (otherwise `currency_mismatch`:
no conversion, ever). Examples: debt `650000.00` over `1000000.00` gives 6500; debt `650050.00` gives exactly 6500.5,
so 6500 and 6501 both pass; debt `650060.00` admits 6501, not 6500. There is no cap: 12000 that follows from its
operands passes.

**Debt evidence without debt (PR-014).** When `debt_present` is `no`, no debt claim (`outstanding_debt`, `debt_currency`, `debt_as_of`, `ltv_bps`, `ltv_basis`, `debt_secured_on_property`) has a value and no
`debt_statement` is in the bundle; otherwise `CONFLICTING_EVIDENCE_DETECTED`. With the conditions of sections 2 and 4:
`yes` with the statement and the claims gives no code; `yes` without the statement gives `NEEDS_REVIEW` (PR-003);
`yes` without `outstanding_debt` gives `MISSING_REQUIRED_INPUTS` (PR-001); `debt_present` missing makes every debt
claim and the statement required.

**Charged debt against the extract (PR-015).** `debt_secured_on_property` `yes` with `encumbrances_noted` `no` is a
conflict, reported and never resolved. Only this direction is checked: a debt that is not declared while the register
notes a mortgage is not detected in this release (section 10).

**Method binding (PR-005).** `valuation_method_basis` is one of its listed values and is supported at `located` by a
document of class `valuation_report`.

**Source conflicts (PR-006).** Every support entry of a key claim is compared with every entry that cites another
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
- `mark_*` members of the change summary refer to `appraised_value`.

## 8. Parameter sets and the basis of each number

The sets are by reporting cadence: the cadence is the basis of the set, chosen by the issuer in the canonical input
and accepted, or not, by a relying party. Every set gives every parameter a value and a basis: `sourced` (the number
appears in the source for the same quantity), `derived` (computed from a quantity that has a source, by the rule
written), `analogy` (the source measures a different quantity) or `example_without_source` (no source found; a number
chosen as an example). Every `stale` band, the title extract, the financial analysis, the three thresholds of change
and `gap_after_days` are examples without source. With the annual cycle the fresh band of the valuation is 366 days,
the longest calendar year: a regular annual valuation would otherwise be in the warning band for half of each year.
The sources set a frequency, at least once a year, not an age of a report, so the band is derived from them: Article
74(2) for the assets of open-ended funds, INREV PV06 as practice, and Article 208(3)(a) of the CRR for monitoring the
value of commercial property only (every three years for residential property), which the profile applies to every
use. The fresh bands of the rent roll and of the debt statement are the longest calendar period of the set's cadence;
ESRB/2016/14 recommends quarterly indicators, so the quarterly band is derived from it and the monthly, half-yearly
and yearly bands are by analogy.

| Parameter | Unit | Keyed by | Meaning |
| --- | --- | --- | --- |
| `valuation_report_fresh_days` | days | - | age of the valuation report up to which it is fresh |
| `valuation_report_stale_days` | days | - | age of the valuation report above which it is stale |
| `title_extract_fresh_days` | days | - | age of the title extract up to which it is fresh |
| `title_extract_stale_days` | days | - | age of the title extract above which it is stale |
| `rent_roll_fresh_days` | days | - | age of the rent roll up to which it is fresh |
| `rent_roll_stale_days` | days | - | age of the rent roll above which it is stale |
| `rent_roll_window_days` | days | - | days before the valuation date within which a pre-listing rent roll is dated |
| `debt_statement_fresh_days` | days | - | age of the debt statement up to which it is fresh |
| `debt_statement_stale_days` | days | - | age of the debt statement above which it is stale |
| `financial_analysis_fresh_days` | days | - | age of the financial analysis up to which it is fresh |
| `financial_analysis_stale_days` | days | - | age of the financial analysis above which it is stale |
| `value_move_bps` | bps | - | move of the appraised value, in basis points of the predecessor value, that is a material change |
| `occupancy_move_points` | points | - | move of the occupancy, in points of occupancy, that is a material change |
| `ltv_move_points` | points | - | move of the loan to value, in points, that is a material change |
| `gap_after_days` | days | - | distance between reporting dates above which the lineage is a gap |
| `verdict_horizon_days` | days | - | days after the base date of an entry up to which its verdict is current |

### Set `monthly_reporting`: Annual valuation cycle, monthly reporting

| Parameter | Unit | Value | Basis |
| --- | --- | --- | --- |
| `valuation_report_fresh_days` | days | 366 | `derived`: `aifmd_dr_231_2013_art74_2`, `inrev_pv06`, `crr_575_2013_art208_3`. At least once a year, the frequency the sources set for a valuation or, in Article 208(3)(a), for monitoring the value of commercial property, read as the longest calendar year, 366 days. |
| `valuation_report_stale_days` | days | 455 | `example_without_source` |
| `title_extract_fresh_days` | days | 90 | `example_without_source` |
| `title_extract_stale_days` | days | 180 | `example_without_source` |
| `rent_roll_fresh_days` | days | 31 | `analogy`: `esrb_2016_14`. The source recommends quarterly indicators; the rent roll goes with each report of this set, so it is fresh for the longest calendar period of its cadence, a month of 31 days. |
| `rent_roll_stale_days` | days | 45 | `example_without_source` |
| `rent_roll_window_days` | days | 30 | `sourced`: `freddie_mac_appraisal_checklist_item10` |
| `debt_statement_fresh_days` | days | 31 | `analogy`: `esrb_2016_14`. The source recommends quarterly indicators; the debt statement goes with each report of this set, so it is fresh for the longest calendar period of its cadence, a month of 31 days. |
| `debt_statement_stale_days` | days | 45 | `example_without_source` |
| `financial_analysis_fresh_days` | days | 120 | `example_without_source` |
| `financial_analysis_stale_days` | days | 210 | `example_without_source` |
| `value_move_bps` | bps | 500 | `example_without_source` |
| `occupancy_move_points` | points | 1000 | `example_without_source` |
| `ltv_move_points` | points | 500 | `example_without_source` |
| `gap_after_days` | days | 45 | `example_without_source` |
| `verdict_horizon_days` | days | 45 | `derived` from `gap_after_days`. Equal to gap_after_days: a verdict is stale when its successor would already be a gap. |

### Set `quarterly_reporting`: Annual valuation cycle, quarterly reporting

| Parameter | Unit | Value | Basis |
| --- | --- | --- | --- |
| `valuation_report_fresh_days` | days | 366 | `derived`: `aifmd_dr_231_2013_art74_2`, `inrev_pv06`, `crr_575_2013_art208_3`. At least once a year, the frequency the sources set for a valuation or, in Article 208(3)(a), for monitoring the value of commercial property, read as the longest calendar year, 366 days. |
| `valuation_report_stale_days` | days | 455 | `example_without_source` |
| `title_extract_fresh_days` | days | 90 | `example_without_source` |
| `title_extract_stale_days` | days | 180 | `example_without_source` |
| `rent_roll_fresh_days` | days | 92 | `derived`: `esrb_2016_14`. The rent roll goes with each quarterly report, the cadence of the indicators of the source, so it is fresh for the longest calendar quarter, 92 days. |
| `rent_roll_stale_days` | days | 135 | `example_without_source` |
| `rent_roll_window_days` | days | 30 | `sourced`: `freddie_mac_appraisal_checklist_item10` |
| `debt_statement_fresh_days` | days | 92 | `derived`: `esrb_2016_14`. The debt statement goes with each quarterly report, the cadence of the indicators of the source, so it is fresh for the longest calendar quarter, 92 days. |
| `debt_statement_stale_days` | days | 135 | `example_without_source` |
| `financial_analysis_fresh_days` | days | 120 | `example_without_source` |
| `financial_analysis_stale_days` | days | 210 | `example_without_source` |
| `value_move_bps` | bps | 500 | `example_without_source` |
| `occupancy_move_points` | points | 1000 | `example_without_source` |
| `ltv_move_points` | points | 500 | `example_without_source` |
| `gap_after_days` | days | 135 | `example_without_source` |
| `verdict_horizon_days` | days | 135 | `derived` from `gap_after_days`. Equal to gap_after_days: a verdict is stale when its successor would already be a gap. |

### Set `semiannual_reporting`: Annual valuation cycle, semiannual reporting

| Parameter | Unit | Value | Basis |
| --- | --- | --- | --- |
| `valuation_report_fresh_days` | days | 366 | `derived`: `aifmd_dr_231_2013_art74_2`, `inrev_pv06`, `crr_575_2013_art208_3`. At least once a year, the frequency the sources set for a valuation or, in Article 208(3)(a), for monitoring the value of commercial property, read as the longest calendar year, 366 days. |
| `valuation_report_stale_days` | days | 455 | `example_without_source` |
| `title_extract_fresh_days` | days | 90 | `example_without_source` |
| `title_extract_stale_days` | days | 180 | `example_without_source` |
| `rent_roll_fresh_days` | days | 184 | `analogy`: `esrb_2016_14`. The source recommends quarterly indicators; the rent roll goes with each report of this set, so it is fresh for the longest calendar period of its cadence, a half year of 184 days. |
| `rent_roll_stale_days` | days | 200 | `example_without_source` |
| `rent_roll_window_days` | days | 30 | `sourced`: `freddie_mac_appraisal_checklist_item10` |
| `debt_statement_fresh_days` | days | 184 | `analogy`: `esrb_2016_14`. The source recommends quarterly indicators; the debt statement goes with each report of this set, so it is fresh for the longest calendar period of its cadence, a half year of 184 days. |
| `debt_statement_stale_days` | days | 200 | `example_without_source` |
| `financial_analysis_fresh_days` | days | 120 | `example_without_source` |
| `financial_analysis_stale_days` | days | 210 | `example_without_source` |
| `value_move_bps` | bps | 500 | `example_without_source` |
| `occupancy_move_points` | points | 1000 | `example_without_source` |
| `ltv_move_points` | points | 500 | `example_without_source` |
| `gap_after_days` | days | 200 | `example_without_source` |
| `verdict_horizon_days` | days | 200 | `derived` from `gap_after_days`. Equal to gap_after_days: a verdict is stale when its successor would already be a gap. |

### Set `annual_reporting`: Annual valuation cycle, annual reporting

| Parameter | Unit | Value | Basis |
| --- | --- | --- | --- |
| `valuation_report_fresh_days` | days | 366 | `derived`: `aifmd_dr_231_2013_art74_2`, `inrev_pv06`, `crr_575_2013_art208_3`. At least once a year, the frequency the sources set for a valuation or, in Article 208(3)(a), for monitoring the value of commercial property, read as the longest calendar year, 366 days. |
| `valuation_report_stale_days` | days | 455 | `example_without_source` |
| `title_extract_fresh_days` | days | 90 | `example_without_source` |
| `title_extract_stale_days` | days | 180 | `example_without_source` |
| `rent_roll_fresh_days` | days | 366 | `analogy`: `esrb_2016_14`. The source recommends quarterly indicators; the rent roll goes with each report of this set, so it is fresh for the longest calendar period of its cadence, a year of 366 days. |
| `rent_roll_stale_days` | days | 400 | `example_without_source` |
| `rent_roll_window_days` | days | 30 | `sourced`: `freddie_mac_appraisal_checklist_item10` |
| `debt_statement_fresh_days` | days | 366 | `analogy`: `esrb_2016_14`. The source recommends quarterly indicators; the debt statement goes with each report of this set, so it is fresh for the longest calendar period of its cadence, a year of 366 days. |
| `debt_statement_stale_days` | days | 400 | `example_without_source` |
| `financial_analysis_fresh_days` | days | 120 | `example_without_source` |
| `financial_analysis_stale_days` | days | 210 | `example_without_source` |
| `value_move_bps` | bps | 500 | `example_without_source` |
| `occupancy_move_points` | points | 1000 | `example_without_source` |
| `ltv_move_points` | points | 500 | `example_without_source` |
| `gap_after_days` | days | 400 | `example_without_source` |
| `verdict_horizon_days` | days | 400 | `derived` from `gap_after_days`. Equal to gap_after_days: a verdict is stale when its successor would already be a gap. |

Sources:

| Source | Title | Locator | Nature | Jurisdiction | Consulted | Read in the primary text |
| --- | --- | --- | --- | --- | --- | --- |
| `aifmd_dr_231_2013_art74_2` | Commission Delegated Regulation (EU) No 231/2013 | Article 74(2) | regulation | EU | 2026-11-19 | yes |
| `inrev_pv06` | INREV Guidelines, Property Valuation (2014); the current version is not confirmed | PV06 | industry_practice | EU | 2026-11-19 | no |
| `crr_575_2013_art208_3` | Regulation (EU) No 575/2013, text of 28 December 2020 (before CRR3) | Article 208(3)(a) | regulation | EU | 2026-11-19 | yes |
| `esrb_2016_14` | Recommendation of the European Systemic Risk Board on closing real estate data gaps (ESRB/2016/14) | Definitions (7) and (42); quarterly commercial real estate indicators | authority_guidance | EU | 2026-11-19 | yes |
| `freddie_mac_appraisal_checklist_item10` | Freddie Mac Multifamily, Underwriting Appraisal Checklist (02/2026) | Item 10 | industry_practice | US | 2026-11-19 | yes |

- `aifmd_dr_231_2013_art74_2`: https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32013R0231
- `inrev_pv06`: https://www.inrev.org/system/files/2023-01/Appendix%204%20-%20INREV%20Property%20Valuation%202014.pdf
- `crr_575_2013_art208_3`: https://www.legislation.gov.uk/eur/2013/575/article/208/2020-12-28
- `esrb_2016_14`: https://www.esrb.europa.eu/pub/pdf/recommendations/ESRB_2016_14.en.pdf
- `freddie_mac_appraisal_checklist_item10`: https://mf.freddiemac.com/docs/mf_underwriting_appraisal_checklist.pdf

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

## 10. Threats and limits

The main adversary is the issuer who wants a `PASS`, or a weaker verdict than its evidence would give. Every check
reads transcriptions, not documents: an issuer who forges documents that agree with each other passes every coherence
rule; authenticity at the origin (signed statements of a lender, a manager, a valuer) is the answer, not the profile.

- A set is chosen by the issuer: the choice is bound by the manifest and visible in the verification summary; a
  relying party accepts only the sets it expects. Alternating sets between updates shows as `parameter_set_changed`.
- Writing fewer digits widens the tolerance by half a unit of the written digit only, and `found` must agree with the
  document at the coarser precision; areas written as `1` and `3` admit every occupancy from 1428 to 6000 bps, a
  weakness stated in a vector.
- A basis that cannot be reconciled (`erv`, `other_disclosed` for occupancy; `other_disclosed` for the loan to value)
  skips the ratio, keeps the claim at `located`, and is a structural change when it moves.
- An understated debt is found only when the statement shows another number in `found`; a forged statement passes.
- **Not stopped:** a debt declared absent while it is not registered, or while the extract notes a charge without the
  statement in the bundle: the reverse direction of PR-015 is left to a later release, after a reading by a notary
  and a credit analyst.
- A `reporting_date` moved forward needs a rent roll of that date (`equals_claim`), and a date after the clock is
  `review` (PR-002). A valuation older than the predecessor's is `broken`.
- The predecessor block is the issuer's own statement of the run before; the producer does not read the earlier
  bundle. A block that omits a value a comparison needs, or states one that cannot be read, gives `review`
  (`not_evaluable`), never an unchanged result. A holder of the earlier bundle can compare the block with it through
  `manifest_sha256`.
- Rounding to the nearest only (no truncation) is to be confirmed with a credit analyst.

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

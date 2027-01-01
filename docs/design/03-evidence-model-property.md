# 03. Evidence model: property

Status: design document of the reference profiles (preview). Same format, rule kinds, evaluation contract and
verdict logic as `01-profile-format.md` and `02-evidence-model-fund-nav.md`; only the differences are
spelled out here. The release files under `profiles/property/` are what applies.

Preview: this is a reference profile, released in preview while the protocol is in preview Alpha. The current
release is labelled `1.0.0-preview.2`: a preview label, not a validated version; a receipt cites `policy_version` 1.
It does not mean that the rules are stable or final, and the profile is not an endorsed or industry rulebook. Every
number states its basis; a number marked `example_without_source` is an **example parameter**: not an industry
standard and not advice.

Profile id `loquitur.profile.property`, policy id `loquitur.policy.property`. Asset type `property` (title "Real
property"; the value is not renamed). Workflows `property_pre_listing` and `property_review`. Rule ids `PR-001` to
`PR-015`. The decisions of `02` section 12 carry over: cap at `review`, a material change gives `WARN`, no range
codes, `gap` raises nothing, `restated` and `broken` raise `NEEDS_REVIEW`. The first draft of this profile, labelled
`1.0.0`, was never published and is retired (`01` section 16).

## 1. Subject and workflows

The subject is **one real property and a stated value of it at a valuation date**, its rent roll totals at a
reporting date, and, when it carries debt, the outstanding balance at a date, with the documents that support what
the issuer declares about it. The profile never says that a value, an occupancy or a loan-to-value ratio is correct,
high or low.

| Workflow | Use | Predecessor |
| --- | --- | --- |
| `property_pre_listing` | first body of evidence before the property is put forward | none; lineage `first`, no materiality |
| `property_review` | a later report on a property that already has a snapshot: a revaluation, or a periodic update (monthly, quarterly) that reuses the valuation while it is fresh | required; lineage and materiality evaluated |

A periodic update is a `property_review` with a later `reporting_date`: no new workflow is added, because a workflow
is a value of a registered vocabulary of the protocol and under 0.1 a new one would give `VOCABULARY_VALUE_UNKNOWN`.

## 2. Claims

The mark is `appraised_value`; mark fields are `appraised_value`, `reporting_currency`, `valuation_method_basis`,
`valuation_date`. Every claim is required unless its condition says otherwise (`01` section 11.2: a condition whose
claim is missing holds, so the dependent stays required). Every claim is a key claim except `debt_present`, a
declaration of the issuer that no document supports.

| `claim_type` | Value | Required | Supported by | Meaning |
| --- | --- | --- | --- | --- |
| `property_ref` | string | always | `title_extract`, `valuation_report` | the property's identifier in the supporting register |
| `property_use_class` | `residential`, `commercial`, `mixed`, `land`, `other_disclosed` | always | `valuation_report` | main use |
| `area_sqm` | decimal, not negative | always | `valuation_report`, `title_extract` | stated area in square meters; never compared with the rent roll areas (different bases of measurement) |
| `valuation_date` | date | always | `valuation_report` | date the value refers to |
| `report_date` | date | always | `valuation_report` | date of the valuation report, which may differ from the valuation date |
| `basis_of_value` | `market_value`, `market_rent`, `fair_value`, `investment_value`, `other_disclosed` | always | `valuation_report` | the basis of value the report states |
| `special_assumptions_noted` | `yes`, `no` | always | `valuation_report` | whether the report states special assumptions |
| `material_uncertainty_noted` | `yes`, `no` | always | `valuation_report` | whether the report states a material valuation uncertainty |
| `reporting_currency` | currency | always | `valuation_report` | currency of the value |
| `appraised_value` | decimal, not negative | always | `valuation_report`, `financial_analysis` | the stated value |
| `valuation_method_basis` | `market`, `income`, `cost`, `multiple`, `other_disclosed` | always | `valuation_report` | the valuation approach the report states (the approaches of IVS 103), a transcription, not an assessment of the method |
| `valuer_class` | `external_valuer`, `internal_valuer`, `other_disclosed` | always | `valuation_report` | the status of the valuer the report states; independence stays outside the profile |
| `encumbrances_noted` | `yes`, `no` | always | `title_extract` | whether the extract of the register of rights notes any charge or restriction at its date |
| `reporting_date` | date | use not `land` | `rent_roll` | the date of the rent roll report; the lineage date (for `land`, the lineage date is `valuation_date`) |
| `occupancy_basis` | `area`, `units`, `erv`, `other_disclosed` | use not `land` | `rent_roll` | the basis of the occupancy ratio |
| `occupancy_bps` | integer string 0 to 10000 | use not `land` | `rent_roll` | occupancy on its basis, in basis points |
| `rent_roll_area_unit` | `sqm`, `sqft` | use not `land` and basis `area` | `rent_roll` | unit of the rent roll areas; never converted |
| `lettable_area` | decimal, not negative | use not `land` and basis `area` | `rent_roll` | lettable area total of the rent roll |
| `let_area` | decimal, not negative | use not `land` and basis `area` | `rent_roll` | let area total of the rent roll |
| `units_total` | integer string, not negative | use not `land` and basis `units` | `rent_roll` | count of units of the rent roll |
| `units_let` | integer string, not negative | use not `land` and basis `units` | `rent_roll` | count of let units of the rent roll |
| `debt_present` | `yes`, `no` | always | none (a declaration) | whether the property carries debt |
| `outstanding_debt` | decimal, not negative | debt `yes` | `debt_statement` | outstanding balance |
| `debt_currency` | currency | debt `yes` | `debt_statement` | currency of the balance |
| `debt_as_of` | date | debt `yes` | `debt_statement` | the date of the balance |
| `ltv_bps` | integer string, no upper bound | debt `yes` | `debt_statement`, `financial_analysis` | declared loan to value, in basis points; above 10000 is possible |
| `ltv_basis` | `gross_secured`, `other_disclosed` | debt `yes` | `debt_statement`, `financial_analysis` | the definition of the declared ratio |
| `debt_secured_on_property` | `yes`, `no` | debt `yes` | `debt_statement` | whether the lender's statement says the debt is charged on the property |

No claim carries an address, a party name, a rent figure or a row of the rent roll: the canonical input holds totals
only. Amounts and ratios are private material under `public-private-boundary.md` §2 and appear only inside the private
bundle; no summary carries them.

## 3. Canonical input

`schema_version` `loquitur.property.input.v2`, members `schema_version`, `workflow`, `evaluation_clock`,
`parameter_set`, `subject`, `claims`, `documents`, `predecessor`, validated by the release's `input.schema.json`
(`01` section 12). The predecessor carries `bundle_id`, `snapshot_seq`, `valuation_date`, `reporting_date` (or `null`),
`parameter_set`, `manifest_sha256` and the previous plain values of the claims. `subject.scheme` is `cadastral_ref`
(with the jurisdiction table of `01` section 13: `ES` and `IT`) or `issuer_property_ref`.

## 4. Document classes

| Class | Required | Date rules | Freshness parameters |
| --- | --- | --- | --- |
| `valuation_report` | both workflows | `equals_claim valuation_date` | `valuation_report_fresh_days` / `_stale_days` |
| `title_extract` | both workflows | `not_after_clock` | `title_extract_fresh_days` / `_stale_days` |
| `rent_roll` | both workflows, when the use is not `land` | `equals_claim reporting_date`; `not_after_clock`; in `property_pre_listing`, `within_days_before_claim valuation_date` with `rent_roll_window_days` | `rent_roll_fresh_days` / `_stale_days` |
| `debt_statement` | both workflows, when `debt_present` is `yes` (and excluded when it is `no`) | `equals_claim debt_as_of`; `not_before_claim valuation_date`; `not_after_clock` | `debt_statement_fresh_days` / `_stale_days` |
| `financial_analysis` | recommended | `not_after_clock` | `financial_analysis_fresh_days` / `_stale_days` |
| `compliance_certificate`, `insurance_schedule` | recommended | none | none |

`title_extract` is an extract of the **register of rights** (title and charges), not of the cadastral survey.
`rent_roll` replaces the `occupancy_report` of the draft: the rent roll is the usual evidence of occupancy. The debt
statement may not predate the valuation: a debt of an earlier date is never divided by a newer value.

## 5. Support scale

As `01` section 11.4. `consistent` here comes from an agreeing second source (`area_sqm`, `appraised_value`,
`property_ref`, `ltv_bps`), from the alignment of a date claim with the `as_of` of its document (`valuation_date`,
`reporting_date`, `debt_as_of`), from a ratio that holds (PR-012, PR-013) or from a part that does not exceed its whole
(PR-011).

## 6. Rules

| Rule | Kind | Workflows | Outcome: codes |
| --- | --- | --- | --- |
| PR-001 | `required_claims` | both | ok: `REQUIRED_CLAIMS_PRESENT`; missing: `MISSING_REQUIRED_INPUTS`; mark field missing: also `MISSING_MARK_FIELDS` |
| PR-002 | `date_coherence` | both | violated (`valuation_date`, `report_date`, `reporting_date`, `debt_as_of` or a document date after the clock): `NEEDS_REVIEW` |
| PR-003 | `required_evidence` | both | ok: `REQUIRED_EVIDENCE_PRESENT`; missing: `NEEDS_REVIEW` (G-03) |
| PR-004 | `support_level` | both | below located: `UNSUPPORTED_KEY_CLAIM` |
| PR-005 | `method_binding` | both | unbound: `METHOD_BINDING_MISSING` |
| PR-006 | `source_conflicts` | both | conflict: `CONFLICTING_EVIDENCE_DETECTED` |
| PR-007 | `freshness` | both | `FRESHNESS_OK`, `FRESHNESS_WARNING`, `MARK_STALE` (+ `NEEDS_REVIEW` for a required class), `MARK_ASOF_UNPARSEABLE` |
| PR-008 | `inventory` | both | unclassified: `POLICY_BUNDLE_EXTRA_FILES` |
| PR-009 | `lineage` | review | restated, broken: `NEEDS_REVIEW` |
| PR-010 | `material_change` | review | material: `MATERIAL_CHANGE_DETECTED` |
| PR-011 | `part_of_whole` | both | violated: `NEEDS_REVIEW` |
| PR-012 | `ratio_consistency` (occupancy) | both | mismatch, undetermined: `NEEDS_REVIEW` |
| PR-013 | `ratio_consistency` (loan to value) | both | mismatch, undetermined, currency mismatch: `NEEDS_REVIEW` |
| PR-014 | `conditional_exclusion` (debt) | both | present when excluded: `CONFLICTING_EVIDENCE_DETECTED` |
| PR-015 | `claim_conflict` | both | conflict: `CONFLICTING_EVIDENCE_DETECTED` |

**PR-009.** The lineage date is `reporting_date`, or `valuation_date` when the use is `land` (`01` section 11.6). `broken`: another `property_ref`, a predecessor
with a later `reporting_date`, or a current `valuation_date` before the predecessor's (an older valuation than the one
already used). `restated`: the same `reporting_date`. `gap`: more than `gap_after_days` between the two reporting
dates. `linked` otherwise, including the same `valuation_date` with a later `reporting_date`.

**PR-010.** Moves: `appraised_value` (`bps_of_predecessor`, `value_move_bps`), `occupancy_bps` (`difference`,
`occupancy_move_points`: the absolute difference of the two values, which are already basis points of occupancy, so
the move is in points of occupancy) and `ltv_bps` (`difference`, `ltv_move_points`, only when both runs carry it).
Structural claims: `property_use_class`, `valuation_method_basis`, `valuer_class`, `reporting_currency`,
`encumbrances_noted`, `area_sqm` (beyond agreement), `basis_of_value`, `special_assumptions_noted`,
`material_uncertainty_noted`, `occupancy_basis`, `rent_roll_area_unit`, `debt_present`, `debt_currency`, `ltv_basis`,
`debt_secured_on_property`. When several moves are material the basis is the first in the pack's order. In the change
summary a move in points is written `{claim_type, delta_points}` with the metric `occupancy_points` or `ltv_points`
and the unit `points`, never `bps`.

**PR-011.** `let_area <= lettable_area` (both `as_written`) and `units_let <= units_total` (both `exact`).

**PR-012.** `occupancy_bps` (`as_written`) against the rent roll totals of its basis: `area`: `let_area` over
`lettable_area` (`as_written`); `units`: `units_let` over `units_total` (`exact`); `erv` and `other_disclosed`: not
reconcilable with the totals (an ERV basis would need estimated market rents, private material), so the rule is
`not_applicable` and the claim stays `located`.

**PR-013.** `ltv_bps` (`as_written`) against `outstanding_debt` over `appraised_value` (both `as_written`), when
`ltv_basis` is `gross_secured`, with `debt_currency` equal to `reporting_currency`. The reference definition is
ESRB/2016/14 definition (7), LTV-C: the loans charged on the property at the reference date over its current value;
definitions differ between sources, so the basis is declared. There is never a "loan to value too high".

**PR-014.** When `debt_present` is `no`, no debt claim has a value and no `debt_statement` is in the bundle; otherwise
`CONFLICTING_EVIDENCE_DETECTED`. Together with the conditions of section 2 and 4: `yes` with the statement and the
claims, no code; `yes` without the statement, `NEEDS_REVIEW` (PR-003); `yes` without `outstanding_debt`,
`MISSING_REQUIRED_INPUTS` (PR-001); `no` with a statement or with `ltv_bps`, `CONFLICTING_EVIDENCE_DETECTED`;
`debt_present` absent, `MISSING_REQUIRED_INPUTS` and every debt claim and the statement required.

**PR-015.** `debt_secured_on_property` `yes` (from the lender's statement) with `encumbrances_noted` `no` (from the
extract of the register) is a conflict. Only this direction is checked in this release: a debt that is not declared
while the register notes a mortgage is not detected (section 9).

## 7. Parameter sets

Four sets, by reporting cadence: `monthly_reporting`, `quarterly_reporting`, `semiannual_reporting`,
`annual_reporting`. The cadence is the basis of the set, not a claim: the numbers that a cadence loosens or tightens
are chosen by the issuer in a recorded way and accepted by a relying party, instead of being a self-declaration
without a document.

| Parameter | monthly | quarterly | semiannual | annual | Basis |
| --- | --- | --- | --- | --- | --- |
| `valuation_report_fresh_days` | 366 | 366 | 366 | 366 | derived: the sources set a frequency, at least once a year, read as the longest calendar year: Delegated Regulation (EU) 231/2013 Art. 74(2) (other assets of open-ended funds); INREV PV06 (practice, current version not confirmed); CRR Art. 208(3)(a) (monitoring the value of commercial property only; three years for residential; text before CRR3) |
| `valuation_report_stale_days` | 455 | 455 | 455 | 455 | example without source |
| `title_extract_fresh_days` / `_stale_days` | 90 / 180 | 90 / 180 | 90 / 180 | 90 / 180 | example without source |
| `rent_roll_fresh_days` | 31 | 92 | 184 | 366 | the longest calendar period of the cadence (month 31, quarter 92, half year 184, year 366 days): derived in the quarterly set, whose cadence is that of the quarterly CRE indicators of ESRB/2016/14; by analogy with them in the other three |
| `rent_roll_stale_days` | 45 | 135 | 200 | 400 | example without source |
| `rent_roll_window_days` | 30 | 30 | 30 | 30 | sourced: Freddie Mac Multifamily, Underwriting Appraisal Checklist (02/2026), item 10 (agency practice, US) |
| `debt_statement_fresh_days` | 31 | 92 | 184 | 366 | as the rent roll (derived in the quarterly set, by analogy in the others): the statement goes with each report |
| `debt_statement_stale_days` | 45 | 135 | 200 | 400 | example without source |
| `financial_analysis_fresh_days` / `_stale_days` | 120 / 210 | 120 / 210 | 120 / 210 | 120 / 210 | example without source |
| `value_move_bps` | 500 | 500 | 500 | 500 | example without source (Art. 74(2) and EBA GL §224 speak of evidence and triggers, with no number) |
| `occupancy_move_points` | 1000 | 1000 | 1000 | 1000 | example without source |
| `ltv_move_points` | 500 | 500 | 500 | 500 | example without source |
| `gap_after_days` | 45 | 135 | 200 | 400 | example without source |
| `verdict_horizon_days` | 45 | 135 | 200 | 400 | derived from `gap_after_days`: a verdict is stale when its successor would already be a gap |

With the annual cycle the fresh band of the valuation goes from the draft's 180 to 366 days, the longest calendar
year: a regular annual valuation would otherwise be in the warning band for half of each year. The first preview
had 365 days, labelled `sourced`; the sources state a frequency, not an age of a report, so the number is derived,
and with 365 an annual valuation that spans a leap day would be one day into the warning band.

## 8. Worked examples

The machine-checked examples are in `examples/property/`: one synthetic commercial property, `example-property-p`,
under the set `quarterly_reporting`, updated at the end of three quarters of 2026. Each example is a bundle built by
the reference producer (`tools/make_profile_examples.py` of `loquitur-producer`, whose tests rebuild every file byte
for byte); the directory keeps the canonical input, the summaries and `<name>.manifest.sha256`, the sidecar of the
manifest. Each review names the run before it in its predecessor block: its bundle id, its `snapshot_seq`, the
digest of its manifest, its dates as header members and the plain values of its other claims.
`tests/test_examples.py` joins the series and states every code and rule result. In each quarter the valuation and
the debt statement are dated at the quarter end, the rent roll ten days before it, the title extract fifteen days
before it, the report five days after, and the run is evaluated twelve days after it.

| Example | Quarter | Workflow and predecessor | What happens | Codes | Status |
| --- | --- | --- | --- | --- | --- |
| P1 `p1_2026_03_pre_listing_pass` | valuation date 2026-03-31, evaluated 2026-04-12 | `property_pre_listing`, none | value 1000000.00, debt 650000.00, LTV 6500 bps, occupancy 7500 bps; every class present and fresh | `REQUIRED_CLAIMS_PRESENT`, `REQUIRED_EVIDENCE_PRESENT`, `FRESHNESS_OK` (+ `INTEGRITY_OK`) | `pass` |
| P2 `p2_2026_06_review_material_change` | 2026-06-30, evaluated 2026-07-12 | `property_review`, P1 (`snapshot_seq` 1) | value 1060000.00: PR-010, a move of 600 bps against 500; LTV 6132 bps (650000.00 over 1060000.00 is 6132.08); reporting dates 91 days apart, `linked` | as P1 plus `MATERIAL_CHANGE_DETECTED` | `warning` |
| P3 `p3_2026_09_review_missing_required_class` | 2026-09-30, evaluated 2026-10-12 | `property_review`, P2 (`snapshot_seq` 2) | the title extract is missing: PR-003; `encumbrances_noted`, which only the extract supports, is `asserted` (PR-004); `property_ref` and `area_sqm` keep one source and stay `located`; nothing moved | `REQUIRED_CLAIMS_PRESENT`, `FRESHNESS_OK`, `NEEDS_REVIEW`, `UNSUPPORTED_KEY_CLAIM`; no `REQUIRED_EVIDENCE_PRESENT` | `review` |

The rule vectors of `tests/rule-vectors/` cover every new rule kind with the six categories of `01` section 15,
among them the occupancy and loan-to-value examples of `01` section 11.8.

## 9. Threats and limits

The main adversary is the issuer who wants a `PASS`, or a weaker verdict than its evidence would give. Every check
reads transcriptions, not documents: an issuer who forges documents that agree with each other passes every
coherence rule. Authenticity at the origin (signed statements of a lender, a manager, a valuer) is the answer, not the
profile.

| Rule | How it can be avoided | What stops it, or not |
| --- | --- | --- |
| Parameter sets | choosing the loosest set (annual cadence for a long gap and horizon) | the choice is bound by `manifest_sha256`, visible in the verification summary, and from 0.2 in the entry; a relying party accepts only the sets it expects (no wildcard); only the sets of the pack exist |
| Parameter sets (series) | alternating sets between updates to avoid a material change | `parameter_set_changed` in the verification summary |
| PR-011 | invented totals that are in order | not stopped by the profile; only the incoherent case is |
| PR-012 | writing fewer digits to widen the tolerance | the tolerance is half a unit of the written digit, and `found` must agree with the document at the coarser precision; the case of tiny numbers (`1` over `3`) is in a vector |
| PR-012 | choosing a basis that cannot be reconciled (`erv`, `other_disclosed`) | the claim stays `located`, the basis is visible, and a change of basis is structural |
| PR-013 | understating the debt | only when the statement shows another number in `found`; a forged statement passes |
| PR-013 | a debt currency different from the value's | `currency_mismatch`, `review`; no conversion |
| PR-013 | `ltv_basis` `other_disclosed` to skip the check | `not_applicable`, the claim stays `located`, the basis is visible and structural |
| PR-013, dates | an old debt over a new value | `not_before_claim valuation_date` on the statement |
| PR-014 | declaring `debt_present` `no` and leaving the statement out | **not stopped** when the debt is not registered or the extract notes a charge (the reverse direction is not checked in this release); stopped when evidence of the debt stays in the bundle |
| PR-014 | leaving `debt_present` out | fail closed: every debt claim and the statement become required, `review` |
| PR-015 | declaring the debt not charged on the property | `debt_secured_on_property` must be `located` in the lender's statement; avoidable only with a forged statement |
| PR-009 | moving `reporting_date` forward to look recent | `equals_claim` on the rent roll: a rent roll of that date is needed; freshness is measured on the clock; a `reporting_date` after the clock is `review` (PR-002) |
| PR-009 | reusing a valuation older than the predecessor's | `broken`, `review` |
| Horizon | dating `effective_at` forward | the base is `min(effective_at, issued_at)` |
| Input | duplicate keys, depth, huge numbers, Unicode digits, `1e6`, leading zeros, upper case in ids | strict parser, technical limits, ASCII patterns, comparison by bytes, closed schema: refusal, never interpretation |
| Input schema | replacing the schema with a looser one | the pack pins the schema by digest |
| Evaluator | two implementations that differ (rounding, decimal context) | exact integers, no division, no rounding on the path; while there is one evaluator the risk is stated (`01` section 8) |

Privacy: no new figure goes into the public entry; from protocol 0.2 the set id may (a cadence, weak commercial
information, not personal). `cadastral_ref` stays the delicate point (`01` section 13).

## 10. Open points for validation

1. The reverse direction of PR-015 (no debt declared, a mortgage noted), with a narrower claim on registered
   mortgages, after a reading by a notary and a credit analyst.
2. Rounding to the nearest only (no truncation), to be confirmed with a credit analyst.
3. The Italian cadastral layout of `01` section 13.1, to be confirmed against a primary text.
4. Every number marked `example_without_source`.

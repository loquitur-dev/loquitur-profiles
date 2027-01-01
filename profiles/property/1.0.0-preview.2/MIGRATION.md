# Migration: property 1.0.0-preview.2

## From the retired preview labelled `1.0.0-preview.1`

`1.0.0-preview.1` was kept in a local repository and never published; its digests are in `profiles/retired.json`.
Its rules changed before the first publication:

- Agreement follows the value type of the claim: only a `decimal` claim is compared as a decimal. Identifiers that
  look like numbers are compared by bytes, and a `found` with a fraction does not support an `integer_string` value.
- The source-conflict rule compares every support entry with every entry of another document, so the order of the
  entries never decides whether a conflict is found.
- A predecessor whose `claims` states another value of a date than its header member is refused (`input_shape`).
- The comparisons with the predecessor are changed, unchanged or not evaluable. A comparison that applies and whose
  predecessor value is missing or cannot be read cites `NEEDS_REVIEW` through the new outcome `not_evaluable` of the
  material change rule, and `material_change` is then `null` when nothing is material.
- The lineage rule has the outcome `not_evaluable` too.
  For `property` it is the case of a predecessor `valuation_date` that does not parse while the lineage date is
  `reporting_date`: the lineage is no longer `broken` for that reason alone.
- `valuation_report_fresh_days` is 366 in every set (it was 365) and is `derived` from its sources, which set a
  frequency of at least once a year (it was labelled `sourced`). The fresh bands of the rent roll and of the debt
  statement are `derived` from ESRB/2016/14 in the quarterly set and by `analogy` in the other three.

## From the retired draft labelled `1.0.0`

The draft was never published; its digests are in `profiles/retired.json`.

- Pack format `loquitur.policy_pack.v2`: every number lives in a parameter set and states its basis and sources;
  the canonical input names its set in `parameter_set` and is validated against `input.schema.json`
  (`loquitur.property.input.v2`).
- Four parameter sets by reporting cadence: `monthly_reporting`, `quarterly_reporting`, `semiannual_reporting`,
  `annual_reporting`. The fresh band of the valuation report is 365 days (it was 180).
- `rent_roll` replaces `occupancy_report`. New claims: `report_date`, `basis_of_value`, `special_assumptions_noted`,
  `material_uncertainty_noted`, `reporting_date`, `occupancy_basis`, `rent_roll_area_unit`, `lettable_area`,
  `let_area`, `units_total`, `units_let`, `debt_present`, `outstanding_debt`, `debt_currency`, `debt_as_of`,
  `ltv_bps`, `ltv_basis`, `debt_secured_on_property`. New class `debt_statement`, required only when debt is
  declared.
- `valuation_method_basis` takes the approaches `market`, `income`, `cost`, `multiple`, `other_disclosed`;
  `valuer_class` takes `external_valuer`, `internal_valuer`, `other_disclosed`.
- New rules PR-011 to PR-015 (rent roll totals, occupancy, loan to value, debt evidence without debt, charged debt
  against the extract). The lineage date is `reporting_date` (or `valuation_date` for land); the material change
  basis is the first material move in the pack's order; moves of occupancy and loan to value are in points.
- `required_when` fails closed; rent roll and occupancy are required only when the use is not `land`.
- `cadastral_ref` has the grammar `jurisdiction:local[#unit]` with a table of `ES` and `IT`.
- A bundle evaluated under the draft is not evaluated again under this release: the input shape changed.

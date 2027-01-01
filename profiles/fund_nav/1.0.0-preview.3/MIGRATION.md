# Migration: fund_nav 1.0.0-preview.3

## From the retired preview labelled `1.0.0-preview.2`

`1.0.0-preview.2` was kept in a local repository and never published; its digests are in `profiles/retired.json`.
One rule changed before the first publication:

- `units_outstanding` is declared not negative (`nonnegative: true`): the input schema refuses a negative count of
  units in issue (`input_value_type`), as it refuses a negative amount of the `property` profile. Under the retired
  preview a negative count was accepted, and the bound of the reconciliation (FN-007), which grows with the count,
  was then negative, so an exact reconciliation was reported as a mismatch. A count of zero is accepted, as before.
- Nothing else changed: no number, no basis, no rule and no other claim. `nav_per_unit` and `net_assets_total` keep
  their signed form.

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
- A reconciliation that does not hold (FN-007) puts its three claims in the conflicts: none of them is `consistent`.
- No number changed.

## From the retired draft labelled `1.0.0`

The draft was never published; its digests are in `profiles/retired.json`.

- Pack format `loquitur.policy_pack.v2`: every number lives in a parameter set and states its basis and sources;
  the canonical input names its set in `parameter_set` and is validated against `input.schema.json`
  (`loquitur.fund_nav.input.v2`).
- Three parameter sets by category of fund: `money_market`, `bond_mixed`, `equity_other`. `nav_move_bps` is 20, 50
  and 100, by analogy with the NAV error thresholds of CSSF Circular 24/856 point 35; in the draft it was keyed by
  frequency (300 to 700). Every other number is unchanged and marked as an example without source.
- `independent_valuation_report` is required when the method is missing or outside its list, too (fail closed): the
  verdict does not change, the trace does.
- The material change basis is the first material move in the pack's order.
- A bundle evaluated under the draft is not evaluated again under this release: the input shape changed.

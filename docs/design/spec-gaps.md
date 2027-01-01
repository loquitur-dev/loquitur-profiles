# Spec gaps and proposals

Status: every item is a **proposal** to the protocol, or a record of a constraint. The 0.1.0
specification is final, and nothing here edits it. A change to a file of the pinned conformance corpus
can land only in the next protocol release (0.2), which mints a new corpus; such items are marked
mint-bound. The references are to the 0.1.0 specification, the tag `v0.1.0` of `loquitur-protocol`.

Classes: **protocol change** (new or changed rule, member or code: a coordinated change under
`verification-vocabularies.md` §4 or the reason-code rules), **wording** (text only, mint-bound when the
text is in the corpus), **registration** (a vocabulary registration under §9, not a protocol change),
**constraint** (no change wanted; recorded so that nobody trips on it).

Each item applies to both profiles unless it names one.

| Id | Class | Found in |
| --- | --- | --- |
| G-01 | protocol change | `registry-entry.md` §6, `registry-link.md` §3 |
| G-02 | protocol change, or wording | `document-contracts.md` §8, `registry-entry.md` §6 |
| G-03 | protocol change | reason-code catalog |
| G-04 | protocol change | reason-code catalog |
| G-05 | wording | reason-code catalog |
| G-06 | wording | `change_summary.schema.json` |
| G-07 | wording | reason-code catalog |
| G-08 | wording, or protocol change | catalog, summary schemas |
| G-09 | protocol change (low priority) | `registry_entry.schema.json` |
| G-10 | profile and boundary (applied without thresholds) | financial parameters beside the verdict |
| G-11 | protocol change | pack digest and parameter set in the entry and the receipt |
| G-12 | protocol change | codes for a derived value that does not follow, and for a set not accepted |
| G-13 | protocol change | table of cadastral jurisdictions, rule of the salt, `schema_version` of the input |
| R-01 | registration | `vocabularies/*.json` |
| C-01 | constraint | `bundle-objects.md` §1 |
| C-02 | constraint | receipt contract |
| C-03 | constraint | `verdict-grounds.md` |

## G-01. The registry entry carries no policy pack digest, and the link does not compare one

`registry_entry` has `policy_id` and `policy_version` (a semver string) and no digest. The link check
compares `policy_id` exactly and `policy_version` on `MAJOR` only; the receipt's `policy_pack_sha256` is
declared opaque and "nothing is inferred from the value" (`registry-entry.md` §6, `registry-link.md` §3).

Consequence: an entry citing `1.2.0` and a receipt produced under `1.1.0` or `1.0.0` link. The entry cannot
tell a public reader which exact pack applied. A public release index (`01-profile-format.md` §5) maps
`policy_version` to a digest, but only the private receipt can say which release actually ran.

Proposal for 0.2: add an optional member to the registry entry, for example `policy_pack_hash` in the
`sha256:<64 hex>` form, and a `link` comparison with the receipt's `policy_pack_sha256` when both are
present, with a reason for a mismatch. Adding a member to a closed entry contract is a protocol change and
mints a new corpus. Under protocol 0.1.0, exactness is by the digest in the receipt and the index.

## G-02. The specification defines no policy pack

`policy_pack_sha256` has no stated preimage ("the specification defines no policy pack",
`document-contracts.md` §8). A reader cannot recompute it.

Proposal: a short normative statement that the preimage is the RFC 8785 canonical bytes of the policy pack
document, with the pack's closed member list left to the profiles (`01-profile-format.md` §4). Smallest form:
one paragraph in `registry-entry.md` §6 or a new `policy-pack.md`. Together with G-01 this makes the digest
checkable. The profile design does not depend on it: it states the preimage itself.

## G-03. No code for a missing required document class

`REQUIRED_EVIDENCE_PRESENT` (info) has no negative counterpart. `MISSING_REQUIRED_INPUTS` covers canonical
input fields; `COMPLETENESS_OFFLINE_MATERIAL_MISSING` and `OFFLINE_MATERIAL_MISSING` are offline-category
codes about `canonical_input.json`, `p1.json` or the envelope. A profile whose required document class is
absent has nothing exact to cite, and `fund_nav` cites `NEEDS_REVIEW` with a `reason_context` naming the
class.

Checked against the catalog of the public tag `v0.1.0` of `loquitur-protocol` (57 codes, `2.0.0`): no code
describes a missing document class, so both profiles cite the nearest one, `NEEDS_REVIEW`.

Proposal for release 0.2: `REQUIRED_EVIDENCE_MISSING`, severity `review`, category `evidence`. Adds a code, so a
new reason-code vocabulary id and a new mint: a protocol change. It belongs in the same change of catalog as the
codes of G-11 and G-12. The conditional classes of release `1.0.0-preview.2` (`rent_roll`, `debt_statement`) cite
`NEEDS_REVIEW` as well.

## G-04. No policy code of severity `fail`

All `fail` codes belong to integrity, offline, authorization and vocabulary validity. A profile cannot
express "this required evidence is absent and the bundle must not be accepted". The profile design turns
this into a principle: evidential weakness is "not shown", at most `review` (`02-evidence-model-fund-nav.md`
§6). The narrative of `MARK_STALE` mentions escalation to `fail` "depending on policy configuration", which
no pack can do, since the verdict is fixed by the severity of the cited codes (VG-3).

Proposal: none, unless a maintainer wants a `fail` for evidence. Then a code of severity `fail` and category
`policy` or `evidence`, a protocol change. Recommended: do not add; reword the `MARK_STALE` narrative.

## G-05. Catalog narratives that claim no verdict effect for `warn` codes

`MATERIAL_CHANGE_DETECTED` says "The verdict is not affected by materiality alone". `MARK_NEAR_BOUNDARY` and
`MARK_OFFSET_FROM_MIDPOINT` are "informational". All three have severity `warn`, so VG-3 (status equals the
status implied by the maximum severity, equality not a floor) makes the status `warning` and the verdict
`WARN` whenever one is cited. The narrative and the rule disagree.

The profile follows the rule: a material change gives `WARN`, and the two informational codes are not raised
(they would make most bundles `WARN`). Proposal: reword the narratives to state the effect. Wording in the
catalog, which is in the corpus: mint-bound, for release 0.2. The alternative, lowering these three to `info`,
changes a code's meaning and is a protocol change; not recommended.

## G-06. `mark_delta_k` has no meaning for a per-unit NAV

`change_summary.mark_delta_k` is a number, and the name suggests thousands of a currency amount. For
`fund_nav` the mark is a per-unit NAV, and a delta "in thousands" is meaningless. The profile sets it to
`null`. Proposal: state in the schema description that it is nullable and that its unit is defined by the
profile of the asset type. Wording; the schema is mirrored in the corpus: mint-bound.

## G-07. The P1 timestamp codes read a member 0.1 does not have

`FRESHNESS_P1_TIMESTAMP_OOW` and `P1_TIMESTAMP_OUT_OF_WINDOW` speak of `p1.timestamp`. `p1.json` in 0.1 has
only `s`, `v`, `ih` and `ik` (`bundle-objects.md` §3), and the envelope's `ts` is unauthenticated (§4). The
two codes also overlap in meaning. A profile cannot raise either on authenticated data and `fund_nav` does
not. Proposal: reword, and merge or retire one of the two. The rewording alone keeps the vocabulary id; retiring a code is a protocol change. Wording is mint-bound.

## G-08. The support scale is not defined in the specification

The catalog uses `declared_only` (`UNSUPPORTED_KEY_CLAIM`) and the summary example uses `supported`. The
scale `asserted`, `document_supported`, `located`, `consistent` is not defined anywhere in the specification.
`support_status`, `support_basis`, `continuity_status` and `coverage_status` are free strings, so each profile
defines its own words. The profile fixes them for `fund_nav` (`02-evidence-model-fund-nav.md` §5). Proposal:
a short normative definition of the four levels and of their relation to `declared_only`, so that
`support_status` means the same in every profile. If it is only documentation, wording; if the words become a
closed vocabulary, a protocol change.

## G-09. Public entries carry no predecessor reference

Lineage (`supersedes`, `previous_bundle_id`) lives in the private lineage and change summaries. In public
the only continuity is the order, by `effective_at`, of entries that share a `subject_ref_hash` (one salt per
series). A relying party that wants to confirm a chain cannot do so from the entries alone. Proposal, low
priority: an optional `supersedes_registry_entry_id` in the entry. It would also publish the existence of
earlier entries, which `subject_ref_hash` already does within a series.

## G-10. Financial parameters, notably LTV, beside the verdict

Status: **applied without thresholds** in `property` `1.0.0-preview.2`: the claims `debt_present`, `outstanding_debt`,
`debt_currency`, `debt_as_of`, `ltv_bps`, `ltv_basis` and `debt_secured_on_property`, the class `debt_statement`
(required only when `debt_present` is `yes`), and the rules PR-013 (the declared LTV follows from debt over value
within the stated precisions), PR-014 (no debt evidence when no debt is declared) and PR-015 (debt charged on the
property against an extract that notes no charge). No rule says that an LTV is high or low; no figure reaches the
public entry or a shared summary. The analysis below is kept as the record of the question.

**The question.** Should a relying party be able to see financial parameters next to the verdict, above all
the loan-to-value ratio (LTV)? This section sets out what the profiles and the protocol allow today, and
what a profile would need to carry such a parameter.

**Do the current packs already assert debt or collateral?** No. Neither pack has a claim for debt, a pledge,
leverage or LTV.

- `property` has `appraised_value` (the value, that is the denominator of an LTV) and `encumbrances_noted`
  (`yes` or `no`, a transcription of whether the title extract notes any charge or restriction). The latter
  carries no amount, creditor or ranking, and is not a debt claim.
- `fund_nav` has `net_assets_total` and `nav_per_unit`; nothing about borrowing. Leverage of a fund would be a
  different quantity from LTV.

**Where an LTV claim would sit (`property`, a later MINOR or MAJOR release).**

| Aspect | Proposal |
| --- | --- |
| Claims | `outstanding_debt` (decimal string, in `reporting_currency`) and `ltv_bps` (integer string, basis points, with the value range and leading-zero rule of `integer_string`). `ltv_bps` is derived: `outstanding_debt` divided by `appraised_value`, so it is a reconciliation (a rule of the kind used by FN-007), not a free declaration. The agreement bound comes from the stated precisions, as for the NAV. |
| Value of the denominator | `appraised_value` as already supported by `valuation_report`; the valuation date of the debt figure must equal or be not after the valuation date, a new date rule. |
| Support level | Required level `located`, like every key claim. `ltv_bps` reaches `consistent` only through the reconciliation with its two inputs and when no source conflict exists. It is never above `consistent`, which never means correct. |
| Supporting documents | A new class for the lender's or servicer's statement of the outstanding balance (working name `debt_statement`), and optionally a summary of the security. `valuation_report` supports the value. No existing class supports a debt figure. |
| Required or recommended | Open decision. A required class makes every property bundle carry debt documents, including unlevered properties; an alternative is an explicit claim `debt_present` (`yes` or `no`) with the class required only when `yes`. |
| Codes | None new. Missing class and unsupported claim would cite `NEEDS_REVIEW` and `UNSUPPORTED_KEY_CLAIM`, as for the other required classes. A conflict between a statement and another source cites `CONFLICTING_EVIDENCE_DETECTED`. No code can say "LTV above a level", and the profile does not judge a level; a threshold would be a judgment on the figure and the catalog has no code for it. |

**Which disclosure profile shows it.** None in the public registry entry:

- `public-private-boundary.md` section 2 lists LTV among the business-sensitive metrics the public side must not
  disclose, and the closed registry entry has no member that could carry a financial parameter beside the verdict.
- `disclosure_profile` is `minimal_public`, `issuer_controlled_bundle` or `partner_authorized_bundle`. The value
  could only reach a counterparty inside the private bundle (the canonical input and the summaries), under
  `issuer_controlled_bundle` or `partner_authorized_bundle`, by the issuer's decision. That is a disclosure of a
  bundle to a party, not a display next to the public verdict.
- A summary member showing the value would be of the class "movement" or "never" in `04-boundaries.md`
  section 2 (a figure of the subject): not allowed in a shared summary unless the disclosure profile says so.

**Decisions needed before anything is written:** whether a financial parameter beside the verdict
is wanted at all, given the boundary; whether it travels only in the bundle; which claim set (`debt_present`,
`outstanding_debt`, `ltv_bps`); whether any public effect is acceptable. A public display would need a change
to the registry entry or a new object (protocol change) and a change to the boundary document, both outside a
profile.

## G-11. Pack digest and parameter set in the entry and the receipt

Under 0.1 the parameter set a run used is bound by digests that are already normative (`01-profile-format.md`
section 9.6), but only for the holder of the bundle. Proposal for the 0.2 mint:

- **registry entry**: `policy_pack_sha256` (`sha256:<64 hex>`) and `parameter_set_id` (the set id grammar), both
  required when `policy_id` cites a pack of this format; `parameter_set_id` is `null` for a pack without sets. This
  supersedes the optional member of G-01.
- **receipt**: `parameter_set_id` (the 0.2 receipt is closed again with new identifiers anyway).
- **link** (`registry-link.md` §3): comparison by bytes of `policy_pack_sha256` and `parameter_set_id` between entry
  and receipt; a mismatch is a `fail` with a new code (provisional name `LINK_POLICY_PACK_MISMATCH`), because it is a
  contradiction between two signed objects, not a lack.
- **acceptance**: a verifier given the operator's declaration of accepted sets (`01-profile-format.md` section 9.7)
  compares the pair of the entry; a pair not accepted is `review` with a new code (provisional name
  `POLICY_PARAMETER_SET_NOT_ACCEPTED`, category `policy`), because it is a matter of the relying party's
  configuration, not proof of failure; without a declaration there is no check and the report says "accepted sets:
  not declared".
- Privacy: in public the set id reveals the reporting cadence (property) or the category of fund (fund_nav): weak
  commercial information, not personal.

Under 0.1 the acceptance check is informative and belongs to the reader of the relying party, not to the producer.

## G-12. Codes for a derived value and for a set not accepted

Besides the two codes of G-11, an optional code `DERIVED_VALUE_INCONSISTENT` (severity `review`, category `policy`)
would tell PR-011, PR-012, PR-013 and FN-007 apart from a generic `NEEDS_REVIEW`. Proposed for the same change of
catalog as G-03 and G-11, with the severities read again; until then the packs cite the existing codes.

## G-13. Cadastral jurisdictions, the salt and the input `schema_version`

- The table of cadastral jurisdictions (`01-profile-format.md` section 13.1) is applied by the input schema of the
  profile under 0.1. Because `subject_ref_hash` is the protocol's, the table should move to the protocol in 0.2,
  versioned and with rows only ever added; the profile then cites it by digest.
- The rule of the salt (`01-profile-format.md` section 13.2) is proposed as normative text for `registry-entry.md`
  §4: at least 256 bits from a cryptographic generator, never derived, one per series; the protection against
  enumeration depends on it and a verifier cannot check it; the salt is a secret of the issuer.
- The protocol should require `schema_version` in the canonical input (the profiles already require it, with
  `loquitur.<asset_type>.input.v2`).

## R-01. Registering the profiles

`values.*.profile` is `null` for all six registered values. Naming the profile is a **patch** release of each
vocabulary (`verification-vocabularies.md` §9): `asset_type` and `workflow` `1.0.0` to `1.0.1`, with these
`profile` strings, classified `vocabulary-registration` and approved by protocol governance:

| Vocabulary | Value | `profile` |
| --- | --- | --- |
| `asset_type` | `fund_nav` | `loquitur.profile.fund_nav` |
| `workflow` | `fund_nav_initial`, `fund_nav_update` | `loquitur.profile.fund_nav` |
| `asset_type` | `property` | `loquitur.profile.property` |
| `workflow` | `property_pre_listing`, `property_review` | `loquitur.profile.property` |

The change is made in the protocol repository, in its next release, because the vocabulary files are corpus members.

No schema changes, and a verifier built before the registration is unaffected (it holds `null`). Not to be
done before a profile is published; a profile string with no document behind it would be a claim.

## C-01. Reserved bundle member names

`document_index.json`, `claims_openings.json` and the directory `attestations/` are reserved for a later
bundle version and give `OFFLINE_REVIEW` (`bundle_reserved_member`) in 0.1 (`bundle-objects.md` §1). The
`fund_nav` evidence index therefore lives inside `canonical_input.json`. If a later bundle version defines
those members, the profile moves its index there in a `MAJOR` release.

## C-02. Profile versions have MAJOR 1 at least

The receipt's `policy_version` is an integer of at least 1 and must equal the entry's `MAJOR`. A `0.x.y`
release could never be linked. Not a defect; a constraint on every profile. Releases before validation are therefore
labelled `1.0.0-preview.N` (`01-profile-format.md` section 3): the receipt cites 1, the entry's pattern admits the
label, and the link compares `MAJOR`. The bare `1.0.0` is reserved for the validated release. Two previews have the
same `MAJOR`, so the entry does not tell them apart; exactness comes from the receipt's digest, and from 0.2 from
G-11. Both reference verifiers parse the label (the producer's acceptance tests run them on a preview entry).

## C-03. The verdict is a function of the cited codes

A pack cannot assign a verdict to a rule. It cites codes and the severity decides (VG-3), so a policy knob
such as "stale gives WARN or REVIEW or FAIL" must be expressed by which codes are cited together
(for example `MARK_STALE` alone is `warn`; with `NEEDS_REVIEW` it is `review`). Recorded so that the format
never offers a rule parameter called `verdict`.

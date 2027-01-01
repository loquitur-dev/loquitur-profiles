# 04. Boundaries

Status: design document of the reference profiles (preview). Applies to every profile, `fund_nav` and `property`.

Preview: this is a reference profile, released in preview while the protocol is in preview Alpha. The releases are
labelled `1.0.0-preview.N`: a preview label, not a validated version; a receipt cites `policy_version` 1. The label
does not mean that the rules are stable or final, and the profile is not an endorsed or industry rulebook. Every
number states its basis; a number marked `example_without_source` is an **example parameter**: not an industry
standard and not advice.

No number of a pack is a limit on a value of the subject: the parameter sets hold freshness bands, date windows,
thresholds of change and horizons only (`01-profile-format.md` section 9.1). A loan-to-value ratio or an occupancy is
checked for coherence with the totals it follows from, never judged.

## 1. What a profile never decides

- Whether a figure or a fact is correct, fair, or in line with any rule or accounting standard. The
  support scale has no step called correct.
- Whether a document is genuine, or whether the extraction in the canonical input is faithful to it.
- Whether a valuer, administrator or other party is independent, authorized or competent.
- Any legal or regulatory conclusion: ownership or title, the status of an issuer or fund, compliance,
  suitability for listing. A claim may transcribe what a document states (`encumbrances_noted`); it never
  concludes from it.
- Whether the underlying assets exist, are held or are insured as stated.
- Which of two conflicting documents is right. Conflicts are reported, never resolved.
- Whether the subject of the bundle is the asset the evidence is about. Nothing ties `subject.id`, which the public
  `subject_ref_hash` commits to, to the identity claim the documents support (`property_ref` for `property`,
  `share_class_id` for `fund_nav`): no rule compares the two, even under the schemes `issuer_property_ref` and
  `issuer_class_ref`, whose identifier could be compared with the claim, and the predecessor carries no subject. The
  lineage rule compares the identity claim with the predecessor's only. A bundle whose `subject.id` names one asset
  and whose claims and documents are about another is evaluated on those claims and documents like any other.

What a profile does decide: whether the evidence is present, dated, fresh, bound to the claims, located in a
document, and free of contradiction among what was supplied.

## 2. Public and private

The boundary is `public-private-boundary.md`. A profile adds nothing to what is public.

| Public (registry entry) | Private (bundle) |
| --- | --- |
| `policy_id`, `policy_version`, verdict, reason codes, `subject_ref_hash`, digests, issuer and key ids, times | canonical input, documents, values, names, locators, pack embedded in the bundle, summaries |

The profile documents themselves (evidence model, policy pack, release index, synthetic examples) are
public by design: a verifier must be able to read the policy that produced a receipt. They contain no
real name, figure, identifier, salt or key.

**Reason codes are public and permanent.** They are mandatory even under the `minimal_public` disclosure
profile. A profile therefore chooses, by which codes it raises, how much a reader of an entry can infer:
staleness band, conflict, material movement. The choice is reviewed per code in `02` section 9. A pack
raises the fewest codes that express its rules, and a code that reveals movement of a figure
(`MATERIAL_CHANGE_DETECTED`) is raised only because the severity rules leave no honest alternative.

**Summaries.** No verifier loads them and the entry does not carry them. Each summary member of a profile
is classed:

| Class | Members | Disclosure |
| --- | --- | --- |
| structural | document class ids, counts, percentages, status words, rule ids and codes, continuity words | may be shared under any disclosure profile that shares summaries |
| movement | `mark_delta_pct`, `materiality_basis`, `fields_changed`, `mark_delta_k`, `policy_surface.parameter_set_changed` | private by default; left out of any shared change summary |
| never | any figure of the subject, document names, locators, party names | never in a summary |

Which of the three disclosure profiles (`minimal_public`, `issuer_controlled_bundle`,
`partner_authorized_bundle`) shares summaries at all is the issuer's and the producer's decision; the
profile only fixes the classes above.

## 3. Profiles and registered vocabulary values

- A registered value (an asset type, a workflow) names its defining profile in `values.*.profile`. The
  string is a profile id (`loquitur.profile.<asset_type>`). The id is documentation: no check reads it.
- Adding or changing a profile needs no schema change and no protocol change. Naming it in a vocabulary is
  a patch registration, made in `loquitur-protocol`, in a later protocol release (`spec-gaps.md` R-01). A new profile release changes only `policy_version` and the
  pack digest of new receipts.
- A new asset type or workflow value is a minor vocabulary version, approved by protocol governance, and
  needs a profile before it is registered. Only `fund_nav` and `property` exist here.
- A verifier that has no profile document still verifies everything the 0.1.0 checks cover. Policy
  evaluation is a producer-side and relying-party-side activity, not a check of the 0.1.0 verifier.
- Reason codes are a closed set. A profile finding no code can express is recorded in `spec-gaps.md`,
  never worked around with a new code.
- Terminology: "profile" here means only the vertical rulebook. Conformance profile, capability profile
  and disclosure profile are always written in full.

## 4. Claim boundary for profile text

Everything in this repository is public text and follows one rule of claims: one-person project, no company, customers,
pilots, partners, audits, production or compliance claims; verification is internal and AI-assisted and is
not an audit; no independent cryptographic review has taken place; the verdict path contains no AI (the
statement covers evaluation of the pack, not how a producer obtains `found` and `locator`); no trade-mark
sign; packages are not published; release 0.2 of the protocol is planned and is not claimed as existing. A
reference producer of bundles exists as a separate repository, `loquitur-producer`, which is to be published
with this repository or after it (`01-profile-format.md` section 8).

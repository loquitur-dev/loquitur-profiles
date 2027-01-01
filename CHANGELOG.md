# Changelog

All notable changes to `loquitur-profiles` are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

The version of this repository (`0.1.0`, the file `VERSION`) is not the version of a profile. Each profile has its own
version in its index, the version of its rules: a receipt cites its major number as `policy_version`, an integer of at
least 1, so a profile cannot be numbered `0.x`: releases before validation are labelled `1.0.0-preview.N`, and the
bare `1.0.0` is reserved for the release that has passed validation. The label does not mean that the rules are
stable or final. The
profiles are reference profiles in preview while the protocol is in preview Alpha, and the thresholds in the packs are
example parameters, not an industry standard and not advice. The repository was written with the help of AI tools;
verification is internal and is not an audit. No external review has taken place. `SECURITY.md` says how to report a
problem.

## [0.1.0] - 2027-01-01

First release of the repository. It adds the `fund_nav` profile at release `1.0.0-preview.3` and the `property`
profile at release `1.0.0-preview.2`; their digests are locked in `tests/digests.lock.json`.

### Added
- Reference profiles `fund_nav` (workflows `fund_nav_initial`, `fund_nav_update`) and `property` (workflows
  `property_pre_listing`, `property_review`), released as `1.0.0-preview.3` and `1.0.0-preview.2`: for each an evidence
  model, a policy pack, an input schema, a release descriptor and `MIGRATION.md`, and a release index per profile, which
  gives the digests. `property` covers the rent roll, debt and loan-to-value claims with the rules PR-011 to PR-015, in
  four sets by reporting cadence; `fund_nav` comes in three sets by category of fund, with the thresholds of change
  taken from CSSF Circular 24/856 by analogy.
- The pack format `loquitur.policy_pack.v2` (`docs/design/01-profile-format.md`): every number lives in a named
  parameter set and states its basis and sources; the canonical input names its set (`parameter_set`) and is
  validated against `input.schema.json` of the release, which the pack pins by digest; exact integer arithmetic with
  half a unit of the written precision; the rule kinds `part_of_whole`, `ratio_consistency`,
  `conditional_exclusion` and `claim_conflict`; `required_when` with `in` and `not_in`, failing closed; lists of date
  rules; the verdict horizon, computed by a reader.
- In the verification, change and lineage summaries a profile fills, `asset_id` is optional and descriptive, as in
  the protocol schemas. The profiles neither require nor define it, and a producer may omit it. The note is not
  normative.
- A missing required document class cites `NEEDS_REVIEW`, because the reason-code catalog has no dedicated code. A
  dedicated code is a proposal to the protocol (`docs/design/spec-gaps.md`, G-03).
- `tests/rule-vectors/`, written before the code that evaluates them, and `tools/make_rule_vectors.py`, among them
  vectors for agreement by value type, conflicts between sources in any order, comparisons with the predecessor
  that cannot be made, and the reconciliation.
- Worked examples under `docs/design/examples/`, each a bundle built by the reference producer: for `fund_nav`, two
  months of one share class and three alternative updates of the third; for `property`, one asset in March, June
  and September 2026, each review naming the run before it. `tests/test_examples.py` joins the series and states
  every code of each example.
- `tools/profilecheck.py`: checks of the releases, the indexes, the digest lock, the parameter sets and their bases,
  the rule kinds, the input schema and its keyword subset, the retired labels, the rule vectors and the synthetic
  examples (schemas of the 0.1.1 protocol and the verdict-grounds rules).
- `profiles/retired.json`: the draft releases labelled `1.0.0`, the previews labelled `1.0.0-preview.1` and the
  `fund_nav` preview labelled `1.0.0-preview.2` were never published; they are not in the indexes, and this file lists
  them with their digests so that no release reuses them. `MIGRATION.md` of each release says what changed from each.
- `tools/scan_publication.py`: a scanner for private keys, local paths, internal references and wording that
  overstates, over the tree and the history.
- `tools/release_files.py`: the release archive, a CycloneDX SBOM and `SHA256SUMS`.
- The `dependency-advisories` job of `ci.yml`: `pip_audit`, pinned, over the test and lint dependencies of
  `requirements-dev.txt`; it fails on a known advisory. The tools themselves use the standard library only.
- Adversarial and fuzz tests, and `tests/digests.lock.json`, which locks the digests and statuses of every release.
- Licenses by kind of file (`NOTICE`, and `REUSE.toml` with the texts under `LICENSES/`), `SECURITY.md`, `CONTRIBUTING.md` (Developer Certificate of Origin),
  `CODE_OF_CONDUCT.md`, `GOVERNANCE.md`, `STABILITY.md`, and `allowed_signers`, the public key that signs the
  release tags.

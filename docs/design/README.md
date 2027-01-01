# Design documents

Status: design document of the reference profiles (preview). No policy engine is described or built here.

Preview: this is a reference profile, released in preview while the protocol is in preview Alpha. The releases are
labelled `1.0.0-preview.N`: a preview label, not a validated version; a receipt cites `policy_version` 1. The label
does not mean that the rules are stable or final, and the profile is not an endorsed or industry rulebook. Every
number states its basis; a number marked `example_without_source` is an **example parameter**: not an industry
standard and not advice.

| File | Content |
| --- | --- |
| `01-profile-format.md` | files, identifiers, versioning and labels, how a release maps to `policy_id`, `policy_version` and the pack digest, canonical serialization, release index, evaluation contract, parameter sets, arithmetic, the fifteen rule kinds, the input schema, subject references and the salt, the verdict horizon, rule vectors, retired labels |
| `02-evidence-model-fund-nav.md` | claims, documents, support scale, rules and the reason code each raises, summaries, public/private effect, boundaries, parameter sets, worked examples |
| `03-evidence-model-property.md` | same structure for `property`: claims, classes, rules PR-001 to PR-015, parameter sets with the basis of each number, threats and limits |
| `04-boundaries.md` | what a profile never decides, public/private, relation to registered vocabulary values, claim boundary |
| `spec-gaps.md` | proposals against the 0.1.0 specification; none edits the 0.1.0 text |
| `examples/fund_nav/`, `examples/property/` | synthetic canonical inputs and summaries; no real names or figures |

The release files are in `../../profiles/<asset_type>/<version>/` (reference preview). Each profile has one release,
which is current: `fund_nav` `1.0.0-preview.3` and `property` `1.0.0-preview.2`; the first drafts, labelled `1.0.0`, the
first previews, labelled `1.0.0-preview.1`, and the `fund_nav` preview labelled `1.0.0-preview.2` were never published
and are listed in `../../profiles/retired.json`. These documents describe the design; the evidence model and the pack of
a release are what applies to that release. Each release carries `../../profiles/<asset_type>/<version>/MIGRATION.md`,
which says what changed from the release before, or from the retired draft.

Terminology: here "profile" means only the vertical rulebook. The other uses of the word in the 0.1.0
specification are written in full: conformance profile, capability profile, disclosure profile.

The interface with the producer of bundles (identifiers, digests, the shape of the canonical input) is described in
`01-profile-format.md` and in the evidence models.

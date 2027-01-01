# Governance

**Status:** reference profiles in preview, governance note.

This repository is maintained by one person, the copyright holder `NOTICE` names; "the maintainer" in its
documents is that person, not a team. The profiles it holds are reference profiles in preview. They are examples
of how the evidence rules of a vertical can be written and checked, not a rulebook for any market.

## What the repository owns

| Owned here | Owned elsewhere |
| --- | --- |
| The evidence models, policy packs, indexes and synthetic examples of `fund_nav` and `property` | The protocol specification, the reason-code catalog and the registered vocabularies (`loquitur-protocol`) |
| The tools and tests that check them | The verifiers and the schemas (their own repositories) |

A profile can only cite reason codes that exist in the catalog it pins. When a profile needs a finding no code
expresses, the need is recorded in `docs/design/spec-gaps.md` as a proposal to the protocol; this repository never
adds a code and never edits the specification text. Naming a profile in a registered vocabulary is a registration
made in `loquitur-protocol`, not here.

## Change discipline

1. A release is immutable. A change of any byte of a policy pack or an evidence model is a new version with new
   digests; the earlier release stays in the index as superseded.
2. `tests/digests.lock.json` locks the digests and statuses of every released version. The lock changes only when a
   new release is added, in the same commit as the migration note (`MIGRATION.md`).
3. A change to an example is a change of version too, because the examples cite the current pack digest.
4. The checks of `tools/profilecheck.py` and the tests in `tests/` must pass before a release.
5. Every number of a pack is in a parameter set and states its basis. Changing one is a new release like any other.
6. A draft label that was never published may be retired before publication: it leaves the index into
   `profiles/retired.json` with its digests, which no release may reuse.

## Versions

The repository has its own version (`VERSION`, `0.1.0` for the first release). Each profile has its own
version, the version of its rules, in its index. A profile release is immutable; a repository release collects
the profile releases at a commit.

## Published text and errata

The text of a release never changes. A correction ships as a new release, and the changelog lists it.

## Boundary discipline

The repository holds no private evidence, no real names or figures, no credentials and no service code. Examples
are synthetic. A profile never decides whether a figure is correct, whether a document is genuine, or any legal
conclusion (`docs/design/04-boundaries.md`).

## Maturity

No independent review body, foundation or appeals process exists. The maintainer decides, and a reader should know
that the person who decides is the person who wrote the profiles. The repository was written with the help of AI
tools; its verification is internal and is not an audit.

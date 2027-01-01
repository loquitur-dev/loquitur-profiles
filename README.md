# loquitur-profiles

Reference profiles for two asset types, `fund_nav` and `property`, for the Loquitur protocol. A profile is a pair of
documents: the **evidence model** (human-readable: the claims an issuer makes, the documents that support them, when a
document is stale, when two sources conflict, what counts as a material change) and the **policy pack**
(machine-readable: the rules that apply it, citing reason codes of the protocol's catalog).

## Status

- Released as a reference preview while the protocol is in preview Alpha. These are examples of how the evidence
  rules of a vertical can be written and checked. They are not a rulebook for any market and not an endorsed standard.
- Two numbers, two meanings. The repository is version `0.1.0` (the file `VERSION`), a preview like the rest of the
  protocol. Each profile has its own version in its index, the version of its rules: `1.0.0-preview.3` for `fund_nav`
  and `1.0.0-preview.2` for `property`, preview labels. A receipt cites its major number as `policy_version`, an integer
  of at least 1, so a profile cannot be numbered `0.x`; releases before validation are labelled `1.0.0-preview.N`, and
  the bare `1.0.0` is reserved for the release that has passed validation. The label does not mean that the rules are
  stable or final. Earlier preview numbers were internal drafts and were never published; their digests are listed in
  `profiles/retired.json`.
- Every number in a pack states its basis (sourced, derived, analogy, or example without source) and lives in a
  named parameter set the issuer chooses in the canonical input. A number marked as an example without source is an
  **example parameter**: it is not an industry standard and not advice. No number is a limit on a value of the subject.
- A profile never says that a figure is correct, that a document is genuine, or anything about legal status
  (`docs/design/04-boundaries.md`).
- In the summaries a profile fills, `asset_id` is optional and descriptive: the profiles neither require nor define it,
  and a producer may omit it.
- Nothing is published to a package index; the profiles are read from a clone.
- `tools/profilecheck.py` checks the shape of the releases, their digests, the input schemas, the indexes, the lock,
  the retired labels and the rule vectors, and validates the synthetic examples against the 0.1.1 schemas and the
  verdict-grounds rules VG-1 to VG-7. It does not evaluate the rules of a pack. The rules of a profile have one
  implementation, the reference producer (`loquitur-producer`); the verifiers do not rerun them. The rule vectors under
  `tests/rule-vectors/` are written for a second, independent evaluator, and the tests here recompute their
  arithmetic outcomes with exact rationals. The examples under `docs/design/examples/` were computed with the
  reference producer.
- **No independent cryptographic review of this protocol or its reference verifiers has been done yet**, and no
  independent review of the profiles or of the tools of this repository.
- **One maintainer, AI tools.** One person maintains the repository and wrote it with the help of AI tools; the
  maintainer's own testing is internal verification, not an audit ([How this project is built](#how-this-project-is-built)).
- What may change before a stable release, and how a change is announced: [`STABILITY.md`](STABILITY.md).

## How this project is built

- One person, the maintainer, maintains the profiles, their tools and their tests.
- The evidence models, the policy packs, the input schemas, the tools and the tests were written by the maintainer
  with the help of AI tools; the maintainer's own testing, the rule vectors included, is internal verification,
  not an audit.
- The maintainer reads every change before it is merged and is responsible for it. Each commit the maintainer makes
  carries the maintainer's Developer Certificate of Origin sign-off, which records that responsibility, and uses the
  no-reply address GitHub gives the maintainer's account, so that no personal address is published. A commit made by
  Dependabot, which proposes updates of pinned dependencies, carries Dependabot's own sign-off instead, and is merged
  only after the maintainer has read it.
- Continuous integration runs the tests and checks of the repository on every pull request, on every push to the
  default branch and on every tag.
- The verdict path contains no AI: a pack is data evaluated by fixed rules.
- The digests of the packs and of the input schemas are computed over the canonical form of RFC 8785, by a partial
  canonicalizer written here because the tools use the Python standard library only
  ([`docs/primitives.md`](docs/primitives.md)); it is tested against the reference test data of RFC 8785.
- The rule vectors are written for a second, independent evaluator, and the synthetic examples were computed with the
  reference producer. The maintainer wrote the packs, the vectors and the producer, so their agreement is not
  independent evidence.
- No independent security or cryptographic review of the profiles, the tools or the protocol has been done.

## Layout

```text
profiles/<asset_type>/index.json                  release index: version -> digests, status
profiles/<asset_type>/<version>/policy-pack.json  the rules; this is what a receipt cites
profiles/<asset_type>/<version>/evidence-model.md the meaning and the reasons
profiles/<asset_type>/<version>/input.schema.json the JSON Schema of the canonical input; pinned by the pack
profiles/<asset_type>/<version>/release.json      release descriptor (not hashed)
profiles/<asset_type>/<version>/MIGRATION.md      what changed from the release before, or from the retired draft
profiles/retired.json                             retired draft labels and their digests; no release may reuse them
docs/design/                                      design documents, gaps found, synthetic examples
docs/maintainers/                                 releasing and the repository layout
tools/profilecheck.py                             checks of the releases, the index, the lock and the examples
tools/make_rule_vectors.py                        writes the rule vectors; their expected outcomes are typed by hand
tools/scan_publication.py                         scanner for what must not be published
tests/rule-vectors/                               rule vectors for any evaluator of the packs
tests/vectors/                                    third-party test vectors; README.md gives their source
tests/                                            adversarial and fuzz tests, and the digest lock
```

## Releases

A release is immutable. A change of any byte of a pack or an evidence model is a new version with new digests; the
earlier release stays in the index as superseded. `tests/digests.lock.json` locks the digests and statuses of every
released version, so that altering a released file is refused even if every digest in the release is recomputed. The
lock is a file of the same tree, so a change could rewrite it too: CI therefore also compares the releases with the base
of a pull request, or with the last release tag (`python tools/profilecheck.py --no-examples --base COMMIT`), and
refuses a released pack, model, digest or status that differs from it. Each profile has one release, `fund_nav`
`1.0.0-preview.3` and `property` `1.0.0-preview.2`, with `MIGRATION.md` in its directory. The first drafts, labelled
`1.0.0`, the first previews, labelled `1.0.0-preview.1`, and the `fund_nav` preview labelled `1.0.0-preview.2` were
never published: they were removed from the indexes and listed with their digests in `profiles/retired.json`, which
`tools/profilecheck.py` holds every release to and which only grows. A release that a base commit locks may leave the
lock only into that list.

## Recomputing the digests

Three digests per release. The input schema and the evidence model come first, because the pack pins both.

1. **Evidence model.** SHA-256 of the raw bytes of `evidence-model.md`, exactly as stored (UTF-8, LF line
   endings, no BOM, final newline; `.gitattributes` keeps LF on checkout). Write it as `sha256:` followed by
   the 64 lowercase hexadecimal characters. It must equal the `evidence_model_sha256` member of
   `policy-pack.json`.
2. **Input schema.** The JCS digest of `input.schema.json`, computed as for the pack below; it must equal
   `input_contract.input_schema_sha256` of the pack.
3. **Policy pack.** Parse `policy-pack.json` as strict JSON (no duplicate member names). Serialize the parsed
   object in the canonical form of RFC 8785 (JCS), encode as UTF-8, and take the SHA-256. Write it as
   `sha256:` followed by the 64 lowercase hexadecimal characters. This is the `policy_pack_sha256` of a receipt.
   The file's own whitespace does not matter; the canonical form is what is hashed.

The pack contains only strings, integers, booleans, null, arrays and objects, with ASCII text and no
floating-point number, so JCS reduces to: object members sorted by key, no whitespace, strings and integers
as JSON writes them. `tools/profilecheck.py` refuses a pack with a character outside ASCII, so the shortcut
holds for every release it accepts.

Both values must match `index.json` and `release.json` of the same release. If either differs, the files were
changed after the release.

The 0.1.0 protocol defines no policy pack and states no preimage for `policy_pack_sha256`; the recipe above is
this repository's own. Stating it in the protocol is proposal G-02 in
[`docs/design/spec-gaps.md`](docs/design/spec-gaps.md).

## Checking a receipt against a release

Look up the receipt's `policy_pack_sha256` in `profiles/<asset_type>/index.json`. The matching release gives
the `version`; its major number must equal the receipt's integer `policy_version`. The parameter set that ran is the
`parameter_set` of the bundle's `canonical_input.json`. A superseded release is valid for
the receipts issued under it; a new run uses the current release only (`tools/profilecheck.py`, `select_release`).

A registry entry alone cannot say which release ran: it carries no pack digest, and the link check compares
`policy_version` on `MAJOR` only. The exact release is known from the receipt's digest (G-01 in
[`docs/design/spec-gaps.md`](docs/design/spec-gaps.md)).

## Running the checks

```text
python -m pip install -r requirements-dev.txt
ruff check tools tests
ruff format --check tools tests
git clone --depth 1 --branch v0.1.1 https://github.com/loquitur-dev/loquitur-protocol.git
python tools/profilecheck.py --protocol loquitur-protocol
LOQUITUR_PROTOCOL=loquitur-protocol python -m pytest -q tests
python tools/scan_publication.py --history
```

The protocol checkout supplies the reason-code catalog and the schemas the examples are validated against. Without
it, `tools/profilecheck.py --no-examples` still checks every release, the index and the lock, and the tests say which
ones they skip.

## Contributing and security

Contributions start with an issue; [`CONTRIBUTING.md`](CONTRIBUTING.md) says how, under the Developer Certificate of
Origin, and [`GOVERNANCE.md`](GOVERNANCE.md) how a change of a profile becomes a release. Report a vulnerability
privately as [`SECURITY.md`](SECURITY.md) says, never in a public issue. Conduct in the project's spaces follows
[`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).

## License

The evidence models, the files `profiles/*/*/evidence-model.md`, and the Markdown documents under `docs/design/` are
licensed under the Creative Commons Attribution 4.0 International license (CC BY 4.0); see
[`LICENSE-docs`](LICENSE-docs). The code blocks and examples inside those documents are also available under
MIT OR Apache-2.0, at your option.

The third-party test vectors under `tests/vectors/json-canonicalization/` are licensed under the Apache License,
Version 2.0 only ([`LICENSE-APACHE`](LICENSE-APACHE)); the MIT license option does not apply to them.

Every other file, the policy packs, the input schemas, the indexes, the synthetic examples, the tools, the tests and
the other Markdown documents among them, is licensed under either of

- the Apache License, Version 2.0 ([`LICENSE-APACHE`](LICENSE-APACHE)), or
- the MIT license ([`LICENSE-MIT`](LICENSE-MIT)),

at your option. [`NOTICE`](NOTICE) states which license covers which files, and [`REUSE.toml`](REUSE.toml) states
the same for each file in the REUSE format.

Patents: the Apache License, Version 2.0 includes a patent license from each contributor (its section 3). The MIT
license contains no express patent license, so a recipient who chooses MIT does not receive that patent license.
CC BY 4.0 licenses no patent rights (its section 2(b)(2)). The project makes no patent commitment beyond the licenses
themselves.

Unless you explicitly state otherwise, any contribution you intentionally submit for inclusion in this repository, as
defined in the Apache License, Version 2.0, is licensed as the file it changes: an evidence model or a Markdown
document under `docs/design/` under CC BY 4.0, and everything else dual licensed as above, without any additional
terms or conditions. Every commit carries the Developer Certificate of Origin sign-off that
[`CONTRIBUTING.md`](CONTRIBUTING.md) describes; a commit Dependabot makes carries Dependabot's own sign-off, as it
says.

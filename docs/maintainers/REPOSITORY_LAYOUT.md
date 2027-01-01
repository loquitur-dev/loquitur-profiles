# Repository layout

`loquitur-profiles` is the repository of the reference profiles of the Loquitur protocol: for each asset type an
evidence model and a policy pack, with the tools and tests that check them. It is not a Python package, not a
service, not a verifier and not an evaluator of the packs.

```text
loquitur-profiles/
├─ .github/workflows/            # ci.yml: the checks of every push, pull request and tag;
│                                # release.yml: the release build from a version tag
├─ .github/dependabot.yml        # weekly updates of the actions the workflows use
├─ .github/ISSUE_TEMPLATE/       # profile questions and profile changes
├─ .github/PULL_REQUEST_TEMPLATE.md
├─ profiles/<asset_type>/        # index.json, the release index; one directory per release with
│                                # policy-pack.json, evidence-model.md, input.schema.json,
│                                # release.json and MIGRATION.md
├─ profiles/retired.json         # retired draft labels and their digests
├─ docs/design/                  # design documents, gaps found in the protocol, synthetic examples
├─ docs/primitives.md            # the primitive written here, a partial RFC 8785 canonicalizer
├─ docs/maintainers/             # maintainer documentation: releasing and this layout
├─ tools/                        # profilecheck.py, make_rule_vectors.py, release_files.py,
│                                # scan_publication.py
├─ tests/                        # adversarial and fuzz tests, the release files, the scanner,
│                                # and the digest lock digests.lock.json
├─ tests/rule-vectors/           # rule vectors for any evaluator of the packs
├─ tests/vectors/                # third-party test vectors; README.md gives their source
├─ VERSION  requirements-dev.txt # the version of the repository; the test dependencies
├─ pyproject.toml                # the configuration of ruff, the linter and formatter
├─ .gitattributes                # byte-exact line endings for the files the digests pin
├─ REUSE.toml  LICENSES/         # the copyright and license of every file
├─ allowed_signers               # the public key that signs the release tags
├─ README.md  CHANGELOG.md  SECURITY.md  STABILITY.md  CONTRIBUTING.md
└─ GOVERNANCE.md  CODE_OF_CONDUCT.md  LICENSE-APACHE  LICENSE-MIT  LICENSE-docs  NOTICE
```

The tools use the Python standard library only. The tests need the packages of `requirements-dev.txt`, and the
tests of the synthetic examples need a checkout of `loquitur-protocol` at the tag the CI workflow pins
(`PROTOCOL_TAG` in `.github/workflows/ci.yml`), named by `LOQUITUR_PROTOCOL`. Without it those tests skip and say
so; everything else runs.

```text
python -m pip install -r requirements-dev.txt
LOQUITUR_PROTOCOL=path/to/loquitur-protocol python -m pytest -q tests
```

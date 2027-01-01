# Security policy

**Status:** reference profiles in preview, security policy.

This repository holds reference profiles, each a pair of an evidence model (text) and a policy pack (data), with
the tools and tests that check them. It is not a hosted service, not a runtime and not a package repository.

## Current status

The profiles are released as a reference preview while the protocol is in preview Alpha. The version of a profile
(`1.0.0-preview.3` for `fund_nav`, `1.0.0-preview.2` for `property`: preview labels) is the version of its rules; it
does not mean that they are stable or final. Every number in a pack states its basis; a number marked as an example
without source is an example parameter, not an industry standard and not advice.

No independent cryptographic review of this protocol or its reference verifiers has been done yet, and no
independent review of the profiles or of the tools of this repository. The repository was written by the maintainer
with the help of AI tools; the maintainer's own testing is internal verification, not an audit.

## Reportable issues

- a pack or an evidence model whose text allows a reading that overstates what a verdict shows;
- a case where a check of `tools/profilecheck.py` accepts altered input, a malformed pack, a digest that does not
  match, or a superseded release as current;
- a digest in an index that does not match the files of its release;
- a public document that would disclose private evidence;
- an example that contradicts its pack;
- a release file whose checksum, SBOM or attestation does not match what `docs/maintainers/releasing.md` says.

## Do not disclose sensitive material

Do not include real issuer evidence, private keys, credentials, personal data or confidential third-party
material in public issues, pull requests, discussions or unencrypted reports.

## How to report

**Use GitHub's private vulnerability reporting on this repository**: open the *Security* tab and choose *Report a
vulnerability*. The report is visible only to the maintainer, it carries no address that can be scraped or spoofed,
and it produces an advisory record with a fixed identifier that both sides can cite later. It is the primary
channel and needs nothing set up on your side.

If private reporting is unavailable to you, write to **security@loquitur.dev**. Keep the details of the
vulnerability out of the first message if you prefer: the maintainer replies and agrees a private channel for them.
Do not describe a vulnerability in a public issue.

## What to expect

- Acknowledgement within 5 working days.
- An assessment, including whether the maintainer considers the report in scope, within 10 working days.
- Coordinated disclosure: the maintainer agrees a publication date with you first, and credits you unless you ask
  not to be credited.
- The maintainer aims to publish a fix and an advisory within 90 days of the day the report is received, and may
  agree a different date with you.

These times are set for a project that one person maintains, with no one who stands in for the maintainer. A report
that arrives while the maintainer is away waits for their return, so its acknowledgement and assessment can come
later than the times above; the 90 days still count from the day the report is received. The 90 days follow the
deadline that Google Project Zero's vulnerability disclosure policy set when it was read on 20 November 2026
(<https://projectzero.google/vulnerability-disclosure-policy.html>). That page announces shorter deadlines from
2 February 2027, which this policy has not adopted. The steps of receiving, assessing, fixing and disclosing a report
are based on ISO/IEC 29147 (vulnerability disclosure) and ISO/IEC 30111 (vulnerability handling processes); this is
not a claim of conformance to either standard.

## Advisories and identifiers

A confirmed vulnerability is published as a GitHub security advisory of this repository, which carries a `GHSA-`
identifier. When it affects a released version, the maintainer requests a CVE identifier for it through GitHub. The
advisory names the affected versions and the version or commit that fixes it, and the fix is listed in
`CHANGELOG.md` under `Security`.

## Checking a release

Releases are built by `.github/workflows/release.yml`, which attaches `SHA256SUMS` and a CycloneDX SBOM to the
release files and records a GitHub artifact attestation for each of them;
[`docs/maintainers/releasing.md`](docs/maintainers/releasing.md) says how to check them, and how to check the
signature of the release tag.

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x | fixes on the default branch only |

This is a pre-1.0 preview. Fixes land on the default branch, and the next release of the repository carries them;
no earlier release receives a backport. A released profile never changes: a fix is a new profile release with new
digests, and the earlier release stays in the index as superseded.

## Scope

In scope: the packs, the evidence models, the input schemas, the indexes, the tools, the tests and the release
files of this repository. A flaw in the protocol specification or in a verifier is reported on the repository that
owns it. If you are not
sure which repository a report belongs to, report it here and say so; the maintainer coordinates the fixes.

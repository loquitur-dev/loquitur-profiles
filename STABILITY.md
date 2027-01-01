# Stability of the preview

This file says how `loquitur-profiles` can change and how a change is announced. The policy of the four
repositories of the protocol is
[`STABILITY.md`](https://github.com/loquitur-dev/loquitur-protocol/blob/main/STABILITY.md) of `loquitur-protocol`;
its section on profiles names the gates of a profile's first stable release.

## What may change

The repository is a preview at version `0.1.0` (the file `VERSION`). A later 0.x release of the repository may change
the pack format, the input schemas of new releases, the tools, the checks and the layout of the repository, and does
not promise that what it contains will be kept.

A released profile does not change. A change of any byte of a pack, an evidence model or an input schema is a new
profile release with new digests, and the earlier release stays in its index as superseded, valid for the receipts
issued under it. No release has a retired digest (`profiles/retired.json`). A label is retired for one profile: a
retired label `1.0.0-preview.N` is not given to another release of that profile, and may name a release of another
profile. The bare `1.0.0`, which the retired drafts used, is reserved for the release that passes validation, which has
other bytes.

## Profile versions

A profile's version is the version of its rules. A receipt cites its major number as `policy_version`, an integer
of at least 1, so a profile cannot be numbered `0.x`: releases before validation are labelled `1.0.0-preview.N`, and
the bare `1.0.0` is reserved for the release that has passed validation. The gates of that release are the ones the
protocol's policy names for a profile: review by practitioners of its domain, and a trial on real data.

## How a change is announced

- Each release of the repository lists its changes in `CHANGELOG.md`.
- Each profile release has a `MIGRATION.md` in its directory, which says what changed from the release before.
- Each release has release notes on its GitHub release.

## Real assets

Nothing in this repository should be used for real assets, or for decisions of real value, before an independent
review of the profiles and an independent security review of the specification and of the implementations have been
done. No such review has been done for any release so far.

## What this policy does not promise

It sets no date for any release and no notice period before a change.

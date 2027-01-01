# Contributing to loquitur-profiles

**Status:** reference profiles in preview, contributor guide.

This repository holds reference profiles and the tools that check them. Contributions that make an evidence model
clearer, a pack more precise, or the checks and the tests stronger are welcome. Every number in a pack states its
basis; proposing a source for a number marked as an example, or a different number, is welcome as an issue, and any
change lands as a new release (`GOVERNANCE.md`). A change of a rule comes with its rule vectors, written before the
code that evaluates them.

## Non-goals

- a new reason code (the catalog belongs to the protocol; record the need in `docs/design/spec-gaps.md`);
- a new asset type or workflow (a registration in `loquitur-protocol`, with a profile behind it);
- real issuer evidence, real names, real figures or identifiers in examples;
- service or application code.

## Contributions during the preview

External contributions start with an issue. A pull request is welcome under the Developer Certificate of Origin
when it is tied to an issue the maintainer has accepted.

## Pull request expectations

State in the pull request: which profile and which file change; whether any digest or any released file changes
(a released file must not); what checks were run; what remains unverified.

Run the checks before you open the pull request:

```
python -m pip install -r requirements-dev.txt
python tools/profilecheck.py --protocol PATH_TO_LOQUITUR_PROTOCOL_AT_TAG_V0.1.1
LOQUITUR_PROTOCOL=PATH_TO_LOQUITUR_PROTOCOL_AT_TAG_V0.1.1 python -m pytest -q tests
```

`PATH_TO_LOQUITUR_PROTOCOL_AT_TAG_V0.1.1` is a clone of the tag `v0.1.1` of `loquitur-protocol`. Without it the
examples are not checked, and the tests say so.

## Merging

Pull requests are merged with **"Rebase and merge" only**, Dependabot's included. The commits land on `main` as they
were checked, each with its own author and sign-off. The other two buttons write a commit that was never checked:
"Create a merge commit" writes a commit with no sign-off, and "Squash and merge" repeats the author's sign-off once
per commit and adds a co-author trailer for each other author. `tools/scan_publication.py --history` refuses each of
them, on `main` and for every later release, so the checks stay strict and the merge method follows them. The
maintainer disables merge commits and squash merging in the repository settings
(`docs/maintainers/releasing.md`). A pull request whose commits should be combined is rebased and squashed by its
author before the merge, each resulting commit signed off once.

## Developer Certificate of Origin

Contributions are made under the Developer Certificate of Origin 1.1 (https://developercertificate.org/). Every
commit, the maintainer's own included, carries a sign-off line whose name and address match the commit's author.
`git commit -s` adds the line:

```
Signed-off-by: Your Name <your.email@example.com>
```

A commit Dependabot makes carries Dependabot's own sign-off, `Signed-off-by: dependabot[bot] <support@github.com>`,
whose address is not its author address; `tools/scan_publication.py` accepts that line for the commits Dependabot
authors, and only for those.

The sign-off certifies that the contributor wrote the change or otherwise has the right to submit it under the
licenses the next section names. There is no separate contributor agreement.

## License

Unless you explicitly state otherwise, any contribution you intentionally submit for inclusion in this repository,
as defined in the Apache License, Version 2.0, is licensed as the file it changes, without any additional terms or
conditions:

- a change to an evidence model or to a Markdown document under `docs/design/`, under the Creative Commons
  Attribution 4.0 International license (`LICENSE-docs`); its code blocks and examples are also available under
  MIT OR Apache-2.0;
- any other change is dual licensed under the Apache License, Version 2.0 (`LICENSE-APACHE`) or the MIT license
  (`LICENSE-MIT`), at the recipient's option.

Copyright and licensing are as `NOTICE` states them.

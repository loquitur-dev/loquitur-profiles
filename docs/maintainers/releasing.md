# Releasing

**Status:** reference profiles in preview. A release here is the tree at a signed tag, with a few files built from it.

## What a release carries

| File | What it is |
| --- | --- |
| `loquitur-profiles-X.Y.Z.tar.gz` | the files git tracks at the tag, in a fixed order with fixed metadata, in a gzip file with no compression |
| `loquitur-profiles-X.Y.Z.cdx.json` | a CycloneDX 1.5 SBOM: one component per file, its SHA-256 and its license; no dependency is listed, because the release files are documents, data and standard-library scripts |
| `SHA256SUMS` | the SHA-256 of every other release file |
| `LICENSE-APACHE`, `LICENSE-MIT`, `LICENSE-docs`, `NOTICE` | the licenses, as in the tree |

`X.Y.Z` is the version of the repository, the file `VERSION` (`python tools/release_files.py version`), not the version of
a profile. The same commit gives the same bytes on any supported Python: the gzip layer is written by
`tools/release_files.py` in stored deflate blocks, with no compression, because zlib and zlib-ng compress the same
tar to different bytes. `tests/test_release_files.py` builds twice, once with the zlib compressor disabled, and compares.

## Merging pull requests

Pull requests are merged with "Rebase and merge" only (`CONTRIBUTING.md`, Merging). A merge commit has no sign-off
and a squash merge repeats the sign-off or adds co-author trailers; `python tools/scan_publication.py --history`
refuses both, and CI runs it on every push to `main` and for every tag, so one such merge would block every later
release until history is rewritten. The repository settings say the same (Settings, General, Pull Requests): "Allow
merge commits" and "Allow squash merging" off, "Allow rebase merging" on.

## The first publication

The repository the work was done in is never pushed: its history holds drafts and commits that were never reviewed for
publication. The public repository starts from **one commit** whose tree is exactly the reviewed tree.

1. The reviewed tip is a commit `R` of the working repository whose tree was reviewed and whose checks pass
   (`python tools/profilecheck.py --protocol PATH`, the tests, `python tools/scan_publication.py`).
2. A new, empty directory receives that tree and nothing else:

   ```bash
   git init -b main PUBLIC
   git -C WORK archive R | tar -x -C PUBLIC
   ```

   No file of the repository carries the `export-ignore` attribute, so the archive holds every tracked file; the
   comparison of step 4 would show one that is missing.
3. The tree is committed once, authored and committed by the maintainer, with exactly one sign-off of the same identity
   and no other trailer:

   ```bash
   cd PUBLIC
   git add -A
   git -c user.name="Andrea Venè" -c user.email="159710238+anvendev@users.noreply.github.com" \
     commit -s -m "Add loquitur-profiles 0.1.0"
   ```

4. Before anything is pushed:

   ```bash
   git rev-list --count HEAD                      # prints: 1
   python tools/scan_publication.py --history     # no finding over that one-commit history
   test "$(git rev-parse HEAD^{tree})" = "$(git -C WORK rev-parse R^{tree})"
   ```

   Equal tree ids mean the same paths, the same bytes and the same modes as the reviewed tip.
5. Only then is the remote of the public repository added and `main` pushed; the publication statements of step 2 of the
   next section are set in a commit on the public repository, and the tag follows. The working repository keeps its own
   history, and no commit of it is pushed.

## Making a release

1. The checks pass: `python tools/profilecheck.py --protocol PATH`, the tests, `python tools/scan_publication.py --history`.
2. `CHANGELOG.md` has a section `## [X.Y.Z] - date`, with the real date (the placeholder `(date set at publication)`
   is refused for a tag), and `tests/digests.lock.json` lists every profile release.
   Every `index.json` and `release.json` carries the statement
   `Published at https://github.com/loquitur-dev/loquitur-profiles` in `publication`, set in a commit on the
   public repository before the tag: `python tools/release_files.py check --tag vX.Y.Z` refuses a tag while any
   of them says `Not published: kept in a local repository.`, and refuses statements that differ at any time.
   The two files are not hashed, so the switch changes no digest.
3. The maintainer signs the tag, checks it locally, and pushes it alone:

   ```bash
   git tag -s vX.Y.Z -m "loquitur-profiles X.Y.Z"
   git cat-file -t vX.Y.Z   # prints: tag
   git tag -v vX.Y.Z        # the signature is good, made with the maintainer's key
   git push origin vX.Y.Z
   ```

4. `.github/workflows/release.yml` checks that the tag is annotated, signed, verified by GitHub and on the default
   branch, runs the repository's checks on that commit, builds the files, attests each of them, and opens a **draft**
   release. Publishing the draft, as a pre-release, is the maintainer's act. A manual run of the workflow on a branch
   is a dry run: it builds and sums the files, attests none of them and creates no release.

## Checking a release

```text
sha256sum --strict -c SHA256SUMS
gh attestation verify loquitur-profiles-X.Y.Z.tar.gz --repo loquitur-dev/loquitur-profiles \
  --source-ref refs/tags/vX.Y.Z \
  --signer-workflow loquitur-dev/loquitur-profiles/.github/workflows/release.yml
```

The second command shows that GitHub built the file with the repository's release workflow from the tag `vX.Y.Z`;
without `--source-ref` and `--signer-workflow` it would accept an attestation made from any ref or workflow of the
repository. It does not show that the profiles are right. A tag signature that GitHub verifies shows that the tag
was made with a key registered to the tagger's account, not who holds that key.

The tag signature is checked in a clone with `git tag -v vX.Y.Z`, given the maintainer's public key, as the next
section says.

## The tag signing key

Release tags are signed with an SSH key of type Ed25519. Git signs and checks tags with SSH keys
(`gpg.format ssh`), and GitHub marks a tag verified when the key is registered as a signing key of the tagger's
account, so checking a tag needs OpenSSH and no separate keyring. Ed25519 is the default key type of `ssh-keygen`
since OpenSSH 9.5; its keys are short and its signatures deterministic.

The public key is in [`allowed_signers`](../../allowed_signers) at the root of the repository, in the format
`ssh-keygen -Y verify` reads, with the fingerprint `SHA256:4WAMelc+PPO06QWEHksu8jL1ws8VugHQGB9lBaq8/Fg`. The same
file is in each Loquitur repository that signs release tags. A tag is checked in a clone with:

```bash
git -c gpg.ssh.allowedSignersFile=allowed_signers tag -v vX.Y.Z
```

A copy of `allowed_signers` taken from the same clone as the tag shows only that the two agree. Compare the
fingerprint with the one in another repository of the project, or with the key GitHub lists for the maintainer's
account, before relying on it.

### If the signing key is compromised

1. The maintainer removes the key from the signing keys of the GitHub account, so that a new tag signed with it is
   no longer shown as verified. GitHub keeps the verification it recorded when an earlier tag or commit was pushed,
   so tags made before the removal may still show as verified: the list of step 3 is what a reader relies on.
2. The maintainer announces the compromise on loquitur.dev and in a security advisory on each repository, with the
   date from which the key is no longer trusted and the fingerprint of the key.
3. The announcement lists every release tag signed with the key, in every repository, and says for each whether it
   was made before that date.
4. A new key is added to `allowed_signers` of every repository, in a commit that names both fingerprints. The old
   key stays in the file with the option `valid-before="YYYYMMDD"`, the date from which it is no longer trusted, so
   that `git tag -v` still checks the tags made before that date. Git compares that date with the date the tag
   states, which whoever signs the tag chooses, so the option does not prove when a tag was made: the list of step 3
   is what tells a reader which tags to trust.
5. Tags are never moved, deleted or signed again: a release whose tag is in doubt is followed by a new patch release
   signed with the new key, and the changelog says why.

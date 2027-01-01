"""The files of a release of this repository, their SBOM and their checksums.

    python tools/release_files.py version            # the version of the repository (the file VERSION)
    python tools/release_files.py names              # the names of the release files, one per line
    python tools/release_files.py sbom-name
    python tools/release_files.py check [--tag vX.Y.Z]
    python tools/release_files.py build DIR          # the archive and the license files
    python tools/release_files.py sbom DIR           # CycloneDX 1.5 JSON for the files in DIR
    python tools/release_files.py sums DIR           # SHA256SUMS over every other file in DIR

The release is built from the files git tracks, in a fixed order with fixed metadata, and the gzip layer is written
here, in stored (uncompressed) deflate blocks, rather than by the zlib the interpreter links: zlib and zlib-ng compress
the same tar to different bytes, so a compressed archive would depend on the Python build. The same commit therefore
gives the same bytes on any Python this repository supports. Standard library and git only. Nothing here publishes
anything.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
import struct
import uuid
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import profilecheck as pc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LICENSE_FILES = ("LICENSE-APACHE", "LICENSE-MIT", "LICENSE-docs", "NOTICE")
NAME = "loquitur-profiles"
# NOTICE: the evidence models and the design documents are CC BY 4.0, the third-party test vectors under
# tests/vectors/ Apache-2.0 only, every other file MIT OR Apache-2.0. The archive holds all three kinds, so it, and
# the repository as a whole, carry the three expressions.
CODE_LICENSE = "MIT OR Apache-2.0"
DOCS_LICENSE = "CC-BY-4.0"
VECTORS_LICENSE = "Apache-2.0"
ARCHIVE_LICENSE = "(%s) AND %s AND %s" % (CODE_LICENSE, DOCS_LICENSE, VECTORS_LICENSE)
# CHANGELOG.md carries this in place of a date until the release is made; a tag refuses it.
DATE_PLACEHOLDER = "(date set at publication)"


class ReleaseError(Exception):
    pass


def version(root: Path = ROOT) -> str:
    """The version of the repository: the file VERSION. It is not the version of a profile; the profiles keep their
    own versions, the versions of their rules, listed in their indexes."""
    try:
        v = (root / "VERSION").read_text(encoding="utf-8").strip()
    except OSError as ex:
        raise ReleaseError("VERSION cannot be read: %s" % ex) from None
    if not pc.SEMVER.match(v):
        raise ReleaseError("VERSION is not MAJOR.MINOR.PATCH: %r" % v)
    return v


def profile_releases(root: Path = ROOT) -> dict:
    """The current release of each profile, from its index."""
    found = {}
    for asset in pc.ASSET_TYPES:
        errs = pc.check_index(root / "profiles" / asset)
        if errs:
            raise ReleaseError("index of %s is not valid: %s" % (asset, "; ".join(errs)))
        found[asset] = pc.load_file(root / "profiles" / asset / "index.json")["releases"][-1]["version"]
    return found


def archive_name(root: Path = ROOT) -> str:
    return "%s-%s.tar.gz" % (NAME, version(root))


def sbom_name(root: Path = ROOT) -> str:
    return "%s-%s.cdx.json" % (NAME, version(root))


def names(root: Path = ROOT) -> list[str]:
    return sorted([archive_name(root), sbom_name(root), "SHA256SUMS", *LICENSE_FILES])


def tracked(root: Path) -> list[str]:
    p = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, check=True)
    return sorted(x for x in p.stdout.decode("utf-8").split("\0") if x)


def publication_errors(root: Path, tag: str | None) -> list[str]:
    """Every index.json and release.json carries the same publication statement, and a tag carries the published
    one: a release tag is made on the public repository, so its files must not say they are kept locally."""
    found = {}
    for asset in pc.ASSET_TYPES:
        pdir = root / "profiles" / asset
        paths = [pdir / "index.json"] + sorted(pdir.glob("*/release.json"))
        for path in paths:
            try:
                doc = pc.load_file(path)
            except pc.ProfileError as ex:
                return ["%s: %s" % (path.relative_to(root).as_posix(), ex)]
            found[path.relative_to(root).as_posix()] = doc.get("publication") if isinstance(doc, dict) else None
    errors = []
    if len(set(found.values())) != 1:
        errors.append("the publication statements differ: %s" % ", ".join("%s %r" % kv for kv in sorted(found.items())))
    if tag is not None:
        wrong = sorted(k for k, v in found.items() if v != pc.PUBLICATION_VALUES[1])
        if wrong:
            errors.append("a tag needs the statement %r in %s" % (pc.PUBLICATION_VALUES[1], ", ".join(wrong)))
    return errors


def check(root: Path, tag: str | None) -> list[str]:
    errors = []
    try:
        v = version(root)
    except (ReleaseError, pc.ProfileError) as ex:
        return [str(ex)]
    if tag is not None and tag != "v" + v:
        errors.append("the tag %s is not v%s, the version in VERSION" % (tag, v))
    try:
        changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    except OSError as ex:
        return errors + ["CHANGELOG.md cannot be read: %s" % ex]
    head = r"^## \[%s\] - " % re.escape(v)
    if not re.search(head + r"(?:[0-9]{4}-[0-9]{2}-[0-9]{2}|%s)$" % re.escape(DATE_PLACEHOLDER), changelog, re.M):
        errors.append("CHANGELOG.md has no section for %s with a date or the placeholder" % v)
    elif tag is not None and not re.search(head + r"[0-9]{4}-[0-9]{2}-[0-9]{2}$", changelog, re.M):
        errors.append("CHANGELOG.md still has the date placeholder: a tag needs the date of the release")
    try:
        profile_releases(root)
    except (ReleaseError, pc.ProfileError) as ex:
        errors.append(str(ex))
    errors += pc.check_repo(root, None)
    errors += publication_errors(root, tag)
    for f in LICENSE_FILES:
        if not (root / f).is_file():
            errors.append("missing %s" % f)
    return errors


STORED_BLOCK = 0xFFFF


def gzip_stored(data: bytes) -> bytes:
    """A gzip member (RFC 1952) holding `data` in stored deflate blocks (RFC 1951 section 3.2.4): no compression,
    so the bytes depend only on `data`. The header has no name, mtime 0, no extra flags and OS 255 (unknown); the
    trailer is the CRC-32 and the length modulo 2^32. zlib.crc32 is the CRC of RFC 1952, the same on every build."""
    # ID1 ID2, CM 8 (deflate), FLG 0, MTIME 0, XFL 0, OS 255
    out = bytearray([0x1F, 0x8B, 8, 0, 0, 0, 0, 0, 0, 255])
    pos = 0
    while True:
        chunk = data[pos : pos + STORED_BLOCK]
        pos += len(chunk)
        final = pos >= len(data)
        out += bytes([1 if final else 0]) + struct.pack("<HH", len(chunk), len(chunk) ^ 0xFFFF) + chunk
        if final:
            break
    out += struct.pack("<II", zlib.crc32(data) & 0xFFFFFFFF, len(data) & 0xFFFFFFFF)
    return bytes(out)


def build(root: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    v = version(root)
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for f in tracked(root):
            data = (root / f).read_bytes()
            ti = tarfile.TarInfo("%s-%s/%s" % (NAME, v, f))
            ti.size = len(data)
            ti.mtime = 0
            ti.mode = 0o644
            ti.uid = ti.gid = 0
            ti.uname = ti.gname = ""
            tar.addfile(ti, io.BytesIO(data))
    (out / archive_name(root)).write_bytes(gzip_stored(raw.getvalue()))
    for f in LICENSE_FILES:
        (out / f).write_bytes((root / f).read_bytes())


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sbom(root: Path, out: Path) -> None:
    v = version(root)
    archive = out / archive_name(root)
    if not archive.is_file():
        raise ReleaseError("build the files first: %s is missing" % archive.name)
    comps = []
    for n in names(root):
        if n in ("SHA256SUMS", sbom_name(root)):
            continue
        p = out / n
        if not p.is_file():
            raise ReleaseError("%s is missing" % n)
        if n == archive_name(root):
            lic = ARCHIVE_LICENSE
        else:
            lic = DOCS_LICENSE if n == "LICENSE-docs" else CODE_LICENSE
        comps.append(
            {
                "type": "file",
                "bom-ref": n,
                "name": n,
                "version": v,
                "hashes": [{"alg": "SHA-256", "content": file_sha256(p)}],
                "licenses": [{"expression": lic}],
            }
        )
    doc = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        # derived from the archive digest, so the same commit gives the same document
        "serialNumber": "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "%s/%s/%s" % (NAME, v, file_sha256(archive)))),
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "bom-ref": "%s@%s" % (NAME, v),
                "name": NAME,
                "version": v,
                "licenses": [{"expression": ARCHIVE_LICENSE}],
            },
            "properties": [{"name": "status", "value": "reference preview; verification is internal and not an audit"}]
            + [{"name": "profile:%s" % a, "value": r} for a, r in sorted(profile_releases(root).items())],
        },
        "components": comps,
        "dependencies": [{"ref": "%s@%s" % (NAME, v), "dependsOn": []}],
    }
    (out / sbom_name(root)).write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")


def sums(root: Path, out: Path) -> None:
    lines = []
    for n in names(root):
        if n == "SHA256SUMS":
            continue
        p = out / n
        if not p.is_file():
            raise ReleaseError("%s is missing" % n)
        lines.append("%s  %s" % (file_sha256(p), n))
    (out / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["version", "names", "sbom-name", "check", "build", "sbom", "sums"])
    ap.add_argument("directory", nargs="?")
    ap.add_argument("--tag")
    ap.add_argument("--root", default=str(ROOT))
    args = ap.parse_args(argv)
    root = Path(args.root)
    try:
        if args.command == "version":
            print(version(root))
        elif args.command == "names":
            print("\n".join(names(root)))
        elif args.command == "sbom-name":
            print(sbom_name(root))
        elif args.command == "check":
            errors = check(root, args.tag)
            for e in errors:
                print("FAIL", e)
            print("failures: %d" % len(errors))
            return 1 if errors else 0
        else:
            if not args.directory:
                ap.error("a directory is needed")
            {"build": build, "sbom": sbom, "sums": sums}[args.command](root, Path(args.directory))
    except (ReleaseError, pc.ProfileError, subprocess.CalledProcessError, OSError) as ex:
        print("error: %s" % ex, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

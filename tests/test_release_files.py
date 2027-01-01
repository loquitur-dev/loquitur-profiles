"""Tests of the release files and of the workflows that build them, on copies of this repository."""

import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import release_files as rf  # noqa: E402


def set_publication(root: Path, statement: str) -> None:
    for path in sorted((root / "profiles").glob("*/index.json")) + sorted((root / "profiles").glob("*/*/release.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["publication"] = statement
        path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")


class ReleaseFiles(unittest.TestCase):
    def test_build_is_reproducible_and_complete(self):
        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t) / "a", Path(t) / "b"
            for out in (a, b):
                rf.build(ROOT, out)
                rf.sbom(ROOT, out)
                rf.sums(ROOT, out)
            self.assertEqual(sorted(p.name for p in a.iterdir()), rf.names(ROOT))
            for n in rf.names(ROOT):
                self.assertEqual((a / n).read_bytes(), (b / n).read_bytes(), n)

    def test_the_archive_does_not_depend_on_the_zlib_of_the_interpreter(self):
        # zlib and zlib-ng compress the same bytes differently, so the build must not call a compressor: with every
        # compressor of the zlib module disabled the build gives the same bytes, which gzip reads back.
        import gzip
        import zlib
        from unittest import mock

        def refuse(*a, **k):
            raise AssertionError("the build called the zlib compressor")

        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t) / "a", Path(t) / "b"
            rf.build(ROOT, a)
            with mock.patch.object(zlib, "compressobj", refuse), mock.patch.object(zlib, "compress", refuse):
                rf.build(ROOT, b)
            name = rf.archive_name(ROOT)
            self.assertEqual((a / name).read_bytes(), (b / name).read_bytes())
            with tarfile.open(a / name, "r:gz") as tar:
                self.assertEqual(len(tar.getmembers()), len(rf.tracked(ROOT)))
        for data in (b"", b"x", bytes(range(256)) * 600, b"a" * 0xFFFF, b"a" * 0x10000):
            with self.subTest(len(data)):
                self.assertEqual(gzip.decompress(rf.gzip_stored(data)), data)

    def test_sbom_and_sums(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            rf.build(ROOT, out)
            rf.sbom(ROOT, out)
            rf.sums(ROOT, out)
            doc = json.loads((out / rf.sbom_name(ROOT)).read_text(encoding="utf-8"))
            self.assertEqual(doc["bomFormat"], "CycloneDX")
            self.assertRegex(doc["serialNumber"], r"^urn:uuid:[0-9a-f-]{36}$")
            self.assertTrue(all(c["hashes"][0]["alg"] == "SHA-256" for c in doc["components"]))
            # the archive holds CC BY 4.0 documents and Apache-2.0-only test vectors beside the MIT OR Apache-2.0
            # files (NOTICE)
            both = "(MIT OR Apache-2.0) AND CC-BY-4.0 AND Apache-2.0"
            self.assertEqual(doc["metadata"]["component"]["licenses"], [{"expression": both}])
            lic = {c["name"]: c["licenses"][0]["expression"] for c in doc["components"]}
            self.assertEqual(lic[rf.archive_name(ROOT)], both)
            self.assertEqual(lic["LICENSE-docs"], "CC-BY-4.0")
            self.assertEqual(lic["LICENSE-MIT"], "MIT OR Apache-2.0")
            lines = (out / "SHA256SUMS").read_text(encoding="utf-8").strip().split("\n")
            self.assertEqual([x.split("  ")[1] for x in lines], [n for n in rf.names(ROOT) if n != "SHA256SUMS"])
            for line in lines:
                digest, name = line.split("  ")
                self.assertEqual(rf.file_sha256(out / name), digest)

    def test_archive_holds_exactly_the_tracked_files(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            rf.build(ROOT, out)
            with tarfile.open(out / rf.archive_name(ROOT), "r:gz") as tar:
                members = sorted(m.name.split("/", 1)[1] for m in tar.getmembers())
                self.assertTrue(all(m.mtime == 0 and m.uid == 0 for m in tar.getmembers()))
            self.assertEqual(members, rf.tracked(ROOT))

    def test_the_version_is_the_repository_version_not_a_profile_version(self):
        self.assertEqual(rf.version(ROOT), "0.1.0")
        self.assertEqual(rf.profile_releases(ROOT), {"fund_nav": "1.0.0-preview.3", "property": "1.0.0-preview.2"})
        self.assertEqual(rf.names(ROOT)[0:2], ["LICENSE-APACHE", "LICENSE-MIT"])
        self.assertIn("loquitur-profiles-0.1.0.tar.gz", rf.names(ROOT))

    def test_check_refuses_a_wrong_tag_and_a_placeholder_date(self):
        self.assertEqual(rf.check(ROOT, None), [])
        for tag in ("v9.9.9", "0.1.0", "v1.0.0", "v0.1"):
            with self.subTest(tag):
                self.assertTrue(rf.check(ROOT, tag))
        # the placeholder and the local statement are accepted without a tag and refused with one
        self.assertEqual([e for e in rf.check(ROOT, "v0.1.0") if "placeholder" not in e and "a tag needs" not in e], [])
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            for f in ("VERSION", "CHANGELOG.md", "LICENSE-APACHE", "LICENSE-MIT", "LICENSE-docs", "NOTICE"):
                shutil.copy(ROOT / f, root / f)
            shutil.copytree(ROOT / "profiles", root / "profiles")
            (root / "tests").mkdir()
            shutil.copy(ROOT / "tests" / "digests.lock.json", root / "tests" / "digests.lock.json")
            shutil.copytree(ROOT / "tests" / "rule-vectors", root / "tests" / "rule-vectors")
            text = (root / "CHANGELOG.md").read_text(encoding="utf-8").replace(rf.DATE_PLACEHOLDER, "2026-12-31")
            (root / "CHANGELOG.md").write_text(text, encoding="utf-8", newline="\n")
            # the tag also needs the published statement in every index.json and release.json
            # the repository carries either statement, before and after its publication
            set_publication(root, rf.pc.PUBLICATION_VALUES[0])
            self.assertTrue(any("a tag needs the statement" in e for e in rf.check(root, "v0.1.0")))
            set_publication(root, rf.pc.PUBLICATION_VALUES[1])
            self.assertEqual(rf.check(root, "v0.1.0"), [])
            (root / "VERSION").write_text("not-a-version\n", encoding="utf-8")
            self.assertTrue(rf.check(root, None))

    def test_the_publication_statements_agree_and_a_tag_needs_the_published_one(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            shutil.copytree(ROOT / "profiles", root / "profiles")
            self.assertEqual(rf.publication_errors(root, None), [])
            set_publication(root, rf.pc.PUBLICATION_VALUES[0])
            self.assertEqual(rf.publication_errors(root, None), [])
            self.assertTrue(rf.publication_errors(root, "v0.1.0"))
            set_publication(root, rf.pc.PUBLICATION_VALUES[1])
            self.assertEqual(rf.publication_errors(root, "v0.1.0"), [])
            self.assertEqual(rf.publication_errors(root, None), [])
            # one file left behind: refused with and without a tag
            path = root / "profiles" / "property" / "1.0.0-preview.2" / "release.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["publication"] = rf.pc.PUBLICATION_VALUES[0]
            path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")
            self.assertTrue(rf.publication_errors(root, None))
            self.assertTrue(rf.publication_errors(root, "v0.1.0"))

    def test_changelog_uses_keep_a_changelog_sections(self):
        text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        kinds = {"Added", "Changed", "Deprecated", "Removed", "Fixed", "Security"}
        for heading in re.findall(r"(?m)^### (.+)$", text):
            with self.subTest(heading):
                self.assertIn(heading, kinds)
        # the version of VERSION has a section, dated or still with the placeholder, and no other heading level
        self.assertRegex(text, r"(?m)^## \[%s\] - " % re.escape(rf.version(ROOT)))
        self.assertEqual(re.findall(r"(?m)^#### ", text), [])

    def test_a_missing_file_stops_the_sbom(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(rf.ReleaseError):
                rf.sbom(ROOT, Path(t))


class Workflows(unittest.TestCase):
    def test_workflows_are_pinned_and_least_privilege(self):
        try:
            import yaml
        except ImportError:
            # requirements-dev.txt installs pyyaml, so in CI a missing module is a failure, not a skip.
            if os.environ.get("CI"):
                self.fail("pyyaml is not installed; requirements-dev.txt lists it")
            self.skipTest("pyyaml is not installed")
        for name in ("ci.yml", "release.yml"):
            text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            doc = yaml.safe_load(text)
            self.assertIn("jobs", doc, name)
            for line in text.split("\n"):
                s = line.strip()
                if s.startswith("- uses:") or s.startswith("uses:"):
                    ref = s.split("uses:", 1)[1].strip()
                    if ref.startswith("./"):
                        continue
                    self.assertRegex(ref, r"@[0-9a-f]{40}\b", "%s: action not pinned by commit: %s" % (name, ref))
        rel = yaml.safe_load((ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8"))
        self.assertEqual(rel["permissions"], {})
        # Only a tag push attests: a dry run builds files under the release names from a branch.
        attests = [s for s in rel["jobs"]["attest"]["steps"] if str(s.get("uses", "")).startswith("actions/attest@")]
        self.assertEqual(len(attests), 2)
        for step in attests:
            self.assertEqual(step.get("if"), "github.event_name == 'push'", step.get("name"))
        # The protocol checkout is pinned by its full commit id and compared in full.
        ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
        self.assertRegex(ci["env"]["PROTOCOL_COMMIT"], r"^[0-9a-f]{40}$")
        ci_text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertNotIn("--short", ci_text)
        self.assertIn('rev-parse HEAD)"', ci_text)
        self.assertEqual(rel[True]["push"]["tags"], ["v[0-9]+.[0-9]+.[0-9]+"]) if True in rel else None


if __name__ == "__main__":
    unittest.main()

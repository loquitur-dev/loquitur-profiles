"""Tests of the publication scanner, on temporary git repositories.

This file is the same, byte for byte, in each repository that carries tools/scan_publication.py.
"""

from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import scan_publication as sp  # noqa: E402

STEP_NAME = "Publication scanner over the tree and the history"

# Synthetic identities: the scanner holds no name or address, only the rule that a commit signs off its author.
GIT = ["git", "-c", "user.name=Ada Example", "-c", "user.email=ada@example.com"]
SIGNED = "Signed-off-by: Ada Example <ada@example.com>"
OTHER = ["git", "-c", "user.name=Someone Else", "-c", "user.email=someone@example.com"]
BOT = ["git", "-c", "user.name=dependabot[bot]", "-c", "user.email=49699333+dependabot[bot]@users.noreply.github.com"]
# An invented work-file name, which names no real document.
INVENTED_WORK_FILE = "ALPHA-BETA-GAMMA.txt"


def run(cwd: Path, *args: str) -> None:
    subprocess.run(args, cwd=cwd, check=True, capture_output=True)


def rev(d: Path, what: str = "HEAD") -> str:
    return subprocess.run(["git", "rev-parse", what], cwd=d, check=True, capture_output=True, text=True).stdout.strip()


def make_repo(
    d: Path, files: dict[str, str | bytes], message: str = "Add files\n\n" + SIGNED, author: bool = True
) -> None:
    run(d, "git", "init", "-q")
    run(d, "git", "config", "core.autocrlf", "false")
    for name, content in files.items():
        p = d / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    run(d, "git", "add", "-A")
    run(d, *(GIT if author else OTHER), "commit", "-q", "-m", message)


def commit(d: Path, name: str, message: str, who: list[str] = GIT, content: bytes = b"y\n") -> str:
    (d / name).write_bytes(content)
    run(d, "git", "add", "-A")
    run(d, *who, "commit", "-q", "-m", message)
    return rev(d)


class Scanner(unittest.TestCase):
    def scan(self, files: dict[str, str | bytes], history: bool = False, **kw: Any) -> list[str]:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            make_repo(d, files, **kw)
            out = sp.scan_tree(d)
            if history:
                out += sp.scan_history(d)
            return out

    def test_clean_repository(self) -> None:
        files: dict[str, str | bytes] = {"README.md": "A reference implementation.\n", "src/a.py": "X = 1\n"}
        self.assertEqual(self.scan(files, history=True), [])

    def test_each_kind_of_finding_is_found(self) -> None:
        hex64 = "ab" * 32
        cases = {
            # The planted values are spelled in pieces, so that this file holds none of them itself.
            "private-key": ("private-key", "-----BEGIN " + "PRIVATE" + " KEY-----\nabc\n"),
            "private-key-ec": ("private-key", "-----BEGIN EC " + "PRIVATE" + " KEY-----\n"),
            "private-key-openssh": ("private-key", "-----BEGIN OPENSSH " + "PRIVATE" + " KEY-----\n"),
            "token": ("secret-assignment", "token = abcdefghijklmnop1234\n"),
            "client-secret": ("secret-assignment", 'client_secret = "abcdefghijklmnop1234"\n'),
            "secret-key": ("secret-assignment", '"secret_key": "abcdefghijklmnop1234"\n'),
            "github-token": ("github-token", "ghp_" + "a" * 30 + "\n"),
            "github-token-after-underscore": ("github-token", "X_gh" + "p_" + "a" * 30 + "\n"),
            "github-refresh-token": ("github-token", "gh" + "r_" + "a" * 36 + "\n"),
            "aws": ("service-token", "id AK" + "IA" + "ABCDEFGHIJKLMNOP\n"),
            "slack": ("service-token", "xo" + "xb-1234567890-abc\n"),
            "npm": ("service-token", "np" + "m_" + "a" * 36 + "\n"),
            "pypi": ("service-token", "py" + "pi-AgEIcHlwaS5vcmc" + "a" * 20 + "\n"),
            "google": ("service-token", "AI" + "za" + "b" * 35 + "\n"),
            "jwt": ("service-token", "ey" + "JhbGciOiJI.ey" + "JzdWIiOiIx." + "c" * 43 + "\n"),
            "jwk": ("service-token", '{"kty": "EC", "' + 'd": "' + "e" * 43 + '"}\n'),
            "salt": ("key-or-salt-value", 'subject_salt = "' + hex64 + '"\n'),
            "salt-json": ("key-or-salt-value", '{"salt": "' + hex64.upper() + '"}\n'),
            "key-0x": ("key-or-salt-value", "PRIVATE_KEY = 0x" + hex64 + "\n"),
            "seed": ("key-or-salt-value", "seed: " + hex64 + "\n"),
            "local-path": ("local-path", "see C:\\" + "Users\\someone\\work\n"),
            "local-path-unix": ("local-path", "see /" + "Users/someone/work\n"),
            "local-path-home": ("local-path", "see /" + "home/someone/work\n"),
            "personal-email": ("personal-email", "write to someone" + "@" + "mail.example-isp.com\n"),
            "personal-email-plus": ("personal-email", "<first.last+x" + "@" + "provider.net>\n"),
            "personal-email-md": ("personal-email", "write to someone" + "@" + "provider.md\n"),
            "personal-email-idn": ("personal-email", "write to someone" + "@" + "b\u00fccher.de\n"),
            "personal-email-xn": ("personal-email", "write to someone" + "@" + "provider.xn--" + "p1ai\n"),
            "local-path-mounted": ("local-path", "see /mnt/c/" + "Users/someone/work\n"),
            "session-reference": ("session-reference", "noted in a working session\n"),
            "tool-folder": ("session-reference", "kept under ." + "cla" + "ude/settings.json\n"),
            "internal-note": ("internal-note", "the owner decides\n"),
            "internal-note-capital": ("internal-note", "Owner decision of a date.\n"),
            "internal-note-todo": ("internal-note", "todo: write this\n"),
            "work-file-reference": ("internal-note", "see the item of `ALPHA-BETA-GAMMA.txt`.\n"),
            "plan-item": ("internal-reference", "waits for plan item 5a\n"),
            "audit-item": ("internal-reference", "fixed (audit item name-11)\n"),
            "principle": ("internal-reference", "as principle 42 asks\n"),
            "principles": ("internal-reference", "(principles 42 and 50)\n"),
            "decision-code": ("internal-decision", "as decision H2 sets\n"),
            "bare-code": ("internal-decision", "the key id is signed (H2)\n"),
            "bare-codes": ("internal-decision", "| R3, R4, K5 |\n"),
            "proposal": ("internal-decision", "follows the 5a proposal\n"),
            "proposals": ("internal-decision", "(5a/5d proposals)\n"),
            "draft": ("internal-decision", "as the 5d draft's section 3\n"),
            "draft-point": ("internal-decision", "refused (5d D6)\n"),
            "vector-name": ("internal-decision", "the vectors TV-5a-01\n"),
            "lifecycle": ("internal-decision", "L15 of the Lifecycle proposal\n"),
            "private-backend": ("private-backend", "see the backend\n"),
            "overstating": ("overstating-word", "This is certified and secure.\n"),
            "guarantee": ("overstating-word", "We guarantee it.\n"),
            "unique": ("overstating-word", "A unique approach.\n"),
            "audit": ("overstating-word", "Passed an audit.\n"),
            "production": ("overstating-word", "Used in production.\n"),
            "trade-mark": ("trade-mark-sign", "Loquitur\u2122\n"),
            "em-dash": ("em-dash", "a \u2014 b\n"),
            "ai-attribution": ("ai-attribution", "Co-" + "authored-by: someone\n"),
            "vendor-name": ("ai-attribution", "written with " + "Cla" + "ude\n"),
            "vendor-company": ("ai-attribution", "a model by " + "Anthro" + "pic\n"),
        }
        for label, (rule, text) in cases.items():
            with self.subTest(label):
                found = self.scan({"doc.md": text})
                self.assertTrue(any(f": {rule}: " in x for x in found), (label, found))

    def test_rules_hold_no_control_characters(self) -> None:
        # A "\b" outside a raw string is U+0008, and a rule holding it never matches.
        patterns = [(name, rx.pattern) for name, rx, _ in sp.CONTENT_RULES]
        patterns += [(name, rx.pattern) for name, rx in sp.LINE_ALLOW.items()]
        for name, pattern in patterns:
            with self.subTest(name):
                self.assertFalse(any(ord(c) < 0x20 for c in pattern), name)

    def test_ordinary_text_is_not_a_finding(self) -> None:
        texts = (
            "Not an industry standard and not advice.\n",
            "See `spec-gaps.md` and `README.md`.\n",
            "Uniqueness of the digest.\n",
            "The owner_ref member.\n",
            # the terms of code and its tests that the allowed phrases cover
            "the audit path of a leaf, audit-path nodes and audit_path\n",
            '@pytest.fixture(scope="session")\n',
            "def check(token: TimeStampToken) -> None:\n",
            "a demo key, never in production\n",
            "Owner of record: Example Property Co. (fictional)\n",
            "argv == ['C:\\\\Program Files\\\\x']\n",
            'for word in ("verified", "guaranteed"):\n',
            '"root_source": "https://secure.example.org/root.crt"\n',
            # addresses that name no person, and names that only look like addresses
            "security@loquitur.dev, ada@example.com, x@y.example, support@github.com\n",
            "1+someone@users.noreply.github.com\n",
            "size1-XOR-@2.json and @types/node and git@github.com:a/b.git\n",
            # a public key or a digest of 32 bytes named as one
            '"public_key_hex": "04' + "ab" * 64 + '"\n',
            'leaf_hash = "' + "ab" * 32 + '"\n',
            "the principle of least privilege\n",
            # codes inside an encoded value, and points a repository lists in its own documents
            '"x": "H3-FyvLXVQ56-bZQI", "y": "aK5", "z": "L1_norm", "w": "ab+H2/c=="\n',
            "points R1 to R18 of the draft registry specification, listed below; D6 of that list\n",
            "the 0x5a byte, a K-12 school, an H-bridge\n",
        )
        for text in texts:
            with self.subTest(text):
                self.assertEqual(self.scan({"doc.md": text}), [])

    def test_allowed_phrases_do_not_hide_a_second_hit(self) -> None:
        self.assertEqual(self.scan({"d.md": "compliance_certificate, not an audit.\n"}), [])
        self.assertTrue(self.scan({"d.md": "compliance_certificate and guaranteed.\n"}))
        self.assertTrue(self.scan({"d.md": "the audit path, as an audit found\n"}))
        self.assertTrue(self.scan({"d.md": '@pytest.fixture(scope="session") from a working session\n'}))
        self.assertTrue(self.scan({"d.md": "Owner of record, as the owner decided\n"}))

    def test_license_texts_are_held_to_the_secret_rules_only(self) -> None:
        self.assertEqual(self.scan({"LICENSE-APACHE": "the copyright owner\n", "x/LICENSE": "an audit\n"}), [])
        self.assertTrue(self.scan({"LICENSE-MIT": "see C:\\" + "Users\\someone\\x\n"}))

    def test_the_texts_reuse_keeps_are_license_texts(self) -> None:
        # the texts REUSE keeps in LICENSES/ are license texts too, held to the secret rules only
        self.assertEqual(
            self.scan({"LICENSES/Apache-2.0.txt": "the copyright owner\n", "LICENSES/x.txt": "secure\n"}), []
        )
        self.assertTrue(self.scan({"LICENSES/MIT.txt": "ghp_" + "a" * 30 + "\n"}))
        self.assertTrue(self.scan({"docs/LICENSES.md": "the owner decides\n"}))

    def test_a_binary_suffix_is_let_through_and_a_zip_is_read(self) -> None:
        def zipped(members: dict[str, bytes]) -> bytes:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
                for name, data in members.items():
                    z.writestr(name, data)
            return buf.getvalue()

        self.assertEqual(self.scan({"a/img.png": b"\x89PNG\0\0", "b/x.bin": b"\0\1"}), [])
        self.assertEqual(self.scan({"f/bundle.zip": zipped({"m.json": b"{}\n", "d/r.pdf": b"%PDF\0"})}), [])
        found = self.scan({"f/bundle.zip": zipped({"notes.md": b"the owner decides\n", "u.txt": b"\0"})})
        self.assertIn("f/bundle.zip!notes.md: work-file: archive member looks like a work or secret file", found)
        self.assertTrue(any(x.startswith("f/bundle.zip!notes.md:1: internal-note") for x in found), found)
        self.assertIn("f/bundle.zip!u.txt: binary: archive member has a NUL byte", found)
        bad = self.scan({"f/bad.zip": b"PK\0\0 not an archive"})
        self.assertEqual(bad, ["f/bad.zip: archive: cannot be read (BadZipFile)"])

    def test_binary_files_are_opened_by_content_and_their_bytes_are_read(self) -> None:
        def zipped(members: dict[str, bytes]) -> bytes:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for name, data in members.items():
                    z.writestr(name, data)
            return buf.getvalue()

        # The planted values are spelled in pieces, so that this file holds none of them itself.
        key = b"-----BEGIN " + b"PRIVATE" + b" KEY-----\n"
        clean = zipped({"m.json": b"{}\n"})
        self.assertEqual(self.scan({"f/a.bin": clean, "f/o.zip": zipped({"in/a.pdf": clean})}, history=True), [])
        for name in ("f/a.bin", "f/a.pdf", "f/a.png"):
            with self.subTest(name):
                found = self.scan({name: zipped({"m.json": key * 20})})
                self.assertTrue(any(x.startswith(f"{name}!m.json:1: private-key") for x in found), found)
        found = self.scan({"f/o.zip": zipped({"in/a.pdf": zipped({"m.json": key * 20})})})
        self.assertTrue(any(x.startswith("f/o.zip!in/a.pdf!m.json:1: private-key") for x in found), found)
        # before the first member, and in a file that is no archive
        bytes_finding = "private-key: in the bytes of a binary file"
        self.assertEqual(self.scan({"f/p.zip": key + clean}), [f"f/p.zip: {bytes_finding}"])
        self.assertEqual(self.scan({"f/r.pdf": b"%PDF\0" + key}), [f"f/r.pdf: {bytes_finding}"])
        self.assertEqual(
            self.scan({"f/o.zip": zipped({"r.pdf": b"%PDF\0\xff" + key})}), [f"f/o.zip!r.pdf: {bytes_finding}"]
        )
        # an archive under another suffix that a later commit removes
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            make_repo(d, {"a.md": "x\n", "f/a.bin": zipped({"m.json": key * 20})})
            run(d, "git", "rm", "-q", "f/a.bin")
            run(d, *GIT, "commit", "-q", "-m", "Remove it\n\n" + SIGNED)
            self.assertEqual(sp.scan_tree(d), [])
            found = sp.scan_history(d)
            self.assertTrue(any("history: f/a.bin!m.json:1: private-key" in x for x in found), found)

    def test_a_nested_zip_its_comments_and_its_member_names_are_read(self) -> None:
        def zipped(members: dict[str, bytes], comment: bytes = b"", member_comment: bytes = b"") -> bytes:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for name, data in members.items():
                    info = zipfile.ZipInfo(name)
                    info.comment = member_comment
                    z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
                z.comment = comment
            return buf.getvalue()

        # The planted path is spelled in pieces, so that this file holds none of it itself.
        path = b"see C:\\" + b"Users\\someone\\x\n"
        clean = zipped({"m.json": b"{}\n"})
        self.assertEqual(self.scan({"f/outer.zip": zipped({"in/inner.zip": clean})}), [])
        found = self.scan({"f/outer.zip": zipped({"in/inner.zip": zipped({"r.md": path})})})
        self.assertTrue(any(x.startswith("f/outer.zip!in/inner.zip!r.md:1: local-path") for x in found), found)
        found = self.scan({"f/c.zip": zipped({"m.json": b"{}\n"}, comment=path)})
        self.assertTrue(any(x.startswith("f/c.zip (archive comment):1: local-path") for x in found), found)
        found = self.scan({"f/c.zip": zipped({"m.json": b"{}\n"}, member_comment=path)})
        self.assertTrue(any(x.startswith("f/c.zip!m.json (member comment):1: local-path") for x in found), found)
        found = self.scan({"f/c.zip": zipped({"m.json": b"{}\n"}, comment=b"\xff")})
        self.assertEqual(found, ["f/c.zip (archive comment): encoding: comment is not UTF-8"])
        found = self.scan({"f/n.zip": zipped({"the owner.json": b"{}\n"})})
        self.assertTrue(any(x.startswith("f/n.zip!the owner.json (member name):1: internal-note") for x in found))
        bad = self.scan({"f/o.zip": zipped({"in/bad.zip": b"PK\0\0 not an archive"})})
        self.assertEqual(bad, ["f/o.zip!in/bad.zip: archive: cannot be read (BadZipFile)"])
        deep = clean
        for _ in range(sp.MAX_ZIP_DEPTH):
            deep = zipped({"d.zip": deep})
        found = self.scan({"f/deep.zip": deep})
        self.assertEqual(len(found), 1, found)
        self.assertIn(f"nested more than {sp.MAX_ZIP_DEPTH} levels deep", found[0])

    def test_work_files_and_bom_and_crlf(self) -> None:
        for name in ("NOTES.md", "prompt.txt", "id_ed25519", "a.pem", ".env", "subject.salt", "new-salt.hex"):
            with self.subTest(name):
                self.assertTrue(self.scan({name: "x\n"}))
        self.assertTrue(self.scan({"a.md": b"\xef\xbb\xbfx\n"}))
        self.assertTrue(self.scan({"a.md": b"x\r\n"}))

    def test_history_checks_the_commit(self) -> None:
        self.assertTrue(self.scan({"a.md": "x\n"}, history=True, message="Add\n\nNo trailer"))
        self.assertTrue(self.scan({"a.md": "x\n"}, history=True, message="Add\n\n" + SIGNED + "\n" + SIGNED))
        self.assertTrue(self.scan({"a.md": "x\n"}, history=True, author=False))
        self.assertTrue(self.scan({"a.md": "x\n"}, history=True, message="Add \u2014 it\n\n" + SIGNED))
        co = "Co-" + "authored-by: a\n"
        self.assertTrue(self.scan({"a.md": "x\n"}, history=True, message="Add\n\n" + co + SIGNED))

    def test_history_checks_the_message_for_secrets_and_wording(self) -> None:
        # The planted values are spelled in pieces, so that this file holds none of them itself.
        bad = {
            "github-token": "Use ghp_" + "a" * 36,
            "private-key": "-----BEGIN " + "PRIVATE" + " KEY-----",
            "secret-assignment": "Set pass" + "word=abcdefghijklmnop12",
            "key-or-salt-value": "Set salt=" + "cd" * 32,
            "overstating-word": "Add a certified, production-ready release",
            "internal-note": "Owner decision of a date",
            "internal-reference": "Close plan item 5d",
            "internal-decision": "Follow decision K5",
            "personal-email": "Ask someone" + "@" + "mail.example-isp.com",
            "local-path": "Copy from C:\\" + "Users\\someone",
        }
        for rule, line in bad.items():
            with self.subTest(rule):
                found = self.scan({"a.md": "x\n"}, history=True, message=f"Add\n\n{line}\n\n{SIGNED}")
                self.assertTrue(any(f"commit-message: {rule}" in x for x in found), found)
        # an allowed phrase is allowed in a message as in a file
        ok = "Add\n\nState that the check is not an audit.\n\n" + SIGNED
        self.assertEqual(self.scan({"a.md": "x\n"}, history=True, message=ok), [])

    def test_dependabot_messages_are_held_to_the_personal_rules(self) -> None:
        lines = {
            "personal-email": "Reported by someone" + "@" + "mail.example-isp.com",
            "local-path": "Built in /" + "home/someone/work",
        }
        for rule, line in lines.items():
            with self.subTest(rule), tempfile.TemporaryDirectory() as t:
                d = Path(t)
                make_repo(d, {"a.md": "x\n"})
                commit(d, "a.md", f"Bump a\n\n{line}\n\nSigned-off-by: {sp.DEPENDABOT_SIGN_OFF}", who=BOT)
                found = sp.scan_history(d)
                self.assertEqual([x.split(": ")[1:3] for x in found], [["commit-message", rule]], found)

    def test_dependabot_messages_are_held_to_the_secret_rules(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            make_repo(d, {"a.md": "x\n"})
            msg = "Bump a\n\nA certified release, ghp_{}\n\nSigned-off-by: {}".format("b" * 36, sp.DEPENDABOT_SIGN_OFF)
            commit(d, "a.md", msg, who=BOT)
            found = sp.scan_history(d)
            self.assertEqual([x.split(": ")[1:3] for x in found], [["commit-message", "github-token"]], found)

    def test_any_author_who_signs_off_passes(self) -> None:
        own = "Add\n\nSigned-off-by: Someone Else <someone@example.com>"
        self.assertEqual(self.scan({"a.md": "x\n"}, history=True, message=own, author=False), [])
        # a second sign-off by another person is allowed; the author's own is required
        both = "Add\n\n" + SIGNED + "\nSigned-off-by: Someone Else <someone@example.com>"
        self.assertEqual(self.scan({"a.md": "x\n"}, history=True, message=both, author=False), [])
        self.assertEqual(self.scan({"a.md": "x\n"}, history=True, message=both), [])

    def history_of_a_removed_line(
        self,
        name: str,
        content: bytes,
        extra: dict[str, str] | None = None,
        env: dict[str, str] | None = None,
        beside: str = "keep.md",
    ) -> list[str]:
        """The history findings of a repository whose first commit adds `content` to `name` next to `beside` and whose
        second commit removes it (and adds `extra`, a mapping of files), scanned with `env` added to the environment."""
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            make_repo(d, {name: content, beside: "x\n"})
            (d / name).unlink()
            for f, text in (extra or {}).items():
                (d / f).write_bytes(text.encode("utf-8"))
            run(d, "git", "add", "-A")
            run(d, *GIT, "commit", "-q", "-m", "Remove\n\n" + SIGNED)
            self.assertEqual(sp.scan_tree(d), [])
            with mock.patch.dict(os.environ, env or {}):
                return sp.scan_history(d)

    def test_history_reads_every_file_whatever_its_name_or_bytes(self) -> None:
        planted = "see C:\\" + "Users\\someone\\x\n"
        cases: dict[str, tuple[str, bytes, dict[str, str] | None]] = {
            "accented name": ("docs/r\u00e9sum\u00e9.md", planted.encode("utf-8"), None),
            "accented name next to the test": ("tests/t\u00e9st.md", planted.encode("utf-8"), None),
            "a NUL byte": ("doc.md", b"ok\0\n" + planted.encode("utf-8"), None),
            "UTF-16 text": ("docs/a.md", planted.encode("utf-16"), None),
            "an attribute that makes it binary": (
                "doc.md",
                planted.encode("utf-8"),
                {".gitattributes": "*.md -diff\n"},
            ),
            "an added line that starts with ++": ("doc.md", ("++ " + planted).encode("utf-8"), None),
        }
        for label, (name, content, extra) in cases.items():
            with self.subTest(label):
                # next to an exempt file, which a misread name would blame the line on
                found = self.history_of_a_removed_line(name, content, extra, beside="tests/test_scan_publication.py")
                self.assertTrue(found, label)
                if label != "UTF-16 text":
                    self.assertTrue(any("local-path" in x and x.endswith(" in " + name) for x in found), found)

    def test_history_does_not_depend_on_the_diff_configuration(self) -> None:
        planted = ("see C:\\" + "Users\\someone\\x\n").encode("utf-8")
        for key, value in (
            ("diff.noprefix", "true"),
            ("diff.dstPrefix", "y/"),
            ("diff.srcPrefix", "x/"),
            ("diff.mnemonicPrefix", "true"),
            ("core.quotePath", "true"),
            ("diff.external", "false"),
        ):
            with self.subTest(key):
                env = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": key, "GIT_CONFIG_VALUE_0": value}
                found = self.history_of_a_removed_line("doc\u00e9.md", planted, env=env)
                self.assertTrue(any("local-path" in x and "doc\u00e9.md" in x for x in found), found)

    def test_history_finds_a_removed_work_file_with_an_accented_name(self) -> None:
        found = self.history_of_a_removed_line("notes-r\u00e9sum\u00e9.md", b"x\n")
        self.assertTrue(any("work-file: notes-r\u00e9sum\u00e9.md" in x for x in found), found)

    def test_a_tracked_file_with_a_nul_byte_is_a_finding(self) -> None:
        for content in (b"ok\0\nclean\n", "clean text\n".encode("utf-16")):
            with self.subTest(content=content[:8]):
                found = self.scan({"doc.md": content})
                self.assertEqual(found, ["doc.md: binary: tracked file has a NUL byte"])

    def test_quoted_names_are_unquoted(self) -> None:
        self.assertEqual(sp._unquote('"b/r\\303\\251sum\\303\\251.md"'), "b/r\u00e9sum\u00e9.md")
        self.assertEqual(sp._unquote('"b/a\\tb \\"c\\".md"'), 'b/a\tb "c".md')
        self.assertEqual(sp._unquote('"b/a\\\\b.md"'), "b/a\\b.md")

    def test_history_is_what_head_reaches(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            make_repo(d, {"a.md": "x\n"})
            run(d, "git", "checkout", "-q", "-b", "other")
            commit(d, "b.md", "Unsigned on another branch", who=OTHER, content=b"see C:\\" + b"Users\\someone\\x\n")
            self.assertTrue(sp.scan_history(d))
            run(d, "git", "checkout", "-q", "-")
            self.assertEqual(sp.scan_history(d), [])

    def test_history_finds_what_the_tree_no_longer_has(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            make_repo(d, {"a.md": "the owner decided\n"})
            commit(d, "a.md", "Clean\n\n" + SIGNED, content=b"clean\n")
            self.assertEqual(sp.scan_tree(d), [])
            found = sp.scan_history(d)
            self.assertTrue(any("internal-note" in x and x.endswith(" in a.md") for x in found), found)

    def test_history_opens_a_zip_that_the_tree_no_longer_has(self) -> None:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("in/inner.zip", b"")
            z.writestr("r.md", b"see C:\\" + b"Users\\someone\\x\n" * 20)
        blob = buf.getvalue()
        # compressed, the path is in no added line of the diff: only opening the archive finds it
        self.assertNotIn(b"Users", blob)
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            make_repo(d, {"a.md": "x\n"})
            commit(d, "v.zip", "Add an archive\n\n" + SIGNED, content=blob)
            (d / "v.zip").unlink()
            run(d, "git", "add", "-A")
            run(d, *GIT, "commit", "-q", "-m", "Remove the archive\n\n" + SIGNED)
            # the same archive, added again under another name, is opened once
            commit(d, "w.zip", "Add it again\n\n" + SIGNED, content=blob)
            (d / "w.zip").unlink()
            run(d, "git", "add", "-A")
            run(d, *GIT, "commit", "-q", "-m", "Remove it again\n\n" + SIGNED)
            self.assertEqual(sp.scan_tree(d), [])
            found = sp.scan_history(d)
            paths = [x for x in found if ".zip!r.md:1: local-path" in x]
            self.assertEqual(len(paths), 1, found)
            self.assertTrue(any(".zip!in/inner.zip: archive: cannot be read" in x for x in found), found)

    def test_dependabot_signs_off_its_own_commits_only(self) -> None:
        bot_signed = "Bump a from 1 to 2\n\nRelease notes \u2014 fixes.\n\nSigned-off-by: " + sp.DEPENDABOT_SIGN_OFF
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            make_repo(d, {"a.md": "x\n"})
            commit(d, "a.md", bot_signed, who=BOT)
            # its own sign-off, and a message from the release notes that the wording rules do not read
            self.assertEqual(sp.scan_history(d), [])
            # what the bot's commit adds is scanned like any other
            commit(d, "b.md", bot_signed, who=BOT, content=b"see C:\\" + b"Users\\someone\\x\n")
            self.assertTrue(sp.scan_history(d))
        # without that sign-off the bot's commit fails, and nobody else may use it
        self.assertTrue(self.scan({"a.md": "x\n"}, history=True, message="Bump\n\nno trailer"))
        other = "Add\n\nSigned-off-by: " + sp.DEPENDABOT_SIGN_OFF
        self.assertTrue(self.scan({"a.md": "x\n"}, history=True, message=other))
        self.assertTrue(self.scan({"a.md": "x\n"}, history=True, message=other, author=False))

    def test_a_pull_request_is_the_commits_it_adds(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            make_repo(d, {"a.md": "x\n"})
            base = rev(d)
            run(d, "git", "checkout", "-q", "-b", "change")
            head = commit(d, "b.md", "Add b\n\n" + SIGNED)
            # the merge commit a test run is made on carries no sign-off
            run(d, "git", "checkout", "-q", "--detach", base)
            run(d, *OTHER, "merge", "-q", "--no-ff", "--no-edit", head)
            self.assertTrue(sp.scan_history(d))
            self.assertEqual(sp.scan_history(d, f"{base}..{head}"), [])
            self.assertEqual(sp.main(["--root", str(d), "--range", f"{base}..{head}"]), 0)
            with self.assertRaises(SystemExit):
                sp.main(["--root", str(d), "--range", "main"])

    def test_github_merge_methods(self) -> None:
        # What each of GitHub's merge buttons writes on main. Only "Rebase and merge" keeps the commits as they were
        # checked; the others are refused, with a message that says how pull requests are merged.
        def history_after(merge: Any) -> list[str]:
            with tempfile.TemporaryDirectory() as t:
                d = Path(t)
                make_repo(d, {"a.md": "x\n"})
                run(d, "git", "checkout", "-q", "-b", "change")
                for name in ("b.md", "c.md"):
                    commit(d, name, f"Add {name}\n\n{SIGNED}")
                run(d, "git", "checkout", "-q", "-")
                merge(d)
                return sp.scan_history(d)

        def merge_commit(d: Path) -> None:
            run(d, *OTHER, "merge", "-q", "--no-ff", "-m", "Merge pull request #1 from example/change", "change")

        def squash(message: str) -> Any:
            def do(d: Path) -> None:
                run(d, "git", "merge", "-q", "--squash", "change")
                run(d, *GIT, "commit", "-q", "-m", message)

            return do

        def rebase(d: Path) -> None:
            run(d, "git", "merge", "-q", "--ff-only", "change")

        two = f"Add b and c (#1)\n\n* Add b.md\n\n{SIGNED}\n\n* Add c.md\n\n{SIGNED}"
        authors = "Add b and c (#1)\n\n{}\n\nCo-{}: Someone Else <someone@example.com>".format(SIGNED, "authored-by")
        for name, merge in (
            ("merge commit", merge_commit),
            ("squash of two commits", squash(two)),
            ("squash of two authors", squash(authors)),
        ):
            with self.subTest(name):
                found = history_after(merge)
                self.assertTrue(found)
                self.assertTrue(all("Rebase and merge" in x for x in found), found)
        self.assertEqual(history_after(rebase), [])

    def test_this_repository_is_clean(self) -> None:
        self.assertEqual(sp.scan_tree(ROOT), [])

    def test_the_exempt_files_name_only_the_invented_work_file(self) -> None:
        # The scanner and its test are exempt from the content rules, so they must not name a real work file either:
        # the only upper-case hyphenated name they may hold is the invented example.
        rule = [rx for n, rx, _ in sp.CONTENT_RULES if n == "internal-note"][0]
        names = re.compile(r"\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+\.(?:md|txt)\b")
        self.assertTrue(rule.search(INVENTED_WORK_FILE))
        for f in sorted(sp.SELF_EXEMPT):
            with self.subTest(f):
                found = set(names.findall((ROOT / f).read_text(encoding="utf-8")))
                self.assertEqual(found, {INVENTED_WORK_FILE})

    def test_the_copies_beside_this_one_are_the_same(self) -> None:
        # Each repository that carries the scanner carries the same bytes of it and of this test, so that a rule
        # changed in one is changed in all. The siblings are the directories beside this checkout that carry the
        # scanner; none is named here, and one that is not checked out beside this one is not compared.
        compared = 0
        for other in sorted(p for p in ROOT.parent.iterdir() if p.is_dir()):
            if other.resolve() == ROOT.resolve() or not (other / "tools" / "scan_publication.py").is_file():
                continue
            for f in sorted(sp.SELF_EXEMPT):
                with self.subTest(sibling=other.name, file=f):
                    self.assertEqual((other / f).read_bytes(), (ROOT / f).read_bytes())
            compared += 1
        if not compared:
            pytest.skip("no sibling repository is checked out beside this one")


def ci_step(name: str) -> tuple[dict[str, str], str]:
    """The env mapping and the shell of the step `name` of .github/workflows/ci.yml, read from the file's text: the
    step list item that carries the name, its `env:` block and its `run: |` block."""
    lines = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8").split("\n")
    start = next(i for i, x in enumerate(lines) if x.strip() == "- name: " + name)
    indent = len(lines[start]) - len(lines[start].lstrip())
    end = next(
        (
            i
            for i in range(start + 1, len(lines))
            if lines[i].strip() and len(lines[i]) - len(lines[i].lstrip()) <= indent
        ),
        len(lines),
    )
    step = lines[start + 1 : end]
    env: dict[str, str] = {}
    run_lines: list[str] = []
    block = None
    for line in step:
        key = line.strip()
        if len(line) - len(line.lstrip()) == indent + 2 and key:
            block = key.split(":", 1)[0]
            continue
        if block == "env" and key:
            k, v = key.split(":", 1)
            env[k.strip()] = v.strip()
        elif block == "run":
            run_lines.append(line)
    return env, textwrap.dedent("\n".join(run_lines)).strip() + "\n"


def _bash() -> str | None:
    """Git for Windows' bash on Windows, not the WSL launcher that may come first on the path; bash elsewhere."""
    if os.name == "nt":
        exec_path = subprocess.run(["git", "--exec-path"], capture_output=True, text=True).stdout.strip()
        candidate = Path(exec_path).parents[2] / "bin" / "bash.exe"
        return str(candidate) if candidate.is_file() else None
    return shutil.which("bash")


class CiStep(unittest.TestCase):
    def test_the_scanner_step_scans_what_each_event_adds(self) -> None:
        # The shell of the CI step, run on a temporary repository whose first commit is refused (no sign-off): a push
        # to main scans the commits it adds, so it passes over that commit unless it adds a merge commit or a squash
        # merge; a push that creates main, a push whose BEFORE is not in the clone, a tag and a manual run scan every
        # commit reachable from HEAD and find it.
        bash = _bash()
        if bash is None:
            if os.environ.get("CI"):
                self.fail("no bash to run the step's shell")
            self.skipTest("no bash to run the step's shell")
        env_block, run_block = ci_step(STEP_NAME)
        self.assertEqual(env_block["EVENT"], "${{ github.event_name }}")
        self.assertEqual(env_block["REF_TYPE"], "${{ github.ref_type }}")
        self.assertEqual(env_block["BASE_SHA"], "${{ github.event.pull_request.base.sha }}")
        self.assertEqual(env_block["HEAD_SHA"], "${{ github.event.pull_request.head.sha }}")
        self.assertEqual(env_block["BEFORE_SHA"], "${{ github.event.before }}")
        self.assertEqual(env_block["AFTER_SHA"], "${{ github.event.after }}")
        scanner = '"{}" "{}" --root .'.format(
            Path(sys.executable).as_posix(),
            (ROOT / "tools" / "scan_publication.py").as_posix(),
        )
        script = run_block.replace("python tools/scan_publication.py", scanner)
        self.assertNotEqual(script, run_block)
        zero = "0" * 40

        def step_on(d: Path, event: str = "push", ref_type: str = "branch", **sha: str) -> Any:
            env = {**os.environ, "EVENT": event, "REF_TYPE": ref_type}
            for k in ("base", "head", "before", "after"):
                env[k.upper() + "_SHA"] = sha.get(k, "")
            return subprocess.run([bash, "-c", script], cwd=d, env=env, capture_output=True, text=True)

        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            make_repo(d, {"a.md": "x\n"}, message="Bump\n\nno trailer")
            run(d, "git", "branch", "-M", "main")
            before = commit(d, "b.md", "Add b\n\n" + SIGNED)
            after = commit(d, "c.md", "Add c\n\n" + SIGNED)
            cases: dict[str, tuple[dict[str, str], int]] = {
                "a push to main": (dict(before=before, after=after), 0),
                "a pull request": (dict(event="pull_request", base=before, head=after), 0),
                "a push that creates main": (dict(before=zero, after=after), 1),
                "a push whose BEFORE is not in the clone": (dict(before="f" * 40, after=after), 1),
                "a tag": (dict(ref_type="tag", before=before, after=after), 1),
                "a manual run": (dict(event="workflow_dispatch"), 1),
            }
            for name, (kw, code) in cases.items():
                with self.subTest(name):
                    proc = step_on(d, **kw)
                    self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
                    if code:
                        self.assertIn("is not signed off once", proc.stdout)
            # what GitHub's merge buttons other than "Rebase and merge" push to main is refused on the push itself
            run(d, "git", "checkout", "-q", "-b", "change")
            commit(d, "d.md", "Add d\n\n" + SIGNED)
            commit(d, "e.md", "Add e\n\n" + SIGNED)
            run(d, "git", "checkout", "-q", "main")
            run(d, *OTHER, "merge", "-q", "--no-ff", "-m", "Merge pull request #1 from example/change", "change")
            proc = step_on(d, before=after, after=rev(d))
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("merge-commit", proc.stdout)
            self.assertIn("Rebase and merge", proc.stdout)
            run(d, "git", "reset", "-q", "--hard", after)
            run(d, "git", "merge", "-q", "--squash", "change")
            run(
                d,
                *GIT,
                "commit",
                "-q",
                "-m",
                f"Add d and e (#1)\n\n* Add d\n\n{SIGNED}\n\n* Add e\n\n{SIGNED}",
            )
            proc = step_on(d, before=after, after=rev(d))
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("Rebase and merge", proc.stdout)
            self.assertNotIn("is not signed off once", proc.stdout)

    def test_the_workflow_runs_the_step_on_tags_and_with_the_whole_history(self) -> None:
        text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        on = text.split("\nconcurrency:", 1)[0]
        # every tag, or every tag but a release tag where release.yml calls this workflow for it, as the published
        # repositories do
        self.assertTrue('tags: ["**"]' in on or 'tags: ["**", "!v[0-9]+.[0-9]+.[0-9]+"]' in on, on)
        if "!v[0-9]" in on:
            release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
            self.assertIn("uses: ./.github/workflows/ci.yml", release)
            self.assertIn("workflow_call", on)
        job = text.split("\n  publication:\n", 1)[1].split("\n  dco:\n", 1)[0]
        self.assertIn("fetch-depth: 0", job)
        self.assertIn("- name: " + STEP_NAME, job)


if __name__ == "__main__":
    unittest.main()

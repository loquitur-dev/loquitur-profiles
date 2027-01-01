"""Adversarial and fuzz tests for the profile releases.

Run from the repository root:

    LOQUITUR_PROTOCOL=path/to/loquitur-protocol-checkout python -m pytest -q tests

LOQUITUR_PROTOCOL is a checkout of the tag v0.1.1 of loquitur-protocol. Without it the tests of the examples
(schemas and verdict grounds) are skipped, and the skip says so; everything else runs without it.
The tests change only temporary copies of the repository.
"""

import copy
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import profilecheck as pc  # noqa: E402

PROTOCOL = os.environ.get("LOQUITUR_PROTOCOL")
PROTOCOL_PATH = Path(PROTOCOL) if PROTOCOL else None
needs_protocol = unittest.skipUnless(
    PROTOCOL_PATH and PROTOCOL_PATH.is_dir(), "LOQUITUR_PROTOCOL is not set: examples are not checked"
)
LOCK = json.loads((ROOT / "tests" / "digests.lock.json").read_text(encoding="utf-8"))
# The current release of each profile: the profiles are numbered apart.
CURRENT = {"fund_nav": "1.0.0-preview.3", "property": "1.0.0-preview.2"}


def copy_repo(dest: Path, assets=("fund_nav", "property")) -> Path:
    """A temporary copy of the profiles named (and the lock); the examples are not copied."""
    for a in assets:
        shutil.copytree(ROOT / "profiles" / a, dest / "profiles" / a)
    shutil.copy(ROOT / "profiles" / "retired.json", dest / "profiles" / "retired.json")
    (dest / "tests").mkdir()
    shutil.copy(ROOT / "tests" / "digests.lock.json", dest / "tests" / "digests.lock.json")
    shutil.copytree(ROOT / "tests" / "rule-vectors", dest / "tests" / "rule-vectors")
    return dest


def rewrite_release(profile_dir: Path, version: str, pack=None, model: bytes | None = None, keep_model_digest=False):
    """What an attacker who recomputes every digest does: change the pack or the model and fix the pack's model
    digest, the index and release.json so that all digests agree."""
    rd = profile_dir / version
    if model is not None:
        (rd / "evidence-model.md").write_bytes(model)
    mraw = (rd / "evidence-model.md").read_bytes()
    p = json.loads((rd / "policy-pack.json").read_text(encoding="utf-8")) if pack is None else pack
    if not keep_model_digest:
        p["evidence_model_sha256"] = pc.sha(mraw)
    (rd / "policy-pack.json").write_text(json.dumps(p, indent=2) + "\n", encoding="utf-8", newline="\n")
    idx = json.loads((profile_dir / "index.json").read_text(encoding="utf-8"))
    for e in idx["releases"]:
        if e["version"] == version:
            e["policy_pack_sha256"] = pc.sha(pc.jcs(p))
            e["evidence_model_sha256"] = pc.sha(mraw)
    (profile_dir / "index.json").write_text(json.dumps(idx, indent=2) + "\n", encoding="utf-8", newline="\n")
    rel = json.loads((rd / "release.json").read_text(encoding="utf-8"))
    rel["policy_pack_sha256"] = pc.sha(pc.jcs(p))
    rel["evidence_model_sha256"] = pc.sha(mraw)
    (rd / "release.json").write_text(json.dumps(rel, indent=2) + "\n", encoding="utf-8", newline="\n")
    return p


def _move_codes(rules, src, dst):
    """Move the codes of one rule trace entry to another, which leaves the union of the traced codes as it was."""
    rules[dst]["codes"] = rules[dst]["codes"] + rules[src]["codes"]
    rules[src]["codes"] = []


def _first_without_codes(rules):
    return [r for r in rules if not r["codes"]][0]


def _first_value(p):
    """The first value of the first parameter set that is not keyed."""
    for entry in p["parameter_sets"][0]["values"].values():
        if "value" in entry:
            return entry
    raise AssertionError("no unkeyed parameter")


def _invert_band(p):
    """Make the fresh value of a class's band above its stale value in the first set."""
    cls = [c for c in p["document_classes"] if c["freshness"]][0]
    values = p["parameter_sets"][0]["values"]
    fresh, stale = values[cls["freshness"]["fresh"]], values[cls["freshness"]["stale"]]
    if "by_key" in fresh:
        fresh, stale = next(iter(fresh["by_key"].values())), next(iter(stale["by_key"].values()))
    fresh["value"], stale["value"] = 9, 3


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump(path: Path, doc) -> None:
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")


def add_release(profile_dir: Path, version: str = "1.1.0") -> None:
    """Add a release after the current one, as a later release of the profile would be added: a copy of the current
    release under the new version, every digest recomputed, the current release marked superseded. The index then
    has a chain of two releases, which the checks of the chain need."""
    current = CURRENT[profile_dir.name]
    shutil.copytree(profile_dir / current, profile_dir / version)
    pack = load(profile_dir / version / "policy-pack.json")
    pack["version"] = version
    pack["preview_notice"] = pack["preview_notice"].replace(current, version)
    idx = load(profile_dir / "index.json")
    previous = idx["releases"][-1]
    previous["status"] = "superseded"
    previous["superseded_by"] = version
    idx["releases"].append(
        {
            "version": version,
            "policy_pack_sha256": None,
            "evidence_model_sha256": None,
            "status": "current",
            "supersedes": previous["version"],
        }
    )
    dump(profile_dir / "index.json", idx)
    old = load(profile_dir / previous["version"] / "release.json")
    old.update(status="superseded", superseded_by=version)
    dump(profile_dir / previous["version"] / "release.json", old)
    new = load(profile_dir / version / "release.json")
    new.update(version=version, note=pack["preview_notice"], supersedes=previous["version"])
    dump(profile_dir / version / "release.json", new)
    rewrite_release(profile_dir, version, pack=pack)
    assert pc.check_index(profile_dir) == [], pc.check_index(profile_dir)
    for v in (previous["version"], version):
        assert pc.check_release(profile_dir, v) == [], pc.check_release(profile_dir, v)


class Strictness(unittest.TestCase):
    def test_loader_refuses(self):
        cases = {
            "bom": b"\xef\xbb\xbf{}",
            "duplicate key": b'{"a":1,"a":2}',
            "nan": b'{"a":NaN}',
            "infinity": b'{"a":Infinity}',
            "float": b'{"a":1.5}',
            "truncated": b'{"a":',
            "empty": b"",
            "not utf-8": b'{"a":"\xff"}',
            "trailing text": b'{"a":1} x',
            "deep": b"[" * 100000 + b"]" * 100000,
        }
        for name, raw in cases.items():
            with self.subTest(name):
                with self.assertRaises(pc.ProfileError):
                    pc.load_strict(raw)

    def test_nesting_depth_is_bounded_before_parsing(self):
        # The bound decides, not the recursion limit of the host: the refusals name the depth.
        for raw in (b"[" * 65 + b"]" * 65, b'{"a":' * 65 + b"1" + b"}" * 65, b"[" * 100000 + b"]" * 100000):
            with self.subTest(len(raw)):
                with self.assertRaisesRegex(pc.ProfileError, r"^nesting depth \d+ is above 64$"):
                    pc.load_strict(raw)
        # depth 64 is valid
        deepest = []
        for _ in range(63):
            deepest = [deepest]
        self.assertEqual(pc.nesting_depth("[" * 64 + "]" * 64), 64)
        self.assertEqual(pc.load_strict(b"[" * 64 + b"]" * 64), deepest)
        self.assertEqual(pc.nesting_depth("1"), 0)
        self.assertEqual(pc.nesting_depth("[]"), 1)
        self.assertEqual(pc.nesting_depth('{"a":[1,{}]}'), 3)
        # brackets inside strings, escaped quotes included, do not count
        self.assertEqual(pc.nesting_depth('["' + "[" * 100 + '\\"' + "{" * 100 + '"]'), 1)
        self.assertEqual(pc.load_strict(('{"a":"' + "[" * 100 + '"}').encode("utf-8")), {"a": "[" * 100})

    def test_loader_accepts_plain_json(self):
        self.assertEqual(pc.load_strict(b'{"a":[1,true,null,"x"]}'), {"a": [1, True, None, "x"]})

    def test_float_allowed_only_when_asked(self):
        self.assertEqual(pc.load_strict(b'{"a":1.5}', allow_float=True), {"a": 1.5})

    def test_loader_applies_rules_2_3_4_9_and_no_excess_precision(self):
        # canonicalization-and-hashing.md section 6: each of these is refused, not repaired.
        refused = {
            "unpaired surrogate": b'{"a":"\\ud800"}',
            "unpaired surrogate in a name": b'{"\\udfff":1}',
            "noncharacter, escaped": b'{"a":"\\uffff"}',
            "noncharacter, raw bytes": b'{"a":"\xef\xbf\xbf"}',
            "noncharacter U+FDD0": b'{"a":"\\ufdd0"}',
            "noncharacter of plane 1": b'{"a":"\xf0\x9f\xbf\xbe"}',
            "integer beyond 2^53 - 1": b'{"a":9007199254740993}',
            "negative integer beyond the safe range": b'{"a":[-9007199254740992]}',
        }
        for name, raw in refused.items():
            for allow in (False, True):
                with self.subTest(name, allow_float=allow):
                    with self.assertRaises(pc.ProfileError):
                        pc.load_strict(raw, allow_float=allow)
        for raw in (
            b'{"a":1e400}',
            b'{"a":-1e400}',
            b'{"a":2.0000000000000001}',
            b'{"a":4.9e-325}',
            b'{"a":9007199254740992.5}',
            b'{"a":1.5e300}',
        ):
            with self.subTest(raw.decode()):
                with self.assertRaises(pc.ProfileError):
                    pc.load_strict(raw, allow_float=True)
        for raw, want in (
            (b'{"a":0.1}', 0.1),
            (b'{"a":1.0}', 1.0),
            (b'{"a":1e0}', 1.0),
            (b'{"a":1E2}', 100.0),
            (b'{"a":-0.0}', 0.0),
            (b'{"a":9007199254740991}', 2**53 - 1),
            (b'{"a":"\\ud83d\\ude00"}', "\U0001f600"),
        ):
            with self.subTest(raw.decode()):
                self.assertEqual(pc.load_strict(raw, allow_float=True), {"a": want})

    def test_jcs_refuses_floats_and_sorts_by_utf16(self):
        with self.assertRaises(pc.ProfileError):
            pc.jcs({"a": 1.5})
        with self.assertRaises(pc.ProfileError):
            pc.jcs({"a": 2**60})
        self.assertEqual(pc.jcs({"b": 1, "a": [True, None]}), b'{"a":[true,null],"b":1}')
        # U+1F600 sorts before U+FFFD in UTF-16 code units, after it in code points
        self.assertEqual(pc.jcs({"�": 1, "\U0001f600": 2}), '{"\U0001f600":2,"�":1}'.encode("utf-8"))


class Documents(unittest.TestCase):
    def test_design_documents_name_the_current_release(self):
        current = {a: load(ROOT / "profiles" / a / "index.json")["releases"][-1]["version"] for a in LOCK}
        self.assertEqual(current, CURRENT)
        named = r"`([0-9]+\.[0-9]+\.[0-9]+(?:-preview\.[0-9]+)?)` for (?:the current release of|that of)\s+`([a-z_]+)`"
        for path in sorted((ROOT / "docs" / "design").glob("*.md")):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"`[0-9.]+(?:-preview\.[0-9]+)?` for the current release\b(?! of)")
            for found, asset in re.findall(named, text):
                with self.subTest(path.name, asset=asset):
                    self.assertEqual(found, CURRENT[asset])

    def test_property_occupancy_moves_in_points_of_occupancy(self):
        # The occupancy claim is already in basis points of occupancy, so its move is the difference of the two values:
        # a ratio of the predecessor has no value for a property not let (a predecessor of "0").
        pack = load(ROOT / "profiles" / "property" / CURRENT["property"] / "policy-pack.json")
        measures = {m["claim"]: m.get("measure") for m in pack["material_change"]["moves"]}
        self.assertEqual(
            measures, {"appraised_value": "bps_of_predecessor", "occupancy_bps": "difference", "ltv_bps": "difference"}
        )
        self.assertEqual(
            {
                pack["parameters"][m["parameter"]]["unit"]
                for m in pack["material_change"]["moves"]
                if m["measure"] == "difference"
            },
            {"points"},
        )
        model = (ROOT / "profiles" / "property" / CURRENT["property"] / "evidence-model.md").read_text(encoding="utf-8")
        design = (ROOT / "docs" / "design" / "03-evidence-model-property.md").read_text(encoding="utf-8")
        self.assertIn("`occupancy_bps` moved by at least `occupancy_move_points`", model)
        self.assertNotIn("`occupancy_move_bps`", model)
        self.assertIn("in points of occupancy", " ".join(design.split()))
        for text in (" ".join(model.split()), " ".join(design.split())):
            self.assertIn("so the move is in points", text)
            self.assertIn("`difference`", text)

    def test_fund_nav_design_follows_the_released_files(self):
        pack = load(ROOT / "profiles" / "fund_nav" / CURRENT["fund_nav"] / "policy-pack.json")
        text = (ROOT / "docs" / "design" / "02-evidence-model-fund-nav.md").read_text(encoding="utf-8")
        section4 = text.split("## 4.", 1)[1].split("## 5.", 1)[0]
        for name in pack["inventory_exempt"]:
            with self.subTest(exempt=name):
                self.assertIn("`%s`" % name, section4)
        # the change-summary members the pack makes null are null in the design too
        rows = [
            line for line in text.split("## 7.2", 1)[1].split("### 7.3", 1)[0].split("\n") if line.startswith("| `")
        ]
        for member in pack["summaries"]["change_summary"]["null_members"]:
            with self.subTest(null_member=member):
                row = [r for r in rows if "`%s`" % member in r.split("|")[1]]
                self.assertEqual(len(row), 1, member)
                self.assertIn("`null`", row[0])
        example = load(
            ROOT / "docs" / "design" / "examples" / "fund_nav" / "e2_update_material_change.change_summary.json"
        )
        self.assertIsNone(example["verdict_previous"])
        for stale in (
            "`verdict_previous` `PASS`",
            "`snapshot_seq` not increasing",
            "or its date does not parse",
            "generated and checked, outside the repository",
        ):
            with self.subTest(stale=stale):
                self.assertNotIn(stale, text)

    def test_text_uses_american_spelling(self):
        # The style guide asks for American spelling and "that is". The hashed release files keep their released
        # text, and the license texts are quoted as published.
        british = re.compile(r"(?i)\blicen[c]es?\b|\bauthori[s]e[ds]?\b|\bbehavio[u]rs?\b|\bi\.e\.|\be\.g\.")
        out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True).stdout
        for name in sorted(x for x in out.decode("utf-8").split("\0") if x):
            if name.startswith("LICENSE-") or re.match(
                r"profiles/[^/]+/[^/]+/(evidence-model\.md|policy-pack\.json)$", name
            ):
                continue
            raw = (ROOT / name).read_bytes()
            if b"\0" in raw[:4096]:
                continue
            with self.subTest(name):
                self.assertEqual(british.findall(raw.decode("utf-8")), [], name)


class Digests(unittest.TestCase):
    def test_every_release_matches_the_lock_and_the_index(self):
        import hashlib

        for asset, versions in LOCK.items():
            index = load(ROOT / "profiles" / asset / "index.json")
            self.assertEqual([e["version"] for e in index["releases"]], list(versions), asset)
            for e in index["releases"]:
                v = e["version"]
                rd = ROOT / "profiles" / asset / v
                model = "sha256:" + hashlib.sha256((rd / "evidence-model.md").read_bytes()).hexdigest()
                pack = pc.sha(pc.jcs(json.loads((rd / "policy-pack.json").read_text(encoding="utf-8"))))
                self.assertEqual(
                    (model, pack), tuple(versions[v]["digests"]), "%s %s differs from the lock" % (asset, v)
                )
                self.assertEqual((e["evidence_model_sha256"], e["policy_pack_sha256"]), (model, pack))

    def test_status_in_the_lock(self):
        for asset, versions in LOCK.items():
            sts = [versions[v]["status"] for v in versions]
            self.assertEqual(sts, ["superseded"] * (len(sts) - 1) + ["current"])

    def test_the_repository_passes(self):
        errors = pc.check_repo(ROOT, None)
        self.assertEqual(errors, [])

    @needs_protocol
    def test_the_repository_and_examples_pass(self):
        self.assertEqual(pc.check_repo(ROOT, PROTOCOL_PATH), [])


class Lock(unittest.TestCase):
    def test_released_digests_cannot_move_even_if_every_digest_is_recomputed(self):
        for asset in LOCK:
            for version in LOCK[asset]:
                with self.subTest(asset=asset, version=version), tempfile.TemporaryDirectory() as d:
                    root = copy_repo(Path(d), (asset,))
                    pdir = root / "profiles" / asset
                    model = (pdir / version / "evidence-model.md").read_bytes() + b"An added line.\n"
                    rewrite_release(pdir, version, model=model)
                    # Every digest now agrees with every other ...
                    self.assertEqual(pc.check_release(pdir, version), [])
                    # ... but the lock still catches it.
                    self.assertTrue(pc.check_lock(root, (asset,)), "the lock did not notice")


class AgainstTheBase(unittest.TestCase):
    """The lock cannot vouch for itself: a change that rewrites a released file, every digest and the lock together
    passes check_repo, and is refused only when the tree is compared with a base commit."""

    def repo(self, d: Path) -> Path:
        root = copy_repo(d)
        git = [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.com",
            "-c",
            "commit.gpgsign=false",
        ]
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-q", "-m", "base"], check=True)
        self.base = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        return root

    def relock(self, root: Path) -> None:
        lock = {}
        for asset in LOCK:
            idx = load(root / "profiles" / asset / "index.json")
            lock[asset] = {
                x["version"]: {"digests": [x["evidence_model_sha256"], x["policy_pack_sha256"]], "status": x["status"]}
                for x in idx["releases"]
            }
        dump(root / "tests" / "digests.lock.json", lock)
        # the rule vectors name the pack by digest, so an attacker rewrites them too
        for path in sorted((root / "tests" / "rule-vectors").glob("*/*.json")):
            v = load(path)
            if "profile" in v:
                asset = v["profile"]["policy_id"].rsplit(".", 1)[1]
                idx = load(root / "profiles" / asset / "index.json")
                v["profile"]["policy_pack_sha256"] = [
                    x for x in idx["releases"] if x["version"] == v["profile"]["version"]
                ][0]["policy_pack_sha256"]
                path.write_text(
                    json.dumps(v, indent=2, ensure_ascii=False) + chr(10), encoding="utf-8", newline=chr(10)
                )

    def test_a_rewritten_release_with_a_rewritten_lock_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.repo(Path(d))
            self.assertEqual(pc.check_against_base(root, self.base), [])
            pdir = root / "profiles" / "fund_nav"
            model = (pdir / CURRENT["fund_nav"] / "evidence-model.md").read_bytes() + b"\nOne more line.\n"
            rewrite_release(pdir, CURRENT["fund_nav"], model=model)
            self.relock(root)
            self.assertEqual(pc.check_repo(root, None), [], "the rewrite should pass the checks of one tree")
            errors = pc.check_against_base(root, self.base)
            self.assertTrue(any("evidence-model.md differs" in e for e in errors), errors)
            self.assertTrue(any("lock digests differ" in e for e in errors), errors)
            self.assertTrue(any("index digests differ" in e for e in errors), errors)

    def test_a_status_flip_without_a_new_release_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.repo(Path(d))
            lock = load(root / "tests" / "digests.lock.json")
            lock["property"][CURRENT["property"]]["status"] = "superseded"
            dump(root / "tests" / "digests.lock.json", lock)
            self.assertTrue(any("status moved" in e for e in pc.check_against_base(root, self.base)))

    def test_adding_a_release_is_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.repo(Path(d))
            add_release(root / "profiles" / "fund_nav", "1.1.0")
            self.relock(root)
            self.assertEqual(pc.check_lock(root), [])
            self.assertEqual(pc.check_against_base(root, self.base), [])

    def test_an_unknown_base_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.repo(Path(d))
            self.assertTrue(pc.check_against_base(root, "0" * 40))


class ByteFuzz(unittest.TestCase):
    """Alter a file in many ways; a release must never pass with a changed byte that changes the meaning, and no
    check may raise."""

    N = 40

    def mutate(self, rng: random.Random, raw: bytes) -> bytes:
        kind = rng.choice(["flip", "delete", "insert", "truncate", "dupline", "swaplines", "zero", "overwrite_run"])
        b = bytearray(raw)
        if not b:
            return bytes(b)
        i = rng.randrange(len(b))
        if kind == "flip":
            b[i] = (b[i] + rng.randrange(1, 256)) % 256
        elif kind == "delete":
            del b[i]
        elif kind == "insert":
            b.insert(i, rng.randrange(256))
        elif kind == "truncate":
            b = b[:i]
        elif kind == "zero":
            b[i] = 0
        elif kind == "overwrite_run":
            for k in range(i, min(len(b), i + rng.randrange(1, 12))):
                b[k] = rng.randrange(256)
        else:
            lines = bytes(b).split(b"\n")
            j = rng.randrange(len(lines))
            if kind == "dupline":
                lines.insert(j, lines[j])
            else:
                k = rng.randrange(len(lines))
                lines[j], lines[k] = lines[k], lines[j]
            b = bytearray(b"\n".join(lines))
        return bytes(b)

    def run_target(self, asset: str, rel_path: str, seed: int):
        rng = random.Random(seed)
        original = (ROOT / "profiles" / asset / rel_path).read_bytes()
        is_json = rel_path.endswith(".json")
        try:
            original_value = pc.load_strict(original) if is_json else None
        except pc.ProfileError:
            original_value = None
        refused = 0
        with tempfile.TemporaryDirectory() as d:
            root = copy_repo(Path(d), (asset,))
            target = root / "profiles" / asset / rel_path
            for n in range(self.N):
                mutated = self.mutate(rng, original)
                if mutated == original:
                    continue
                target.write_bytes(mutated)
                try:
                    errors = pc.check_profile(root / "profiles" / asset) + pc.check_lock(root, (asset,))
                except Exception as ex:  # a check must fail closed, never raise
                    self.fail("%s %s mutation %d raised %r" % (asset, rel_path, n, ex))
                finally:
                    target.write_bytes(original)
                if is_json:
                    try:
                        same = pc.load_strict(mutated) == original_value
                    except pc.ProfileError:
                        same = False
                    if same:
                        # Only whitespace changed: the same document, so it must still pass.
                        self.assertEqual(errors, [], "%s %s: a whitespace-only change was refused" % (asset, rel_path))
                        continue
                self.assertTrue(errors, "%s %s mutation %d passed: %r" % (asset, rel_path, n, mutated[:60]))
                refused += 1
        self.assertGreater(refused, self.N // 2)

    def test_current_pack(self):
        for i, asset in enumerate(LOCK):
            with self.subTest(asset):
                self.run_target(asset, "%s/policy-pack.json" % CURRENT[asset], 100 + i)

    def test_current_model(self):
        for i, asset in enumerate(LOCK):
            with self.subTest(asset):
                self.run_target(asset, "%s/evidence-model.md" % CURRENT[asset], 200 + i)

    def test_current_release_descriptor(self):
        for i, asset in enumerate(LOCK):
            with self.subTest(asset):
                self.run_target(asset, "%s/release.json" % CURRENT[asset], 300 + i)

    def test_index(self):
        for i, asset in enumerate(LOCK):
            with self.subTest(asset):
                self.run_target(asset, "index.json", 400 + i)

    def test_superseded_release_files(self):
        if all(len(LOCK[asset]) == 1 for asset in LOCK):
            self.skipTest("no profile has a superseded release")
        for i, asset in enumerate(LOCK):
            for v in list(LOCK[asset])[:-1]:
                for f in ("policy-pack.json", "evidence-model.md"):
                    with self.subTest(asset=asset, version=v, file=f):
                        self.run_target(asset, "%s/%s" % (v, f), 500 + i)

    def test_truncation_at_many_points(self):
        for asset in LOCK:
            for f in ("policy-pack.json", "evidence-model.md", "release.json"):
                raw = (ROOT / "profiles" / asset / CURRENT[asset] / f).read_bytes()
                for cut in range(0, len(raw), max(1, len(raw) // 40)):
                    with self.subTest(asset=asset, file=f, cut=cut), tempfile.TemporaryDirectory() as d:
                        root = copy_repo(Path(d), (asset,))
                        (root / "profiles" / asset / CURRENT[asset] / f).write_bytes(raw[:cut])
                        errors = pc.check_profile(root / "profiles" / asset)
                        self.assertTrue(errors)

    def test_missing_and_empty_files(self):
        for asset in LOCK:
            for f in ("policy-pack.json", "evidence-model.md", "release.json"):
                for mode in ("missing", "empty", "directory"):
                    with self.subTest(asset=asset, file=f, mode=mode), tempfile.TemporaryDirectory() as d:
                        root = copy_repo(Path(d), (asset,))
                        path = root / "profiles" / asset / CURRENT[asset] / f
                        path.unlink()
                        if mode == "empty":
                            path.write_bytes(b"")
                        elif mode == "directory":
                            path.mkdir()
                        self.assertTrue(pc.check_profile(root / "profiles" / asset))

    def test_random_bytes_never_pass_and_never_raise(self):
        rng = random.Random(7)
        for asset in LOCK:
            for f in ("policy-pack.json", "evidence-model.md", "release.json"):
                with tempfile.TemporaryDirectory() as d:
                    root = copy_repo(Path(d), (asset,))
                    (root / "profiles" / asset / CURRENT[asset] / f).write_bytes(
                        bytes(rng.randrange(256) for _ in range(300))
                    )
                    self.assertTrue(pc.check_profile(root / "profiles" / asset))


class SemanticAttacks(unittest.TestCase):
    """The attacker changes the pack and recomputes every digest; the structure and meaning checks must refuse."""

    def attack(self, asset, edit, version=None, expect=None, keep=False):
        version = version or CURRENT[asset]
        with tempfile.TemporaryDirectory() as d:
            root = copy_repo(Path(d), (asset,))
            pdir = root / "profiles" / asset
            pack = load(pdir / version / "policy-pack.json")
            edit(pack)
            rewrite_release(pdir, version, pack=pack, keep_model_digest=keep)
            errors = pc.check_release(pdir, version)
            self.assertTrue(errors, "the altered pack passed")
            if expect:
                self.assertTrue(any(expect in e for e in errors), "%r not in %r" % (expect, errors))

    def test_attacks(self):
        def first_rule(p):
            return p["rules"][0]

        cases = {
            "unknown code": (lambda p: first_rule(p)["cites"].__setitem__("ok", ["NOT_A_CODE"]), "may not cite"),
            "fail code": (
                lambda p: first_rule(p)["cites"].__setitem__("ok", ["INTEGRITY_CHECK_FAILED"]),
                "may not cite",
            ),
            "authorization code": (
                lambda p: first_rule(p)["cites"].__setitem__("ok", ["AUTHORIZATION_VERIFIED"]),
                "may not cite",
            ),
            "code cited twice": (
                lambda p: first_rule(p)["cites"].__setitem__("ok", ["NEEDS_REVIEW", "NEEDS_REVIEW"]),
                "twice",
            ),
            "rule cites nothing": (lambda p: first_rule(p).__setitem__("cites", {}), "cites nothing"),
            "unknown rule kind": (lambda p: first_rule(p).__setitem__("kind", "run_code"), "unknown kind"),
            "workflows as string": (lambda p: first_rule(p).__setitem__("workflows", "both"), "workflows"),
            "unknown workflow": (lambda p: first_rule(p).__setitem__("workflows", ["other"]), "workflows"),
            "duplicate rule id": (lambda p: p["rules"].append(copy.deepcopy(p["rules"][0])), "duplicate rule"),
            "drop a cited code": (
                lambda p: p["rules"].__setitem__(slice(None), [r for r in p["rules"] if r["kind"] != "freshness"]),
                "exactly the policy codes",
            ),
            "string parameter": (lambda p: _first_value(p).__setitem__("value", "5"), "not an integer"),
            "bool parameter": (lambda p: _first_value(p).__setitem__("value", True), "not an integer"),
            "negative parameter": (lambda p: _first_value(p).__setitem__("value", -1), "not an integer"),
            "parameter above the limit": (lambda p: _first_value(p).__setitem__("value", 100001), "not an integer"),
            "wrong version": (lambda p: p.__setitem__("version", "9.9.9"), "version"),
            "major zero": (lambda p: p.__setitem__("version", "0.1.0"), "version"),
            "draft label": (lambda p: p.__setitem__("version", "1.0.0-draft.1"), "version"),
            "preview zero": (lambda p: p.__setitem__("version", "1.0.0-preview.0"), "version"),
            "wrong asset type": (lambda p: p.__setitem__("asset_type", "other"), "asset_type"),
            "wrong policy id": (lambda p: p.__setitem__("policy_id", "loquitur.policy.x"), "policy_id"),
            "wrong format": (lambda p: p.__setitem__("schema_version", "loquitur.policy_pack.v1"), "schema_version"),
            "wrong catalog": (lambda p: p.__setitem__("reason_code_catalog_version", "1.0.0"), "catalog"),
            "model digest unlabelled": (
                lambda p: p.__setitem__("evidence_model_sha256", "9" * 64),
                "evidence_model_sha256",
            ),
            "preview notice dropped": (lambda p: p.__setitem__("preview_notice", "Stable."), "preview"),
            "parameters notice dropped": (
                lambda p: p.__setitem__("parameters_notice", "Fixed values."),
                "parameters_notice",
            ),
            "claim with unknown class": (
                lambda p: p["claims"][0].__setitem__("supported_by", ["nothing"]),
                "unknown class",
            ),
            "claim not key": (lambda p: p["claims"][0].__setitem__("key", False), "declaration"),
            "duplicate claim": (lambda p: p["claims"].append(copy.deepcopy(p["claims"][0])), "duplicate claim"),
            "class required and recommended": (
                lambda p: p["document_classes"][0].__setitem__(
                    "recommended_in", list(p["document_classes"][0]["required_in"])
                ),
                "both required and recommended",
            ),
            "unknown date rule": (
                lambda p: p["document_classes"][0].__setitem__("date_rules", [{"op": "whenever"}]),
                "date rule",
            ),
            "inverted band": (_invert_band, "band"),
            "exemption removed": (lambda p: p["inventory_exempt"].remove("p1.json"), "inventory_exempt"),
            "member removed": (lambda p: p.pop("roles"), "roles"),
            "support level lowered": (lambda p: p.__setitem__("required_support_level", "asserted"), "support levels"),
            "unknown role claim": (lambda p: p["roles"].__setitem__("date_claim", "nothing"), "role"),
            "identity claim unknown": (lambda p: p.__setitem__("identity_claim", "nothing"), "identity_claim"),
            "predecessor workflow unknown": (lambda p: p["predecessor_workflows"].append("other"), "predecessor"),
            "move measure unknown": (
                lambda p: p["material_change"]["moves"][0].__setitem__("measure", "ratio"),
                "measure",
            ),
            "move on a text claim": (
                lambda p: p["material_change"]["moves"][0].__setitem__("claim", p["identity_claim"]),
                "numeric claim",
            ),
            "move parameter unknown": (
                lambda p: p["material_change"]["moves"][0].__setitem__("parameter", "nothing"),
                "parameter",
            ),
            "move with another member": (
                lambda p: p["material_change"]["moves"][0].__setitem__("basis", "x"),
                "malformed",
            ),
            "structural claim unknown": (lambda p: p["material_change"]["structural"].append("nothing"), "structural"),
            "non-ASCII text": (
                lambda p: p["rules"][0].__setitem__("name", p["rules"][0]["name"] + " café"),
                "non-ASCII",
            ),
            "non-ASCII member name": (lambda p: p["sources"][0].__setitem__("title", "délai"), "non-ASCII"),
        }
        for asset in LOCK:
            for name, (edit, expect) in cases.items():
                if name == "float parameter":
                    continue
                with self.subTest(asset=asset, attack=name):
                    self.attack(asset, edit, expect=expect, keep=(name == "model digest unlabelled"))

    def test_text_level_attacks_on_the_pack(self):
        for asset in LOCK:
            raw = (ROOT / "profiles" / asset / CURRENT[asset] / "policy-pack.json").read_text(encoding="utf-8")
            attacks = {
                "float": re.sub(r'"value": ([0-9]+)', r'"value": \1.5', raw, count=1),
                "duplicate member": raw.replace(
                    '"version": "%s",' % CURRENT[asset], '"version": "%s",\n  "version": "9.9.9",' % CURRENT[asset], 1
                ),
                "nan": raw.replace('"required_support_level": "located"', '"required_support_level": NaN'),
            }
            for name, text in attacks.items():
                with self.subTest(asset=asset, attack=name), tempfile.TemporaryDirectory() as d:
                    root = copy_repo(Path(d), (asset,))
                    self.assertNotEqual(text, raw, "the attack changed nothing")
                    (root / "profiles" / asset / CURRENT[asset] / "policy-pack.json").write_text(
                        text, encoding="utf-8", newline="\n"
                    )
                    self.assertTrue(pc.check_release(root / "profiles" / asset, CURRENT[asset]))

    def test_model_edits_with_recomputed_digests_are_caught_by_the_lock_only(self):
        # A changed model with every digest recomputed is self-consistent: the lock is what refuses it.
        for asset in LOCK:
            with tempfile.TemporaryDirectory() as d:
                root = copy_repo(Path(d), (asset,))
                pdir = root / "profiles" / asset
                raw = (
                    (pdir / CURRENT[asset] / "evidence-model.md")
                    .read_bytes()
                    .replace(b"Released as", b"Stable, endorsed and released as", 1)
                )
                rewrite_release(pdir, CURRENT[asset], model=raw)
                self.assertEqual(pc.check_release(pdir, CURRENT[asset]), [])
                self.assertTrue(pc.check_lock(root, (asset,)))


class IndexAndVersions(unittest.TestCase):
    def index_attack(self, asset, edit, expect_error=True):
        # The attacks run on an index with two releases, so that the chain they break exists.
        with tempfile.TemporaryDirectory() as d:
            root = copy_repo(Path(d), (asset,))
            pdir = root / "profiles" / asset
            add_release(pdir)
            idx = load(pdir / "index.json")
            edit(idx, pdir)
            (pdir / "index.json").write_text(json.dumps(idx, indent=2) + "\n", encoding="utf-8", newline="\n")
            errors = pc.check_index(pdir)
            self.assertEqual(bool(errors), expect_error, errors)
            return pdir

    def test_index_attacks(self):
        cases = {
            "two current": lambda i, d: i["releases"][-2].__setitem__("status", "current"),
            "none current": lambda i, d: i["releases"][-1].__setitem__("status", "superseded"),
            "old one current instead": lambda i, d: (
                i["releases"][0].__setitem__("status", "current"),
                i["releases"][-1].__setitem__("status", "superseded"),
            ),
            "unknown status": lambda i, d: i["releases"][-1].__setitem__("status", "withdrawn"),
            "wrong order": lambda i, d: i["releases"].reverse(),
            "entry removed": lambda i, d: i["releases"].pop(0),
            "entry added without directory": lambda i, d: i["releases"].append(
                dict(i["releases"][-1], version="9.0.0")
            ),
            "version twice": lambda i, d: i["releases"].append(copy.deepcopy(i["releases"][-1])),
            "chain broken": lambda i, d: i["releases"][1].__setitem__(
                "supersedes", CURRENT[d.name] if i["releases"][1]["supersedes"] != CURRENT[d.name] else None
            ),
            "superseded_by wrong": lambda i, d: i["releases"][0].__setitem__("superseded_by", "9.9.9"),
            "current with superseded_by": lambda i, d: i["releases"][-1].__setitem__("superseded_by", "9.9.9"),
            "shared digest": lambda i, d: i["releases"][0].__setitem__(
                "policy_pack_sha256", i["releases"][-1]["policy_pack_sha256"]
            ),
            "unlabelled digest": lambda i, d: i["releases"][0].__setitem__("policy_pack_sha256", "a" * 64),
            "uppercase digest": lambda i, d: i["releases"][0].__setitem__("policy_pack_sha256", "sha256:" + "A" * 64),
            "wrong profile id": lambda i, d: i.__setitem__("profile_id", "loquitur.profile.other"),
            "note dropped": lambda i, d: i.__setitem__("note", "Stable."),
            "publication claim": lambda i, d: i.__setitem__("publication", "Published."),
            "releases not a list": lambda i, d: i.__setitem__("releases", {}),
            "no releases": lambda i, d: i.__setitem__("releases", []),
            "bad version": lambda i, d: i["releases"][0].__setitem__("version", "01.0.0"),
            "draft label indexed": lambda i, d: i["releases"][0].__setitem__("version", "1.0.0-draft.1"),
            "another label indexed": lambda i, d: i["releases"][0].__setitem__("version", "1.0.0-rc.1"),
        }
        for asset in LOCK:
            for name, edit in cases.items():
                with self.subTest(asset=asset, attack=name):
                    self.index_attack(asset, edit)

    def test_publication_statements(self):
        # release.json and index.json are not hashed, so the statement changes at publication without a new release.
        public = "Published at https://github.com/loquitur-dev/loquitur-profiles"
        for asset in LOCK:
            for statement, accepted in (
                (public, True),
                ("Not published: kept in a local repository.", True),
                ("Published at https://example.com/loquitur-profiles", False),
                ("Published.", False),
            ):
                with self.subTest(asset=asset, statement=statement), tempfile.TemporaryDirectory() as d:
                    root = copy_repo(Path(d), (asset,))
                    pdir = root / "profiles" / asset
                    paths = [pdir / "index.json"] + [pdir / v / "release.json" for v in LOCK[asset]]
                    for path in paths:
                        doc = load(path)
                        doc["publication"] = statement
                        path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")
                    self.assertEqual(not pc.check_profile(pdir), accepted, pc.check_profile(pdir))
                    self.assertEqual(not pc.check_index(pdir), accepted)

    def test_directory_without_entry(self):
        for asset in LOCK:
            with tempfile.TemporaryDirectory() as d:
                root = copy_repo(Path(d), (asset,))
                pdir = root / "profiles" / asset
                (pdir / "3.0.0").mkdir()
                self.assertTrue(pc.check_index(pdir))

    def test_select_release_refuses_superseded_for_new_runs(self):
        for asset in LOCK:
            pdir = ROOT / "profiles" / asset
            self.assertEqual(pc.select_release(pdir)["version"], CURRENT[asset])
            self.assertEqual(pc.select_release(pdir, CURRENT[asset])["version"], CURRENT[asset])
            with self.assertRaises(pc.ProfileError):
                pc.select_release(pdir, "9.9.9")
            with self.subTest(asset=asset), tempfile.TemporaryDirectory() as d:
                root = copy_repo(Path(d), (asset,))
                later = root / "profiles" / asset
                add_release(later, "1.1.0")
                self.assertEqual(pc.select_release(later)["version"], "1.1.0")
                with self.assertRaises(pc.ProfileError):
                    pc.select_release(later, CURRENT[asset])
                # a superseded release can still be looked up, for reading an old receipt
                self.assertEqual(pc.select_release(later, CURRENT[asset], for_new_run=False)["status"], "superseded")

    def test_select_release_refuses_a_broken_index(self):
        for asset in LOCK:
            with tempfile.TemporaryDirectory() as d:
                root = copy_repo(Path(d), (asset,))
                pdir = root / "profiles" / asset
                add_release(pdir)
                idx = load(pdir / "index.json")
                idx["releases"][0]["status"] = "current"
                (pdir / "index.json").write_text(json.dumps(idx), encoding="utf-8", newline="\n")
                with self.assertRaises(pc.ProfileError):
                    pc.select_release(pdir)
                (pdir / "index.json").write_bytes(b"{")
                with self.assertRaises(pc.ProfileError):
                    pc.select_release(pdir)


@needs_protocol
class Examples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = pc.load_catalog(PROTOCOL_PATH)
        cls.packs = {}
        cls.digests = {}
        for asset in LOCK:
            cur = pc.select_release(ROOT / "profiles" / asset)
            cls.packs[asset] = load(ROOT / "profiles" / asset / cur["version"] / "policy-pack.json")
            cls.digests[asset] = cur["policy_pack_sha256"]

    def examples(self):
        for asset in LOCK:
            for f in sorted((ROOT / "docs" / "design" / "examples" / asset).glob("*.json")):
                yield asset, f, json.loads(f.read_text(encoding="utf-8"))

    def errors(self, asset, obj):
        if "object_type" in obj:
            return pc.summary_errors(
                obj,
                pack=self.packs[asset],
                pack_digest=self.digests[asset],
                catalog=self.catalog,
                protocol_root=PROTOCOL_PATH,
            )
        return pc.input_errors(obj, self.packs[asset])

    def test_every_example_is_valid(self):
        n = 0
        for asset, f, obj in self.examples():
            with self.subTest(f.name):
                self.assertEqual(self.errors(asset, obj), [])
                n += 1
        self.assertGreaterEqual(n, 25)

    def test_negative_cases_for_every_summary(self):
        generic = {
            "unknown member": lambda o: o.__setitem__("surprise", 1),
            "object_type removed": lambda o: o.pop("object_type"),
            "wrong schema_version": lambda o: o.__setitem__("schema_version", "v9"),
            "wrong object_type": lambda o: o.__setitem__("object_type", "other"),
            "asset type with a capital": lambda o: o.__setitem__("asset_type", "Fund_NAV"),
            "bundle_id removed": lambda o: (
                o.pop("bundle_id", None) if "bundle_id" in o else o.__setitem__("schema_version", "v9")
            ),
        }
        verification = {
            "status raised": lambda o: o.__setitem__("status", "fail" if o["status"] != "fail" else "pass"),
            "status unknown": lambda o: o.__setitem__("status", "unknown"),
            "reason codes emptied": lambda o: o.__setitem__("reason_codes", []),
            "reason codes removed": lambda o: o.pop("reason_codes"),
            "code outside the catalog": lambda o: o["reason_codes"].append("NOT_A_CODE"),
            "code twice": lambda o: o["reason_codes"].append(o["reason_codes"][0]),
            "a fail code added": lambda o: o["reason_codes"].append("INTEGRITY_CHECK_FAILED"),
            "authorization code added": lambda o: o["reason_codes"].append("AUTHORIZATION_VERIFIED"),
            "key_checks removed": lambda o: o.pop("key_checks"),
            "key_checks authorization": lambda o: o["key_checks"].append(
                {"check_id": "authorization", "status": "pass"}
            ),
            "pack digest changed": lambda o: o.__setitem__("policy_pack_sha256", "sha256:" + "0" * 64),
            "pack digest unlabelled": lambda o: o.__setitem__("policy_pack_sha256", "0" * 64),
            "policy version wrong": lambda o: o.__setitem__("policy_version", o["policy_version"] + 1),
            "policy id wrong": lambda o: o.__setitem__("policy_id", "loquitur.policy.other"),
            "clock invalid": lambda o: o["policy_checks"].__setitem__("evaluation_clock_iso", "2026-13-45T99:00:00Z"),
            "rule trace truncated": lambda o: o["policy_checks"]["rules"].pop(0),
            "rule trace cut at the end": lambda o: o["policy_checks"]["rules"].pop(),
            "rule trace cut to three rules": lambda o: o["policy_checks"]["rules"].__delitem__(slice(3, None)),
            "rule renamed": lambda o: o["policy_checks"]["rules"][-1].__setitem__("name", "inventory"),
            "code moved to a rule that cannot cite it": lambda o: _move_codes(o["policy_checks"]["rules"], 0, 3),
            "result above its codes": lambda o: o["policy_checks"]["rules"][0].__setitem__("result", "review"),
            "result with no code": lambda o: _first_without_codes(o["policy_checks"]["rules"]).__setitem__(
                "result", "warn"
            ),
            "codes as a string": lambda o: o["policy_checks"]["rules"][0].__setitem__("codes", "NEEDS_REVIEW"),
            "rule result unknown": lambda o: o["policy_checks"]["rules"][0].__setitem__("result", "maybe"),
            "traced code differs": lambda o: o["policy_checks"]["rules"][0].__setitem__("codes", ["NEEDS_REVIEW"]),
            "vocabulary version": lambda o: o.__setitem__("reason_code_vocabulary_version", "loquitur.reason_codes.v2"),
        }
        review_only = {
            "context removed": lambda o: o.pop("reason_context"),
            "context for unknown code": lambda o: o["reason_context"].append({"code": "NOT_A_CODE"}),
        }
        for asset, f, obj in self.examples():
            if "object_type" not in obj:
                continue
            attacks = dict(generic)
            if obj["object_type"] == "verification_summary":
                attacks.update(verification)
                if obj["status"] in ("review", "fail"):
                    attacks.update(review_only)
            for name, edit in attacks.items():
                with self.subTest(example=f.name, attack=name):
                    mutated = copy.deepcopy(obj)
                    edit(mutated)
                    if mutated == obj:
                        continue
                    self.assertTrue(self.errors(asset, mutated), "the altered example passed")
        # the same attack on the unaltered example passes, so the failures above come from the attack
        for asset, f, obj in self.examples():
            self.assertEqual(self.errors(asset, obj), [])

    def test_negative_cases_for_coverage_change_and_lineage(self):
        edits = {
            "coverage": {
                "negative count": lambda o: o["coverage"].__setitem__("required_present", -1),
                "wrong type": lambda o: o.__setitem__("required_document_classes", "x"),
                "readiness removed": lambda o: o.pop("readiness"),
            },
            "change": {
                "wrong verdict word": lambda o: o.__setitem__("verdict_current", "pass"),
                "snapshot zero": lambda o: o.__setitem__("snapshot_seq_current", 0),
                "current id removed": lambda o: o.pop("current_bundle_id"),
            },
            "lineage": {
                "snapshot zero": lambda o: o.__setitem__("current_snapshot_seq", 0),
                "wrong type": lambda o: o.__setitem__("history_count", "2"),
            },
        }
        seen = set()
        for asset, f, obj in self.examples():
            kind = {"coverage_summary": "coverage", "change_summary": "change", "lineage_summary": "lineage"}.get(
                obj.get("object_type")
            )
            if not kind:
                continue
            seen.add(kind)
            for name, edit in edits[kind].items():
                with self.subTest(example=f.name, attack=name):
                    mutated = copy.deepcopy(obj)
                    try:
                        edit(mutated)
                    except KeyError:
                        continue
                    self.assertTrue(self.errors(asset, mutated), "the altered example passed")
        self.assertEqual(seen, {"coverage", "change", "lineage"})

    def test_negative_cases_for_every_canonical_input(self):
        def claim(o, name):
            return o["claims"][name]

        attacks = {
            "claim added": lambda o, a: o["claims"].__setitem__("extra", {"value": "1", "support": []}),
            "decimal with a comma": lambda o, a: claim(o, a["decimal"]).__setitem__("value", "9,645"),
            "decimal with an exponent": lambda o, a: claim(o, a["decimal"]).__setitem__("value", "1e3"),
            "decimal as a number": lambda o, a: claim(o, a["decimal"]).__setitem__("value", 9.5),
            "date impossible": lambda o, a: claim(o, "valuation_date").__setitem__("value", "2026-13-01"),
            "date with time": lambda o, a: claim(o, "valuation_date").__setitem__("value", "2026-09-30T00:00:00Z"),
            "currency lowercase": lambda o, a: claim(o, "reporting_currency").__setitem__("value", "eur"),
            "unknown scheme": lambda o, a: o["subject"].__setitem__("scheme", "passport"),
            "workflow unknown": lambda o, a: o.__setitem__("workflow", "other"),
            "clock invalid": lambda o, a: o.__setitem__("evaluation_clock", "yesterday"),
            "member added": lambda o, a: o.__setitem__("surprise", 1),
            "support cites a missing document": lambda o, a: claim(o, a["claim"])["support"].append(
                {"document": "documents/none.pdf", "locator": "p.1", "found": "x"}
            ),
            "document of the wrong class": lambda o, a: o["documents"].__setitem__(
                next(iter(o["documents"])), {"class": "nothing", "as_of": "2026-01-01"}
            ),
            "document name with a space": lambda o, a: o["documents"].__setitem__(
                "documents/a b.pdf", {"class": "nothing", "as_of": "2026-01-01"}
            ),
            "document as a string": lambda o, a: o["documents"].__setitem__(
                next(iter(o["documents"])), "valuation_report"
            ),
            "document date as a number": lambda o, a: o["documents"][next(iter(o["documents"]))].__setitem__(
                "as_of", 20260101
            ),
            "support names a list": lambda o, a: claim(o, a["claim"])["support"].append(
                {"document": ["x"], "locator": "p.1", "found": "x"}
            ),
            "predecessor malformed or kept in the first workflow": lambda o, a: o.__setitem__(
                "predecessor", {"bundle_id": "x"}
            ),
        }
        info = {
            "fund_nav": {"claim": "nav_per_unit", "decimal": "nav_per_unit"},
            "property": {"claim": "appraised_value", "decimal": "area_sqm"},
        }
        count = 0
        for asset, f, obj in self.examples():
            if "object_type" in obj:
                continue
            for name, edit in attacks.items():
                with self.subTest(example=f.name, attack=name):
                    mutated = copy.deepcopy(obj)
                    edit(mutated, info[asset])
                    self.assertNotEqual(mutated, obj)
                    self.assertTrue(self.errors(asset, mutated), "the altered input passed")
                    count += 1
        self.assertGreater(count, 40)

    def test_inputs_the_model_judges_are_not_refused(self):
        # The evidence models refuse only a value that is not of its type. A missing claim (FN-001, PR-001), a
        # missing or unparseable as_of (MARK_ASOF_UNPARSEABLE) and an update without a predecessor (FN-001,
        # PR-001) are inputs the rules judge, so an example of those outcomes can be written.
        judged = {
            "claim removed": lambda o, a: o["claims"].pop(a["claim"]),
            "document date impossible": lambda o, a: o["documents"][next(iter(o["documents"]))].__setitem__(
                "as_of", "2026-02-30"
            ),
            "document date not a date": lambda o, a: o["documents"][next(iter(o["documents"]))].__setitem__(
                "as_of", "end of June"
            ),
        }
        info = {"fund_nav": {"claim": "nav_per_unit"}, "property": {"claim": "appraised_value"}}
        for asset, f, obj in self.examples():
            if "object_type" in obj:
                continue
            cases = dict(judged)
            if obj["predecessor"] is not None:
                cases["update without a predecessor"] = lambda o, a: o.__setitem__("predecessor", None)
            for name, edit in cases.items():
                with self.subTest(example=f.name, case=name):
                    mutated = copy.deepcopy(obj)
                    edit(mutated, info[asset])
                    self.assertEqual(self.errors(asset, mutated), [])

    def test_coverage_change_and_lineage_follow_the_pack(self):
        edits = {
            "coverage_summary": {
                "a required class dropped": lambda o: o["required_document_classes"].pop(0),
                "a recommended class made required": lambda o: o["required_document_classes"].append(
                    o["recommended_document_classes"].pop()
                ),
                "status outside the pack's words": lambda o: o.__setitem__("coverage_status", "totally_made_up"),
                "another asset type": lambda o: o.__setitem__(
                    "asset_type", "property" if o["asset_type"] == "fund_nav" else "fund_nav"
                ),
                "missing classes do not follow": lambda o: o["missing_required_document_classes"].append(
                    o["required_document_classes"][0]
                ),
            },
            "lineage_summary": {
                "continuity word outside the pack": lambda o: o.__setitem__("continuity_status", "nonsense"),
                "another asset type": lambda o: o.__setitem__(
                    "asset_type", "property" if o["asset_type"] == "fund_nav" else "fund_nav"
                ),
            },
            "change_summary": {
                "mark_delta_k set": lambda o: o.__setitem__("mark_delta_k", 1.5),
                "basis names an unknown claim": lambda o: (
                    o["materiality_basis"].__setitem__("claim_type", "nothing")
                    if o.get("materiality_basis")
                    else o.__setitem__("mark_delta_k", 2.5)
                ),
            },
        }
        seen = set()
        for asset, f, obj in self.examples():
            ot = obj.get("object_type")
            for name, edit in edits.get(ot, {}).items():
                seen.add(ot)
                with self.subTest(example=f.name, attack=name):
                    mutated = copy.deepcopy(obj)
                    edit(mutated)
                    self.assertNotEqual(mutated, obj)
                    errs = self.errors(asset, mutated)
                    self.assertTrue([x for x in errs if not x.startswith("schema:")], errs)
        self.assertEqual(seen, set(edits))

    def test_wrongly_typed_examples_are_reported_not_raised(self):
        # profilecheck reports a malformed example as an error string and goes on; it never stops with a traceback.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            copy_repo(root)
            shutil.copytree(ROOT / "docs" / "design" / "examples", root / "docs" / "design" / "examples")
            ex = root / "docs" / "design" / "examples" / "fund_nav"
            v = load(ex / "e1_initial_pass.verification_summary.json")
            v["freshness_posture"] = ["x"]
            dump(ex / "e1_initial_pass.verification_summary.json", v)
            v = load(ex / "e2_update_material_change.verification_summary.json")
            v["policy_checks"] = ["x"]
            dump(ex / "e2_update_material_change.verification_summary.json", v)
            i = load(ex / "e1_initial_pass.canonical_input.json")
            next(iter(i["claims"].values()))["support"][0]["document"] = ["x"]
            first = next(iter(i["documents"]))
            i["documents"][first] = {"class": ["x"], "as_of": "2026-01-01"}
            dump(ex / "e1_initial_pass.canonical_input.json", i)
            errors = pc.check_repo(root, PROTOCOL_PATH)
            self.assertTrue(any(x.startswith("e1_initial_pass.verification_summary.json") for x in errors), errors)
            self.assertTrue(
                any(x.startswith("e2_update_material_change.verification_summary.json") for x in errors), errors
            )
            self.assertTrue(any(x.startswith("e1_initial_pass.canonical_input.json") for x in errors), errors)

    def test_an_index_with_no_release_is_reported_not_raised(self):
        with tempfile.TemporaryDirectory() as td:
            root = copy_repo(Path(td))
            idx = load(root / "profiles" / "fund_nav" / "index.json")
            idx["releases"] = []
            dump(root / "profiles" / "fund_nav" / "index.json", idx)
            errors = pc.check_repo(root, None)
            self.assertIn("fund_nav: index has no releases", errors)

    def test_property_integer_string_refuses_leading_zeros(self):
        for asset, f, obj in self.examples():
            if asset == "property" and "claims" in obj:
                for bad in ("0920", "+920", "-1", " 920", "920 ", "9.2", "10001", ""):
                    with self.subTest(example=f.name, value=bad):
                        m = copy.deepcopy(obj)
                        m["claims"]["occupancy_bps"]["value"] = bad
                        self.assertTrue(self.errors(asset, m))
                for good in ("0", "9200", "10000"):
                    m = copy.deepcopy(obj)
                    m["claims"]["occupancy_bps"]["value"] = good
                    self.assertEqual(self.errors(asset, m), [])

    def test_decimal_accepts_leading_zeros(self):
        for asset, f, obj in self.examples():
            if asset == "property" and "claims" in obj:
                m = copy.deepcopy(obj)
                m["claims"]["area_sqm"]["value"] = "007.50"
                self.assertEqual(self.errors(asset, m), [])

    def test_the_freshness_contradiction_is_caught(self):
        # The error found in example p3: FRESHNESS_OK cited next to a class in the warning band.
        for asset, f, obj in self.examples():
            if obj.get("object_type") == "verification_summary" and "FRESHNESS_WARNING" in obj["reason_codes"]:
                m = copy.deepcopy(obj)
                m["reason_codes"] = [c if c != "FRESHNESS_WARNING" else "FRESHNESS_OK" for c in m["reason_codes"]]
                for r in m["policy_checks"]["rules"]:
                    r["codes"] = ["FRESHNESS_OK" if c == "FRESHNESS_WARNING" else c for c in r["codes"]]
                self.assertTrue(self.errors(asset, m))


if __name__ == "__main__":
    unittest.main()

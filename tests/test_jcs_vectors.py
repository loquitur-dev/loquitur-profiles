"""profilecheck.jcs against the reference test data of RFC 8785 (docs/primitives.md).

tests/vectors/json-canonicalization/ holds the input/, output/ and outhex/ files of the testdata/ directory of
the json-canonicalization project, the reference implementation by the author of RFC 8785, commit
dc406ceaf94b5fa554fcabb92c091089c2357e83, unmodified and pinned here by SHA-256 (tests/vectors/README.md).

``jcs`` is a partial canonicalizer on purpose: it serves the policy packs, which hold objects, arrays, strings,
integers in the safe range (|n| <= 2^53 - 1), booleans and null, and it refuses a float or a larger integer
(docs/primitives.md). How each vector maps:

* arrays, french, unicode, weird: in scope. The input is read with ``load_strict(allow_float=True)`` and
  ``jcs`` must give exactly the bytes of output/<name>.json (which equal outhex/<name>.txt, also checked).
* structures (56.0) and values (floats, 1E30): they hold numbers that are not integers in JSON's grammar, which
  this canonicalizer refuses by design, so the expected outcome is ProfileError, not the output file. structures
  is read and then refused by ``jcs``; values is refused by ``load_strict`` already, under the input strictness
  of the protocol (1E30 is outside the safe range, 333333333.33333329 carries more precision than binary64 holds).

RFC 8785 Appendix B (number serialization samples) adds the rows whose value is an integer: 0 must serialize as
``0``; the 2^53, -2^53 and ~2^68 rows are outside the safe range (Appendix B note 1) and must be refused. Its other rows are
not integers and would be refused as floats; they are not repeated here. The ES6 number file of the project
(100 million lines, hosted outside the repository) is left out: it tests float serialization only.
"""

import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import profilecheck as pc  # noqa: E402

VECTORS = ROOT / "tests" / "vectors" / "json-canonicalization"
PINNED = {
    "input/arrays.json": "e503b6d71d1afa595b1c74b1016445c944cd89f90418066b23de1aeda7d17563",
    "input/french.json": "03676a951cd8753ac62589f72eb2105cc782c33425418cfe1d517c111f6e5d5a",
    "input/structures.json": "d66893805be1784116af50af3110d08766c70a6b4aad93374723f72346e7aaa6",
    "input/unicode.json": "4621864e014d4a805a563f55b9ea20aba4a2d2dc09c7394f625496998c00702c",
    "input/values.json": "c4a041b503d6bc236036ef44db4dac499272f60fc22c40dc3b7a54870ba6f1c3",
    "input/weird.json": "a3a905266bd4a49a969274ea69baa14ee0c4af0ead926d6fa2b7612b4af75387",
    "outhex/arrays.txt": "e306733ca0c4da9595ebde73ec072c295f0f9ef0ea4aafc4d267d4a04988ce51",
    "outhex/french.txt": "f9b3bfd02f4edb3d0a490703153d836db5ef0a2090a9d3357f8c3797e12d4043",
    "outhex/structures.txt": "063ee2bc6fa3f93b2a131841315f5c6bf0ea7488cc128ed50725cabf5592627b",
    "outhex/unicode.txt": "0471fea1ee0464e435a52510d2c187b216961a5e7e2665402ea9cb1cd04109ca",
    "outhex/values.txt": "b8b802e82c7bead71a7841e27fce6458854eb72ffd0eaa51474dacdfbdf3ab64",
    "outhex/weird.txt": "1061953c7129537722f9abd9de321c787120489d09f34ba58065bd77ba9a84b6",
    "output/arrays.json": "099601b171cafed97c333f8878d68e7f8c8f795412adb34b2fdcf0e7c7beac42",
    "output/french.json": "d99d0ebdcb0033cb858cfa830ae46bc0fb3309413b271f1da828c89901a27ed5",
    "output/structures.json": "605f65004ec2db7692522a0852c22f1c989e036d547e88963d1a3143cf3195d5",
    "output/unicode.json": "0d99aad92a125196ff887876643fd3206786a84ddce2cee52ba4ad256d2381d3",
    "output/values.json": "2d5e01a318d0f0879ab568c4be289c8b1f64ef8921a53c6277d5e069978baacb",
    "output/weird.json": "6af595a9aa80110b964b4de3f82a05fa6ae7423005019bacfa2620dddc4e94d1",
}
IN_SCOPE = ("arrays", "french", "unicode", "weird")
REFUSED_BY_DESIGN = ("structures", "values")  # numbers that are not JSON integers
REFUSED_ON_READING = ("values",)  # load_strict refuses them before jcs is reached


def read(rel: str) -> bytes:
    data = (VECTORS / rel).read_bytes()
    if hashlib.sha256(data).hexdigest() != PINNED[rel]:
        raise AssertionError("%s is not the pinned json-canonicalization file" % rel)
    return data


class ReferenceTestData(unittest.TestCase):
    def test_every_file_is_pinned_and_classified(self):
        on_disk = sorted(p.relative_to(VECTORS).as_posix() for p in VECTORS.rglob("*") if p.is_file())
        self.assertEqual(on_disk, sorted(PINNED))
        names = sorted(p.split("/")[1].rsplit(".", 1)[0] for p in PINNED if p.startswith("input/"))
        self.assertEqual(names, sorted(IN_SCOPE + REFUSED_BY_DESIGN))
        for name in names:
            self.assertEqual(bytes.fromhex(read("outhex/%s.txt" % name).decode("ascii")), read("output/%s.json" % name))

    def test_in_scope_vectors_canonicalize_to_the_reference_output(self):
        for name in IN_SCOPE:
            with self.subTest(name=name):
                value = pc.load_strict(read("input/%s.json" % name), allow_float=True)
                self.assertEqual(pc.jcs(value), read("output/%s.json" % name))

    def test_vectors_with_non_integer_numbers_are_refused(self):
        for name in REFUSED_BY_DESIGN:
            with self.subTest(name=name):
                raw = read("input/%s.json" % name)
                if name in REFUSED_ON_READING:
                    with self.assertRaises(pc.ProfileError):
                        pc.load_strict(raw, allow_float=True)
                    continue
                value = pc.load_strict(raw, allow_float=True)
                with self.assertRaises(pc.ProfileError):
                    pc.jcs(value)


class Rfc8785AppendixB(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(pc.jcs(0), b"0")
        self.assertEqual(pc.jcs(-0), b"0")

    def test_the_safe_range_ends_where_appendix_b_note_1_says(self):
        self.assertEqual(pc.jcs(9007199254740991), b"9007199254740991")
        self.assertEqual(pc.jcs(-9007199254740991), b"-9007199254740991")
        for n in (9007199254740992, -9007199254740992, 295147905179352830000):
            with self.subTest(n=n), self.assertRaises(pc.ProfileError):
                pc.jcs(n)


if __name__ == "__main__":
    unittest.main()

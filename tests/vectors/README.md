# Sources of the test vectors

Every file under `tests/vectors/` is third-party test data, read as data only (parsed, never
executed). `NOTICE` gives its license; `docs/primitives.md` says what it tests.

## RFC 8785 reference test data: json-canonicalization

- Source: `https://github.com/cyberphone/json-canonicalization`, the reference implementations by
  Anders Rundgren, an author of RFC 8785; directory `testdata/` at commit
  `dc406ceaf94b5fa554fcabb92c091089c2357e83` (23 August 2021, the last commit that changed it).
  Files fetched on 2026-11-20 from
  `https://raw.githubusercontent.com/cyberphone/json-canonicalization/dc406ceaf94b5fa554fcabb92c091089c2357e83/testdata/<path>`
  into `json-canonicalization/<path>`, unmodified.
- Selection rule: every file of `testdata/input/`, `testdata/output/` and `testdata/outhex/` (six
  vectors, three files each). Left out: `testdata/numgen.go` and `numgen.js` (code), and the
  ES6 number file `es6testfile100m.txt.gz` (100 million lines, hosted as a release asset; it tests
  float serialization, which `jcs` refuses by design).

| File | SHA-256 |
|---|---|
| `input/arrays.json` | `e503b6d71d1afa595b1c74b1016445c944cd89f90418066b23de1aeda7d17563` |
| `input/french.json` | `03676a951cd8753ac62589f72eb2105cc782c33425418cfe1d517c111f6e5d5a` |
| `input/structures.json` | `d66893805be1784116af50af3110d08766c70a6b4aad93374723f72346e7aaa6` |
| `input/unicode.json` | `4621864e014d4a805a563f55b9ea20aba4a2d2dc09c7394f625496998c00702c` |
| `input/values.json` | `c4a041b503d6bc236036ef44db4dac499272f60fc22c40dc3b7a54870ba6f1c3` |
| `input/weird.json` | `a3a905266bd4a49a969274ea69baa14ee0c4af0ead926d6fa2b7612b4af75387` |
| `outhex/arrays.txt` | `e306733ca0c4da9595ebde73ec072c295f0f9ef0ea4aafc4d267d4a04988ce51` |
| `outhex/french.txt` | `f9b3bfd02f4edb3d0a490703153d836db5ef0a2090a9d3357f8c3797e12d4043` |
| `outhex/structures.txt` | `063ee2bc6fa3f93b2a131841315f5c6bf0ea7488cc128ed50725cabf5592627b` |
| `outhex/unicode.txt` | `0471fea1ee0464e435a52510d2c187b216961a5e7e2665402ea9cb1cd04109ca` |
| `outhex/values.txt` | `b8b802e82c7bead71a7841e27fce6458854eb72ffd0eaa51474dacdfbdf3ab64` |
| `outhex/weird.txt` | `1061953c7129537722f9abd9de321c787120489d09f34ba58065bd77ba9a84b6` |
| `output/arrays.json` | `099601b171cafed97c333f8878d68e7f8c8f795412adb34b2fdcf0e7c7beac42` |
| `output/french.json` | `d99d0ebdcb0033cb858cfa830ae46bc0fb3309413b271f1da828c89901a27ed5` |
| `output/structures.json` | `605f65004ec2db7692522a0852c22f1c989e036d547e88963d1a3143cf3195d5` |
| `output/unicode.json` | `0d99aad92a125196ff887876643fd3206786a84ddce2cee52ba4ad256d2381d3` |
| `output/values.json` | `2d5e01a318d0f0879ab568c4be289c8b1f64ef8921a53c6277d5e069978baacb` |
| `output/weird.json` | `6af595a9aa80110b964b4de3f82a05fa6ae7423005019bacfa2620dddc4e94d1` |

## RFC 8785 Appendix B

`tests/test_jcs_vectors.py` also states the rows of Table 1 of RFC 8785 Appendix B whose value is
an integer (zero, the two rows at 2^53, the row near 2^68), copied from the RFC as published at
`https://www.rfc-editor.org/rfc/rfc8785.txt` (SHA-256
`63d52294eb0e3f0014174288186d388b4ddbf2c67d1ce8af1d9726eb0c3ab240` when retrieved on
2026-11-20). The RFC itself is not committed.

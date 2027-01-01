# Primitives written here

The project takes its primitives from mature libraries. A primitive written here instead is a narrow
exception, justified in writing and tested with the public vectors of the primitive and with
negative cases. This repository writes one: a partial RFC 8785 canonicalizer. Its vectors and their source are in `tests/vectors/README.md`; their license is in
`NOTICE`.

## `jcs` in `tools/profilecheck.py`

- Why it is written here: the tools use the Python standard library only (`requirements-dev.txt`
  adds test dependencies, never tool dependencies), so that anyone can recompute a policy pack's
  digest from a checkout without installing anything. The `rfc8785` library, which other parts of the
  project use, would be the first dependency of the tools. The packs need much less than all of
  RFC 8785, and the part that is hard to get right, the serialization of floating-point numbers,
  is exactly the part they do not need.
- Scope: objects, arrays, strings, booleans, null and integers with |n| <= 2^53 - 1, which is
  what a policy pack holds. Members are sorted by their UTF-16 code units; strings are written as
  RFC 8785 section 3.2.2.2 asks (JSON's short escapes and `\u00xx` for the other control
  characters, everything else as is, in UTF-8). A float, or an integer outside the safe range, is
  refused with `ProfileError`, never serialized. The input comes from `load_strict`, which refuses
  what section 6 of canonicalization-and-hashing.md refuses: a byte-order mark, invalid UTF-8,
  nesting deeper than 64 levels, duplicate names, a lone surrogate or a noncharacter, an integer
  outside the safe range, a non-finite number or one with more precision than binary64 holds, and
  (unless asked) floats.
- Tests: `tests/test_jcs_vectors.py` runs the six vectors of the RFC author's reference test data
  (json-canonicalization). Four are in scope (arrays, French and other non-ASCII keys, unnormalized
  Unicode, the "weird" keys with control characters, U+0080, an emoji and the `</script>` string)
  and give the reference output byte for byte. Two (`structures`, `values`) hold numbers that are
  not JSON integers and are refused, as the scope says: `structures` by `jcs`, `values` by
  `load_strict` already (1E30 and an over-precise float). It also checks the integer rows of RFC 8785
  Appendix B: zero serializes as `0`, and the values at 2^53 and beyond are refused.
  `tests/test_profiles.py` keeps its own cases (key order with astral characters, floats and large
  integers refused).
- Left out: the ES6 number file of the reference data (float serialization only) and the
  non-integer rows of Appendix B, both outside the scope.

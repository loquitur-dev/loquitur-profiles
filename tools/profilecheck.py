"""Checks for the profile releases of this repository.

Standard library only, and git for `--base`; the examples, the input schemas and the rule vectors are validated with
`jsonschema` when `--protocol` points at a checkout of the 0.1.1 protocol (the tag `v0.1.1` of `loquitur-protocol`).
Every function fails closed: a file that cannot be read, decoded or parsed is an error string, never an exception and
never a pass.

    python tools/profilecheck.py --protocol PATH_TO_PROTOCOL_CHECKOUT
    python tools/profilecheck.py --no-examples
    python tools/profilecheck.py --no-examples --base COMMIT   # and the releases of COMMIT are unchanged
    python tools/profilecheck.py --print-input-schema profiles/property/1.0.0-preview.2/policy-pack.json

The functions return lists of error strings; an empty list means the check passed. The tool checks the shape and the
meaning of the packs (`docs/design/01-profile-format.md`, format `loquitur.policy_pack.v2`); it does not evaluate the
rules of a pack and it is not an evaluator.
"""

from __future__ import annotations

import argparse
import datetime
import decimal
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ASSET_TYPES = ("fund_nav", "property")
WORKFLOWS = {
    "fund_nav": ("fund_nav_initial", "fund_nav_update"),
    "property": ("property_pre_listing", "property_review"),
}
PACK_FORMAT = "loquitur.policy_pack.v2"
VOCABULARY = "loquitur.reason_codes.v1"
CATALOG_VERSION = "2.0.0"
PREVIEW_PREFIX = "Released as a reference preview while the protocol is in preview Alpha."
PARAMETERS_NOTICE = (
    "Every number in this pack states its basis. A number marked example_without_source is an "
    "example parameter: it is not an industry standard and not advice."
)
# The publication statements of release.json and index.json, which are not hashed: the first while the repository
# is kept locally, the second once it is public. Any other statement is refused.
PUBLICATION_VALUES = (
    "Not published: kept in a local repository.",
    "Published at https://github.com/loquitur-dev/loquitur-profiles",
)
# The reason codes a pack may cite: policy codes only, none of severity fail.
ALLOWED_CODES = frozenset(
    {
        "REQUIRED_CLAIMS_PRESENT",
        "REQUIRED_EVIDENCE_PRESENT",
        "FRESHNESS_OK",
        "FRESHNESS_WARNING",
        "MARK_STALE",
        "MARK_ASOF_UNPARSEABLE",
        "MATERIAL_CHANGE_DETECTED",
        "POLICY_BUNDLE_EXTRA_FILES",
        "MISSING_REQUIRED_INPUTS",
        "MISSING_MARK_FIELDS",
        "UNSUPPORTED_KEY_CLAIM",
        "CONFLICTING_EVIDENCE_DETECTED",
        "METHOD_BINDING_MISSING",
        "NEEDS_REVIEW",
    }
)
# The closed set of rule kinds, each with the outcomes it may cite and the data members of its kind.
RULE_OUTCOMES = {
    "required_claims": {"ok", "missing", "mark_field_missing"},
    "date_coherence": {"violated"},
    "required_evidence": {"ok", "missing"},
    "support_level": {"below_located"},
    "method_binding": {"unbound"},
    "source_conflicts": {"conflict"},
    "reconciliation": {"mismatch"},
    "freshness": {
        "ok",
        "warning_band",
        "stale",
        "stale_required_class",
        "asof_unparseable",
        "asof_unparseable_required_class",
    },
    "inventory": {"unclassified"},
    "lineage": {"restated", "broken", "not_evaluable"},
    "material_change": {"material", "not_evaluable"},
    "part_of_whole": {"violated"},
    "ratio_consistency": {"mismatch", "undetermined", "currency_mismatch"},
    "conditional_exclusion": {"present_when_excluded"},
    "claim_conflict": {"conflict"},
}
RULE_KINDS = frozenset(RULE_OUTCOMES)
RULE_DATA = {
    "date_coherence": {"date_claims"},
    "lineage": {"gap_parameter"},
    "part_of_whole": {"constraints"},
    "ratio_consistency": {"declared", "scale", "select_by", "cases", "same_currency", "applies_when"},
    "conditional_exclusion": {"condition", "excluded_claims", "excluded_classes"},
    "claim_conflict": {"combinations"},
}
VALUE_TYPES = frozenset({"string", "date", "currency", "decimal", "integer_string", "enum"})
VALUE_TYPE_FORMS = {
    "string": {"length": "limits.text_length", "not_only_whitespace": True},
    "date": {"pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$", "calendar_date": True},
    "currency": {"pattern": "^[A-Z]{3}$"},
    "decimal": {
        "pattern": "^-?[0-9]{1,18}(\\.[0-9]{1,12})?$",
        "pattern_nonnegative": "^[0-9]{1,18}(\\.[0-9]{1,12})?$",
        "leading_zeros": "accepted",
    },
    "integer_string": {"pattern": "^(0|[1-9][0-9]{0,8})$", "leading_zeros": "refused", "range": "claim"},
    "enum": {"member_of": "values"},
}
MOVE_MEASURES = ("bps_of_predecessor", "difference")
DATE_OPS = {
    "not_after_clock": set(),
    "equals_claim": {"claim"},
    "not_after_claim": {"claim"},
    "not_before_claim": {"claim"},
    "within_days_before_claim": {"claim", "parameter"},
}
INVENTORY_EXEMPT = (
    "policy/policy-pack.json",
    "coverage_summary.json",
    "change_summary.json",
    "lineage_summary.json",
    "verification_summary.json",
    "canonical_input.json",
    "p1.json",
    "p1.sha256",
    "subject_ref_opening.json",
)
PACK_MEMBERS = frozenset(
    {
        "schema_version",
        "profile_id",
        "policy_id",
        "version",
        "asset_type",
        "workflows",
        "preview_notice",
        "parameters_notice",
        "reason_code_vocabulary_version",
        "reason_code_catalog_version",
        "evidence_model_sha256",
        "input_contract",
        "sources",
        "parameters",
        "parameter_sets",
        "verdict_horizon",
        "claims",
        "support_levels",
        "required_support_level",
        "document_classes",
        "inventory_exempt",
        "value_types",
        "input_refusal",
        "roles",
        "reconciliation",
        "predecessor_workflows",
        "class_precedence",
        "freshness_rules",
        "agreement",
        "material_change",
        "method_bound_by",
        "identity_claim",
        "mark_claim",
        "rules",
        "summaries",
    }
)
CONTRACT_MEMBERS = frozenset(
    {
        "input_schema_version",
        "input_schema_sha256",
        "subject_schemes",
        "members",
        "predecessor_members",
        "support_entry_members",
        "number_format",
        "snapshot_seq",
        "limits",
        "cadastral_jurisdictions",
    }
)
INPUT_MEMBERS = [
    "schema_version",
    "workflow",
    "evaluation_clock",
    "parameter_set",
    "subject",
    "claims",
    "documents",
    "predecessor",
]
LIMIT_NAMES = (
    "documents",
    "support_entries",
    "predecessor_claims",
    "text_length",
    "as_of_length",
    "document_name_length",
    "subject_id_length",
)
# Release versions: MAJOR.MINOR.PATCH, or MAJOR.MINOR.PATCH-preview.N; MAJOR at least 1 and N at least 1 are checked
# by the callers. No other label is indexed (01-profile-format.md section 3).
SEMVER = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-preview\.(0|[1-9][0-9]*))?$")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
SET_ID = re.compile(r"^[a-z][a-z0-9_]{0,47}$")
PARAMETER_NAME = re.compile(r"^[a-z][a-z0-9_]{0,63}_(days|bps|points)$")
SOURCE_ID = re.compile(r"^[a-z0-9][a-z0-9_]{0,63}$")
CLAIM_ID = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
JURISDICTION = re.compile(r"^([A-Z]{2}|[A-Z]{2}-[A-Z0-9]{1,3}|EU|global)$")
CADASTRAL_JURISDICTION = re.compile(r"^[A-Z]{2}(-[A-Z0-9]{1,3})?$")
UNITS = ("days", "bps", "points")
FORBIDDEN_PARAMETER_PARTS = ("max_", "min_", "limit", "cap", "threshold_value")
SOURCE_NATURES = ("regulation", "authority_guidance", "standard", "industry_practice")
MAX_PARAMETER_VALUE = 100000
STATUS_OF = {"info": "pass", "warn": "warning", "review": "review", "fail": "fail"}
SEVERITY_ORDER = ("info", "warn", "review", "fail")
RELEASE_FILES = ("evidence-model.md", "policy-pack.json", "input.schema.json", "release.json", "MIGRATION.md")
# Input strictness rule 6 bounds nesting at 64 levels (canonicalization-and-hashing.md §6). The bound is
# checked before parsing, so no recursion limit or stack size of the host decides the outcome.
MAX_DEPTH = 64


class ProfileError(Exception):
    """A document that cannot be accepted."""


def version_key(version: str):
    """The precedence of Semantic Versioning 2.0.0 for the two forms of release version: a preview precedes the bare
    version, and preview numbers compare as integers."""
    m = SEMVER.match(version)
    if not m:
        raise ProfileError("not a release version: %r" % version)
    preview = m.group(4)
    return (
        int(m.group(1)),
        int(m.group(2)),
        int(m.group(3)),
        0 if preview is not None else 1,
        int(preview) if preview is not None else 0,
    )


def version_errors(version) -> list[str]:
    m = SEMVER.match(version) if isinstance(version, str) else None
    if not m or int(m.group(1)) < 1 or (m.group(4) is not None and int(m.group(4)) < 1):
        return ["version is not MAJOR.MINOR.PATCH or MAJOR.MINOR.PATCH-preview.N with MAJOR and N at least 1"]
    return []


def major_of(version: str) -> int:
    return int(version.split(".", 1)[0])


# ---------------------------------------------------------------- loading and hashing


def nesting_depth(text: str) -> int:
    """Return the nesting depth of a JSON text, in one pass and without recursion.

    A scalar has depth 0, an empty array or object depth 1, and a non-empty one depth one more than its deepest
    member. Brackets inside strings do not count. Nothing else is checked: a malformed text gets the depth its
    brackets give, and the parser refuses it afterwards.
    """
    depth = deepest = 0
    in_string = escaped = False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch in "[{":
            depth += 1
            deepest = max(deepest, depth)
        elif ch in "]}":
            depth -= 1
    return deepest


SAFE_INTEGER = 2**53 - 1


def _is_noncharacter(cp: int) -> bool:
    """The 66 noncharacters: U+FDD0 to U+FDEF, and the last two code points of every plane."""
    return 0xFDD0 <= cp <= 0xFDEF or (cp & 0xFFFE) == 0xFFFE


def _string_error(s: str) -> str | None:
    for ch in s:
        cp = ord(ch)
        if 0xD800 <= cp <= 0xDFFF:
            return "unpaired surrogate U+%04X" % cp
        if _is_noncharacter(cp):
            return "noncharacter U+%04X" % cp
    return None


def _value_errors(value) -> str | None:
    """Rules 2, 4 and 9 of canonicalization-and-hashing.md §6 on a parsed value, without recursion: integers
    within 2^53 - 1, strings and member names of Unicode scalar values and no noncharacter."""
    stack = [value]
    while stack:
        v = stack.pop()
        if isinstance(v, bool) or v is None or isinstance(v, float):
            continue
        if isinstance(v, int):
            if abs(v) > SAFE_INTEGER:
                return "integer outside the safe range"
        elif isinstance(v, str):
            err = _string_error(v)
            if err:
                return err
        elif isinstance(v, list):
            stack.extend(v)
        elif isinstance(v, dict):
            for k, x in v.items():
                err = _string_error(k)
                if err:
                    return err + " in a member name"
                stack.append(x)
    return None


def _float_value(s: str) -> float:
    """A number with a fraction or an exponent, under rules 2 and 3 and the no-excess-precision rule: finite, an
    integral value within the safe range, and a spelling whose decimal value equals that of the shortest
    serialization of its nearest binary64 value (the value RFC 8785 writes; `repr` gives the same digits)."""
    f = float(s)
    if f != f or f in (float("inf"), float("-inf")):
        raise ProfileError("non-finite number %s" % s)
    if f.is_integer() and abs(f) > SAFE_INTEGER:
        raise ProfileError("integer outside the safe range: %s" % s)
    if decimal.Decimal(s) != decimal.Decimal(repr(f)):
        raise ProfileError("number %s carries more precision than binary64 holds" % s)
    return f


def load_strict(raw: bytes, *, allow_float: bool = False):
    """Parse strict JSON under the input strictness of canonicalization-and-hashing.md §6: UTF-8 without BOM,
    nesting depth at most MAX_DEPTH, no duplicate member names, integers within the safe range, finite numbers
    with no excess precision, Unicode scalar values and no noncharacter, and no float unless allowed. Anything
    else raises ProfileError."""
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ProfileError("byte order mark")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ProfileError("not UTF-8: %s" % e) from None
    depth = nesting_depth(text)
    if depth > MAX_DEPTH:
        raise ProfileError("nesting depth %d is above %d" % (depth, MAX_DEPTH))

    def pairs(items):
        seen = {}
        for k, v in items:
            if k in seen:
                raise ProfileError("duplicate member name %r" % k)
            seen[k] = v
        return seen

    def bad_constant(name):
        raise ProfileError("non-finite number %s" % name)

    def bad_float(s):
        if allow_float:
            return _float_value(s)
        raise ProfileError("floating-point number %s" % s)

    try:
        value = json.loads(text, object_pairs_hook=pairs, parse_constant=bad_constant, parse_float=bad_float)
    except ProfileError:
        raise
    except ValueError as e:
        raise ProfileError("not JSON: %s" % e) from None
    err = _value_errors(value)
    if err:
        raise ProfileError(err)
    return value


def _read(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as e:
        raise ProfileError("cannot read %s: %s" % (path.name, e)) from None


def load_file(path: Path, *, allow_float: bool = False):
    return load_strict(_read(path), allow_float=allow_float)


def jcs(value) -> bytes:
    """RFC 8785 canonical bytes for the JSON types a pack holds: objects, arrays, strings, integers, booleans and
    null. A float or an integer outside the safe range is refused."""

    def enc(v, out):
        if v is None:
            out.append("null")
        elif v is True:
            out.append("true")
        elif v is False:
            out.append("false")
        elif isinstance(v, int):
            if abs(v) > 2**53 - 1:
                raise ProfileError("integer outside the safe range")
            out.append(str(v))
        elif isinstance(v, str):
            out.append(json.dumps(v, ensure_ascii=False))
        elif isinstance(v, list):
            out.append("[")
            for i, x in enumerate(v):
                if i:
                    out.append(",")
                enc(x, out)
            out.append("]")
        elif isinstance(v, dict):
            out.append("{")
            for i, k in enumerate(sorted(v, key=lambda s: s.encode("utf-16-be"))):
                if i:
                    out.append(",")
                out.append(json.dumps(k, ensure_ascii=False))
                out.append(":")
                enc(v[k], out)
            out.append("}")
        else:
            raise ProfileError("a %s cannot be canonicalized" % type(v).__name__)

    out: list[str] = []
    enc(value, out)
    return "".join(out).encode("utf-8")


def sha(raw: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def model_bytes_errors(raw: bytes) -> list[str]:
    errors = []
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append("evidence model has a byte order mark")
    if b"\r" in raw:
        errors.append("evidence model has a carriage return")
    if not raw.endswith(b"\n"):
        errors.append("evidence model has no final newline")
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        errors.append("evidence model is not UTF-8")
    return errors


# ---------------------------------------------------------------- the pack


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _str_list(v, *, nonempty=False, distinct=True) -> bool:
    return (
        isinstance(v, list)
        and all(isinstance(x, str) for x in v)
        and (not nonempty or bool(v))
        and (not distinct or len(set(v)) == len(v))
    )


def _calendar_date(s) -> bool:
    try:
        return (
            isinstance(s, str)
            and bool(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", s))
            and datetime.date.fromisoformat(s) is not None
        )
    except ValueError:
        return False


def _instant(s) -> bool:
    try:
        return (
            isinstance(s, str)
            and bool(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", s))
            and datetime.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ") is not None
        )
    except ValueError:
        return False


# Where an integer may stand outside the parameter sets (01-profile-format.md section 9.1, rule 7).
def _integer_places(pack: dict) -> list[str]:
    """The paths of every integer of the pack that is not in a place the format admits."""
    bad: list[str] = []
    stack = [(pack, "$")]
    while stack:
        v, path = stack.pop()
        if isinstance(v, dict):
            for k, x in v.items():
                stack.append((x, "%s.%s" % (path, k)))
        elif isinstance(v, list):
            for i, x in enumerate(v):
                stack.append((x, "%s[%d]" % (path, i)))
        elif _is_int(v):
            if (
                re.fullmatch(r"\$\.parameter_sets\[\d+\]\.values\.[a-z0-9_]+(\.by_key\.[a-z0-9_]+)?\.value", path)
                or re.fullmatch(r"\$\.claims\[\d+\]\.range\[[01]\]", path)
                or re.fullmatch(r"\$\.input_contract\.limits\.[a-z_]+", path)
                or re.fullmatch(r"\$\.rules\[\d+\]\.scale", path)
                or path == "$.summaries.change_summary.mark_delta_pct_decimals"
            ):
                continue
            bad.append(path)
    return sorted(bad)


def _condition_errors(cond, enum_values: dict, where: str, *, single_in=False) -> list[str]:
    """One condition of 01-profile-format.md section 11.2: {claim, in} or {claim, not_in} on an enum claim."""
    if not isinstance(cond, dict) or "claim" not in cond:
        return ["%s: a condition is malformed" % where]
    lists = [k for k in ("in", "not_in") if k in cond]
    if set(cond) != {"claim", *lists} or len(lists) != 1 or (single_in and lists != ["in"]):
        return ["%s: a condition has exactly a claim and one of in or not_in" % where]
    if cond["claim"] not in enum_values:
        return ["%s: a condition names a claim that is not an enum" % where]
    values = cond[lists[0]]
    if not (_str_list(values, nonempty=True) and set(values) <= set(enum_values[cond["claim"]])):
        return ["%s: a condition lists values outside the claim's values" % where]
    return []


def _required_when_errors(dependent: str, rw, enum_values: dict, claim_conditions: dict, where: str) -> list[str]:
    if not (isinstance(rw, list) and rw):
        return ["%s: required_when is not a list of conditions" % where]
    e: list[str] = []
    for cond in rw:
        e += _condition_errors(cond, enum_values, where)
    if e:
        return e
    for cond in rw:
        x = cond["claim"]
        if x == dependent:
            e.append("%s: required_when names its own claim" % where)
        for inherited in claim_conditions.get(x) or []:
            if inherited not in rw:
                e.append("%s: required_when lacks a condition of %s, which it reads" % (where, x))
    return e


def _operand_errors(op, types: dict, where: str) -> list[str]:
    if not (isinstance(op, dict) and set(op) == {"claim", "precision"}):
        return ["%s: an operand is not {claim, precision}" % where]
    if types.get(op["claim"]) not in ("decimal", "integer_string"):
        return ["%s: an operand names no numeric claim" % where]
    if op["precision"] not in ("as_written", "exact"):
        return ["%s: an operand has an unknown precision" % where]
    return []


def _parameter_errors(pack: dict, enum_values: dict) -> list[str]:
    e: list[str] = []
    params = pack["parameters"]
    for name, p in params.items():
        if not PARAMETER_NAME.match(name):
            e.append("parameter %s: the name is not of the grammar <object>_<quantity>_<unit>" % name)
            continue
        if not (isinstance(p, dict) and set(p) == {"unit", "keyed_by", "meaning"}):
            e.append("parameter %s is not {unit, keyed_by, meaning}" % name)
            continue
        if p["unit"] not in UNITS or not name.endswith("_" + p["unit"]):
            e.append("parameter %s: the unit is unknown or does not agree with the suffix" % name)
        if p["keyed_by"] is not None and p["keyed_by"] not in enum_values:
            e.append("parameter %s: keyed_by is not an enum claim" % name)
        if not (isinstance(p["meaning"], str) and p["meaning"].strip()):
            e.append("parameter %s has no meaning" % name)
        if any(part in name for part in FORBIDDEN_PARAMETER_PARTS):
            e.append("parameter %s: the name reads as a limit on a value" % name)
    sources = pack["sources"]
    source_ids: list[str] = []
    confirmed: dict[str, bool] = {}
    for s in sources:
        keys = {"id", "title", "locator", "url", "nature", "jurisdiction", "consulted", "confirmed"}
        if not (isinstance(s, dict) and set(s) == keys):
            e.append("a source is malformed")
            continue
        if not (isinstance(s["id"], str) and SOURCE_ID.match(s["id"])):
            e.append("a source id is not of the grammar")
            continue
        source_ids.append(s["id"])
        confirmed[s["id"]] = s["confirmed"] is True
        if not all(isinstance(s[k], str) and s[k].strip() for k in ("title", "locator")):
            e.append("source %s has no title or locator" % s["id"])
        if not (isinstance(s["url"], str) and re.fullmatch(r"https://[^\s]+", s["url"])):
            e.append("source %s: the url is not https" % s["id"])
        if s["nature"] not in SOURCE_NATURES:
            e.append("source %s: unknown nature" % s["id"])
        if not (isinstance(s["jurisdiction"], str) and JURISDICTION.match(s["jurisdiction"])):
            e.append("source %s: unknown jurisdiction" % s["id"])
        if not _calendar_date(s["consulted"]):
            e.append("source %s: consulted is not a date" % s["id"])
        if not isinstance(s["confirmed"], bool):
            e.append("source %s: confirmed is not a boolean" % s["id"])
    if len(set(source_ids)) != len(source_ids):
        e.append("two sources share an id")
    cited: set[str] = set()
    set_ids: list[str] = []
    for ps in pack["parameter_sets"]:
        if not (isinstance(ps, dict) and set(ps) == {"id", "title", "values"} and isinstance(ps["id"], str)):
            e.append("a parameter set is malformed")
            continue
        sid = ps["id"]
        set_ids.append(sid)
        if not SET_ID.match(sid):
            e.append("parameter set %r: the id is not of the grammar" % sid)
        if not (isinstance(ps["title"], str) and ps["title"].strip()):
            e.append("parameter set %s has no title" % sid)
        values = ps["values"]
        if not (isinstance(values, dict) and set(values) == set(params)):
            e.append("parameter set %s does not give exactly the parameters of the pack" % sid)
            continue
        kinds: list[str] = []
        derived: dict[str, list[str]] = {}
        for name, entry in values.items():
            p = params[name]
            if not isinstance(p, dict):
                continue
            if p.get("keyed_by") is None:
                leaves = {"": entry}
            elif (
                isinstance(entry, dict)
                and set(entry) == {"by_key"}
                and isinstance(entry["by_key"], dict)
                and set(entry["by_key"]) == set(enum_values.get(p["keyed_by"], ()))
            ):
                leaves = entry["by_key"]
            else:
                e.append("parameter set %s: %s is not keyed by every value of %s" % (sid, name, p.get("keyed_by")))
                continue
            for key, leaf in leaves.items():
                at = "parameter set %s: %s%s" % (sid, name, " [%s]" % key if key else "")
                if not (isinstance(leaf, dict) and set(leaf) == {"value", "basis"}):
                    e.append("%s is not {value, basis}" % at)
                    continue
                if not (_is_int(leaf["value"]) and 0 <= leaf["value"] <= MAX_PARAMETER_VALUE):
                    e.append("%s: the value is not an integer from 0 to %d" % (at, MAX_PARAMETER_VALUE))
                b = leaf["basis"]
                kind = b.get("kind") if isinstance(b, dict) else None
                kinds.append(kind)
                allowed = {
                    "sourced": [{"kind", "sources"}],
                    "derived": [{"kind", "sources", "rule"}, {"kind", "from_parameters", "rule"}],
                    "analogy": [{"kind", "sources", "note"}],
                    "example_without_source": [{"kind"}],
                }
                if kind not in allowed or set(b) not in allowed[kind]:
                    e.append("%s: the basis is malformed" % at)
                    continue
                if "sources" in b:
                    if not (_str_list(b["sources"], nonempty=True) and set(b["sources"]) <= set(source_ids)):
                        e.append("%s: the basis cites an unknown source" % at)
                    else:
                        cited |= set(b["sources"])
                        if kind == "sourced" and not any(confirmed.get(x) for x in b["sources"]):
                            e.append("%s: a sourced number needs a source read in the primary text" % at)
                for text in ("rule", "note"):
                    if text in b and not (isinstance(b[text], str) and b[text].strip()):
                        e.append("%s: the basis has an empty %s" % (at, text))
                if "from_parameters" in b:
                    fp = b["from_parameters"]
                    if not (_str_list(fp, nonempty=True) and set(fp) <= set(params) and name not in fp):
                        e.append("%s: from_parameters names itself or an unknown parameter" % at)
                    else:
                        derived[name] = fp
        # no cycle among the derivations of a set
        for start in derived:
            seen, pending = set(), list(derived[start])
            while pending:
                x = pending.pop()
                if x == start:
                    e.append("parameter set %s: the derivation of %s is a cycle" % (sid, start))
                    break
                if x not in seen:
                    seen.add(x)
                    pending.extend(derived.get(x, []))
        if kinds and all(k == "example_without_source" for k in kinds) and "example" not in ps["title"].lower():
            e.append("parameter set %s holds only examples and its title does not say so" % sid)
    if not set_ids:
        e.append("the pack has no parameter set")
    if len(set(set_ids)) != len(set_ids):
        e.append("two parameter sets share an id")
    if set(source_ids) - cited:
        e.append("a source is cited by no number: %s" % sorted(set(source_ids) - cited))
    vh = pack["verdict_horizon"]
    if not (
        isinstance(vh, dict)
        and set(vh) == {"parameter"}
        and isinstance(params.get(vh["parameter"]), dict)
        and params[vh["parameter"]].get("unit") == "days"
    ):
        e.append("verdict_horizon does not name a parameter of unit days")
    return e


def _days_parameter(pack: dict, name) -> bool:
    p = pack["parameters"].get(name) if isinstance(name, str) else None
    return isinstance(p, dict) and p.get("unit") == "days"


def _set_values(pack: dict, name: str) -> list[tuple[str, str, int]]:
    """(set id, key, value) of a parameter in every set, for the checks that compare two parameters."""
    out = []
    for ps in pack["parameter_sets"]:
        entry = ps.get("values", {}).get(name) if isinstance(ps, dict) and isinstance(ps.get("values"), dict) else None
        if isinstance(entry, dict) and "by_key" in entry and isinstance(entry["by_key"], dict):
            out += [(ps["id"], k, v.get("value")) for k, v in entry["by_key"].items() if isinstance(v, dict)]
        elif isinstance(entry, dict):
            out.append((ps.get("id"), "", entry.get("value")))
    return out


def _class_errors(pack: dict, classes_ids, claim_types, enum_values, claim_conditions, workflows) -> list[str]:
    e: list[str] = []
    for c in pack["document_classes"]:
        if not isinstance(c, dict):
            continue
        cid = c.get("id")
        keys = {"id", "required_in", "recommended_in", "date_rules", "freshness"}
        if not (set(c) == keys or set(c) == keys | {"required_when"}):
            e.append("class %s has other members than the defined ones" % cid)
            continue
        for k in ("required_in", "recommended_in"):
            if not (_str_list(c[k]) and all(w in workflows for w in c[k])):
                e.append("class %s: %s names an unknown workflow" % (cid, k))
        if "required_when" in c:
            e += _required_when_errors(cid, c["required_when"], enum_values, claim_conditions, "class %s" % cid)
            if not c["required_in"]:
                e.append("class %s has required_when but is required in no workflow" % cid)
        elif (
            isinstance(c["required_in"], list)
            and isinstance(c["recommended_in"], list)
            and set(c["required_in"]) & set(c["recommended_in"])
        ):
            e.append("class %s is both required and recommended in a workflow" % cid)
        rules = c["date_rules"]
        if not isinstance(rules, list):
            e.append("class %s: date_rules is not a list" % cid)
        else:
            for r in rules:
                op = r.get("op") if isinstance(r, dict) else None
                if op not in DATE_OPS:
                    e.append("class %s has an unknown date rule" % cid)
                    continue
                extra = set(r) - {"op"} - DATE_OPS[op]
                if extra - {"workflows"} or not DATE_OPS[op] <= set(r):
                    e.append("class %s: a date rule %s has the wrong members" % (cid, op))
                    continue
                if "workflows" in r and not (
                    _str_list(r["workflows"], nonempty=True) and set(r["workflows"]) <= set(workflows)
                ):
                    e.append("class %s: a date rule names an unknown workflow" % cid)
                if "claim" in r and claim_types.get(r["claim"]) != "date":
                    e.append("class %s: a date rule names a claim that is not a date" % cid)
                if "parameter" in r and not _days_parameter(pack, r["parameter"]):
                    e.append("class %s: a date rule names a parameter that is not in days" % cid)
        fr = c["freshness"]
        if fr is None:
            continue
        if not (
            isinstance(fr, dict)
            and set(fr) == {"fresh", "stale"}
            and _days_parameter(pack, fr["fresh"])
            and _days_parameter(pack, fr["stale"])
        ):
            e.append("class %s: freshness does not name two parameters in days" % cid)
            continue
        if pack["parameters"][fr["fresh"]].get("keyed_by") != pack["parameters"][fr["stale"]].get("keyed_by"):
            e.append("class %s: the fresh and stale parameters are keyed differently" % cid)
            continue
        stale = {(s, k): v for s, k, v in _set_values(pack, fr["stale"])}
        for s, k, v in _set_values(pack, fr["fresh"]):
            if not (_is_int(v) and _is_int(stale.get((s, k))) and v < stale[(s, k)]):
                e.append("class %s: band %s %s is malformed (fresh not below stale)" % (cid, s, k))
    return e


def _material_change_errors(pack: dict, claim_types: dict, claim_ids: list) -> list[str]:
    e: list[str] = []
    mc = pack["material_change"]
    if not (isinstance(mc, dict) and set(mc) == {"moves", "structural"}):
        return ["material_change needs moves and structural lists"]
    moves, structural = mc["moves"], mc["structural"]
    if not isinstance(moves, list) or not isinstance(structural, list):
        return ["material_change needs moves and structural lists"]
    for i, mv in enumerate(moves):
        if not (isinstance(mv, dict) and set(mv) == {"claim", "parameter", "measure"}):
            e.append("material change move %d is malformed" % i)
            continue
        if claim_types.get(mv["claim"]) not in ("decimal", "integer_string"):
            e.append("material change move %d names no numeric claim" % i)
        p = pack["parameters"].get(mv["parameter"]) if isinstance(mv["parameter"], str) else None
        if not isinstance(p, dict):
            e.append("material change move %d names an unknown parameter" % i)
            continue
        if mv["measure"] not in MOVE_MEASURES:
            e.append("material change move %d has an unknown measure" % i)
        elif mv["measure"] == "bps_of_predecessor" and p.get("unit") != "bps":
            e.append("material change move %d: a move of the predecessor value is in bps" % i)
        elif mv["measure"] == "difference" and not (
            p.get("unit") == "points"
            and claim_types.get(mv["claim"]) == "integer_string"
            and mv["claim"].endswith("_bps")
        ):
            e.append("material change move %d: a difference is in points, of a claim in bps" % i)
    if not (_str_list(structural) and all(x in claim_ids for x in structural)):
        e.append("material_change structural names an unknown claim")
    return e


def _rule_data_errors(pack: dict, r: dict, claim_types, enum_values, claim_conditions, classes_ids) -> list[str]:
    kind, rid = r["kind"], r["id"]
    e: list[str] = []
    if kind == "date_coherence":
        if not (
            _str_list(r["date_claims"], nonempty=True) and all(claim_types.get(x) == "date" for x in r["date_claims"])
        ):
            e.append("rule %s: date_claims is not a list of date claims" % rid)
    elif kind == "lineage":
        if not _days_parameter(pack, r["gap_parameter"]):
            e.append("rule %s: gap_parameter is not a parameter in days" % rid)
    elif kind == "part_of_whole":
        cs = r["constraints"]
        if not (isinstance(cs, list) and cs):
            e.append("rule %s: constraints is not a list" % rid)
        else:
            for c in cs:
                if not (isinstance(c, dict) and set(c) == {"part", "whole"}):
                    e.append("rule %s: a constraint is not {part, whole}" % rid)
                    continue
                e += _operand_errors(c["part"], claim_types, "rule %s" % rid)
                e += _operand_errors(c["whole"], claim_types, "rule %s" % rid)
    elif kind == "ratio_consistency":
        e += _operand_errors(r["declared"], claim_types, "rule %s" % rid)
        if not (_is_int(r["scale"]) and r["scale"] == 10000):
            e.append("rule %s: the scale of a ratio is 10000" % rid)
        sel, cases = r["select_by"], r["cases"]
        want = {"all"} if sel is None else set(enum_values.get(sel, ()))
        if sel is not None and sel not in enum_values:
            e.append("rule %s: select_by is not an enum claim" % rid)
        if not (isinstance(cases, dict) and set(cases) == want and want):
            e.append("rule %s: cases do not have exactly one case per value of select_by" % rid)
        else:
            for case in cases.values():
                if case is None:
                    continue
                if not (isinstance(case, dict) and set(case) == {"numerator", "denominator"}):
                    e.append("rule %s: a case is not {numerator, denominator}" % rid)
                    continue
                e += _operand_errors(case["numerator"], claim_types, "rule %s" % rid)
                e += _operand_errors(case["denominator"], claim_types, "rule %s" % rid)
        sc = r["same_currency"]
        if not (_str_list(sc) and all(claim_types.get(x) == "currency" for x in sc) and len(sc) != 1):
            e.append("rule %s: same_currency is not a list of currency claims" % rid)
        aw = r["applies_when"]
        if aw is not None:
            if not (isinstance(aw, list) and aw):
                e.append("rule %s: applies_when is not null or a list of conditions" % rid)
            else:
                for cond in aw:
                    e += _condition_errors(cond, enum_values, "rule %s" % rid)
        outcomes = set(r["cites"]) if isinstance(r.get("cites"), dict) else set()
        want_out = {"mismatch", "undetermined"} | ({"currency_mismatch"} if sc else set())
        if outcomes != want_out:
            e.append(
                "rule %s: a ratio cites mismatch and undetermined, and currency_mismatch exactly when it "
                "compares currencies" % rid
            )
    elif kind == "conditional_exclusion":
        cond = r["condition"]
        e += _condition_errors(cond, enum_values, "rule %s" % rid, single_in=True)
        ec, ek = r["excluded_claims"], r["excluded_classes"]
        if not (
            _str_list(ec)
            and all(x in claim_types for x in ec)
            and _str_list(ek)
            and all(x in classes_ids for x in ek)
            and (ec or ek)
        ):
            e.append("rule %s: the excluded claims or classes are unknown" % rid)
        elif isinstance(cond, dict):
            classes = {c["id"]: c for c in pack["document_classes"] if isinstance(c, dict)}
            for x in ec:
                if cond not in (claim_conditions.get(x) or []):
                    e.append("rule %s: the excluded claim %s is not required only under the condition" % (rid, x))
            for x in ek:
                if cond not in (classes.get(x, {}).get("required_when") or []):
                    e.append("rule %s: the excluded class %s is not required only under the condition" % (rid, x))
    elif kind == "claim_conflict":
        combos = r["combinations"]
        if not (isinstance(combos, list) and combos):
            e.append("rule %s: combinations is not a list" % rid)
        else:
            for combo in combos:
                if not (isinstance(combo, list) and len(combo) >= 2):
                    e.append("rule %s: a combination has fewer than two claims" % rid)
                    continue
                for item in combo:
                    if not (
                        isinstance(item, dict)
                        and set(item) == {"claim", "equals"}
                        and item["claim"] in enum_values
                        and item["equals"] in enum_values[item["claim"]]
                    ):
                        e.append("rule %s: a combination names a value outside an enum claim" % rid)
    return e


def check_pack(pack, *, asset_type: str, version: str, catalog: dict | None = None) -> list[str]:
    """Structure and meaning of a policy pack, independent of its digest."""
    e: list[str] = []
    if not isinstance(pack, dict):
        return ["pack is not an object"]
    for name in sorted(PACK_MEMBERS - set(pack)):
        e.append("pack member missing: %s" % name)
    for name in sorted(set(pack) - PACK_MEMBERS):
        e.append("pack member not of the format: %s" % name)
    types = {
        "schema_version": str,
        "profile_id": str,
        "policy_id": str,
        "version": str,
        "asset_type": str,
        "workflows": list,
        "preview_notice": str,
        "parameters_notice": str,
        "reason_code_vocabulary_version": str,
        "reason_code_catalog_version": str,
        "evidence_model_sha256": str,
        "input_contract": dict,
        "sources": list,
        "parameters": dict,
        "parameter_sets": list,
        "verdict_horizon": dict,
        "claims": list,
        "support_levels": list,
        "required_support_level": str,
        "document_classes": list,
        "inventory_exempt": list,
        "value_types": dict,
        "input_refusal": dict,
        "roles": dict,
        "predecessor_workflows": list,
        "class_precedence": str,
        "freshness_rules": dict,
        "agreement": dict,
        "material_change": dict,
        "method_bound_by": list,
        "identity_claim": str,
        "mark_claim": str,
        "rules": list,
        "summaries": dict,
    }
    for name, typ in types.items():
        if name in pack and not isinstance(pack[name], typ):
            e.append("pack member %s has the wrong type" % name)
    if e:
        return e
    # The README's shortcut for the digest (sorted members, no whitespace, strings as JSON writes them) holds
    # only for ASCII text, so a pack is ASCII: every byte of its canonical form is below 0x80.
    try:
        if not jcs(pack).isascii():
            e.append("the pack has non-ASCII text")
    except ProfileError as ex:
        e.append("the pack cannot be canonicalized: %s" % ex)
    if pack["schema_version"] != PACK_FORMAT:
        e.append("schema_version is not %s" % PACK_FORMAT)
    if pack["asset_type"] != asset_type or asset_type not in ASSET_TYPES:
        e.append("asset_type does not match the profile directory")
    if pack["profile_id"] != "loquitur.profile." + asset_type:
        e.append("profile_id does not match the asset type")
    if pack["policy_id"] != "loquitur.policy." + asset_type:
        e.append("policy_id does not match the asset type")
    if pack["version"] != version:
        e.append("version does not match the release directory")
    e += version_errors(version)
    workflows = pack["workflows"]
    if tuple(workflows) != WORKFLOWS.get(asset_type, ()):
        e.append("workflows are not the registered workflows of the asset type")
    if pack["reason_code_vocabulary_version"] != VOCABULARY or pack["reason_code_catalog_version"] != CATALOG_VERSION:
        e.append("reason code vocabulary or catalog version is not the pinned one")
    if not DIGEST.match(pack["evidence_model_sha256"]):
        e.append("evidence_model_sha256 is not a labelled digest")
    if not pack["preview_notice"].startswith(PREVIEW_PREFIX):
        e.append("preview_notice does not state the preview status")
    if pack["parameters_notice"] != PARAMETERS_NOTICE:
        e.append("parameters_notice is not the basis statement")
    if (
        pack["support_levels"] != ["asserted", "document_supported", "located", "consistent"]
        or pack["required_support_level"] != "located"
    ):
        e.append("support levels are not the four levels with located required")
    for name in INVENTORY_EXEMPT:
        if name not in pack["inventory_exempt"]:
            e.append("inventory_exempt lacks %s" % name)
    if pack["value_types"] != VALUE_TYPE_FORMS:
        e.append("value_types are not the forms of the format")
    if pack["class_precedence"] != "required_over_recommended":
        e.append("class_precedence is not required_over_recommended")
    if pack["freshness_rules"] != {"ok_requires_banded_document": True, "missing_band_key": "no_band"}:
        e.append("freshness_rules are not those of the format")
    for path in _integer_places(pack):
        e.append("an integer outside the parameter sets and the admitted places: %s" % path)

    claims = pack["claims"]
    claim_ids: list[str] = []
    claim_types: dict[str, str] = {}
    enum_values: dict[str, list] = {}
    classes_ids = [c["id"] for c in pack["document_classes"] if isinstance(c, dict) and isinstance(c.get("id"), str)]
    if len(classes_ids) != len(pack["document_classes"]):
        e.append("a document class is malformed")
    if len(set(classes_ids)) != len(classes_ids):
        e.append("duplicate document class id")
    for c in claims:
        if not (isinstance(c, dict) and isinstance(c.get("id"), str)):
            e.append("a claim is malformed")
            continue
        claim_ids.append(c["id"])
        claim_types[c["id"]] = c.get("value_type")
        if c.get("value_type") == "enum" and _str_list(c.get("values"), nonempty=True):
            enum_values[c["id"]] = c["values"]
    if len(set(claim_ids)) != len(claim_ids):
        e.append("duplicate claim id")
    claim_conditions = {c["id"]: c.get("required_when") for c in claims if isinstance(c, dict) and "id" in c}
    for c in claims:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str):
            continue
        cid = c["id"]
        allowed = {
            "id",
            "value_type",
            "key",
            "supported_by",
            "mark_field",
            "values",
            "range",
            "nonnegative",
            "required_when",
        }
        if set(c) - allowed or not {"id", "value_type", "key", "supported_by", "mark_field"} <= set(c):
            e.append("claim %s has other members than the defined ones" % cid)
            continue
        if not CLAIM_ID.match(cid):
            e.append("claim %s: the id is not of the grammar" % cid)
        vt = c["value_type"]
        if vt not in VALUE_TYPES:
            e.append("claim %s has an unknown value type" % cid)
        if not isinstance(c["key"], bool) or not isinstance(c["mark_field"], bool):
            e.append("claim %s: key or mark_field is malformed" % cid)
        sb = c["supported_by"]
        if c["key"] is True and not (_str_list(sb, nonempty=True) and all(x in classes_ids for x in sb)):
            e.append("claim %s is supported by an unknown class" % cid)
        if c["key"] is False and (sb != [] or c["mark_field"]):
            e.append("claim %s is a declaration: no supporting class and no mark field" % cid)
        if ("values" in c) != (vt == "enum") or (vt == "enum" and cid not in enum_values):
            e.append("enum claim %s has no values" % cid)
        if vt == "integer_string":
            rg = c.get("range")
            if not (
                isinstance(rg, list)
                and len(rg) == 2
                and _is_int(rg[0])
                and (rg[1] is None or (_is_int(rg[1]) and rg[0] <= rg[1]))
            ):
                e.append("integer_string claim %s has no range" % cid)
        elif "range" in c:
            e.append("claim %s: a range belongs to an integer_string" % cid)
        if "nonnegative" in c and not (vt == "decimal" and c["nonnegative"] is True):
            e.append("claim %s: nonnegative belongs to a decimal, as true" % cid)
        if "required_when" in c:
            e += _required_when_errors(cid, c["required_when"], enum_values, claim_conditions, "claim %s" % cid)
    for name in ("identity_claim", "mark_claim"):
        if pack[name] not in claim_ids:
            e.append("%s names an unknown claim" % name)
    roles = pack["roles"]
    if set(roles) != {"date_claim", "method_claim", "frequency_claim", "lineage_date_claims"}:
        e.append("roles are not date_claim, method_claim, frequency_claim and lineage_date_claims")
    else:
        if claim_types.get(roles["date_claim"]) != "date":
            e.append("role date_claim names an unknown claim or one that is not a date")
        if roles["method_claim"] not in enum_values:
            e.append("role method_claim names an unknown claim or one that is not an enum")
        if roles["frequency_claim"] is not None and roles["frequency_claim"] not in enum_values:
            e.append("role frequency_claim names an unknown claim")
        ldc = roles["lineage_date_claims"]
        if not (_str_list(ldc, nonempty=True) and all(claim_types.get(x) == "date" for x in ldc)):
            e.append("role lineage_date_claims is not a list of date claims")
        elif claim_conditions.get(ldc[-1]) is not None:
            e.append("the last lineage date claim must be required in every run")
    refusal = pack["input_refusal"]
    if refusal != {
        "code": "input_value_type",
        "exception_claim": roles.get("method_claim"),
        "exception_finding": "method_binding",
    }:
        e.append("input_refusal is not the refusal of the format with the method claim as exception")
    rc = pack["reconciliation"]
    if rc is not None:
        if not (
            isinstance(rc, dict) and set(rc) == {"rule", "applies_when", "price_claim", "quantity_claim", "total_claim"}
        ):
            e.append("reconciliation is malformed")
        else:
            for k in ("price_claim", "quantity_claim", "total_claim"):
                if claim_types.get(rc[k]) != "decimal":
                    e.append("reconciliation %s names an unknown claim" % k)
            aw = rc["applies_when"]
            if not (
                isinstance(aw, dict)
                and set(aw) == {"claim", "equals"}
                and aw["equals"] in enum_values.get(aw["claim"], ())
            ):
                e.append("reconciliation applies_when is malformed")
    for w in pack["predecessor_workflows"]:
        if w not in workflows:
            e.append("predecessor_workflows names an unknown workflow")
    for x in pack["method_bound_by"]:
        if x not in classes_ids:
            e.append("method_bound_by names an unknown class")
    if pack["agreement"] != {
        "decimal": "half_unit_in_last_place_of_coarser",
        "other": "equal",
        "applies_to": ["source_conflicts", "material_change", "fields_changed"],
    }:
        e.append("agreement is not that of the format")
    e += _material_change_errors(pack, claim_types, claim_ids)
    e += _parameter_errors(pack, enum_values)
    e += _class_errors(pack, classes_ids, claim_types, enum_values, claim_conditions, workflows)
    e += _contract_errors(pack, asset_type, roles)

    rule_ids = []
    cited = set()
    lineage_wfs: set[str] = set()
    recon_rules = []
    for r in pack["rules"]:
        if not isinstance(r, dict) or not isinstance(r.get("id"), str):
            e.append("a rule is malformed")
            continue
        rule_ids.append(r["id"])
        kind = r.get("kind")
        if kind not in RULE_KINDS:
            e.append("rule %s has an unknown kind" % r["id"])
            continue
        want = {"id", "name", "kind", "workflows", "description", "cites"} | RULE_DATA.get(kind, set())
        if set(r) != want:
            e.append("rule %s has other members than those of its kind" % r["id"])
            continue
        if not (
            isinstance(r["name"], str)
            and re.fullmatch(r"[a-z][a-z0-9_]*", r["name"])
            and isinstance(r["description"], str)
        ):
            e.append("rule %s: the name or the description is malformed" % r["id"])
        wf = r.get("workflows")
        if not (isinstance(wf, list) and wf and all(w in workflows for w in wf)):
            e.append("rule %s: workflows must be a list of known workflows" % r["id"])
            continue
        if kind == "lineage":
            lineage_wfs |= set(wf)
        if kind == "reconciliation":
            recon_rules.append(r["id"])
        cites = r.get("cites")
        if not (isinstance(cites, dict) and cites):
            e.append("rule %s cites nothing" % r["id"])
            continue
        if not set(cites) <= RULE_OUTCOMES[kind] or (kind != "ratio_consistency" and set(cites) != RULE_OUTCOMES[kind]):
            e.append("rule %s: the outcomes are not those of its kind" % r["id"])
        for outcome, codes in cites.items():
            if not (isinstance(codes, list) and codes and all(isinstance(x, str) for x in codes)):
                e.append("rule %s outcome %s is malformed" % (r["id"], outcome))
                continue
            if len(set(codes)) != len(codes):
                e.append("rule %s outcome %s cites a code twice" % (r["id"], outcome))
            for code in codes:
                cited.add(code)
                if code not in ALLOWED_CODES:
                    e.append("rule %s cites a code a pack may not cite: %s" % (r["id"], code))
                if catalog is not None:
                    if code not in catalog:
                        e.append("rule %s cites a code outside the catalog: %s" % (r["id"], code))
                    elif catalog[code]["severity"] == "fail":
                        e.append("rule %s cites a fail code: %s" % (r["id"], code))
        e += _rule_data_errors(pack, r, claim_types, enum_values, claim_conditions, classes_ids)
    if len(set(rule_ids)) != len(rule_ids):
        e.append("duplicate rule id")
    if cited != ALLOWED_CODES:
        e.append("the pack does not cite exactly the policy codes (missing %s)" % sorted(ALLOWED_CODES - cited))
    if set(pack["predecessor_workflows"]) != lineage_wfs:
        e.append("predecessor_workflows are not the workflows of the lineage rule")
    if (rc is None) != (not recon_rules) or (isinstance(rc, dict) and [rc.get("rule")] != recon_rules):
        e.append("reconciliation does not name the pack's one reconciliation rule")
    return e


def _contract_errors(pack: dict, asset_type: str, roles: dict) -> list[str]:
    e: list[str] = []
    c = pack["input_contract"]
    if set(c) != CONTRACT_MEMBERS:
        return ["input_contract has other members than those of the format"]
    if c["input_schema_version"] != "loquitur.%s.input.v2" % asset_type:
        e.append("input_contract.input_schema_version is not loquitur.%s.input.v2" % asset_type)
    if not (isinstance(c["input_schema_sha256"], str) and DIGEST.match(c["input_schema_sha256"])):
        e.append("input_contract.input_schema_sha256 is not a labelled digest")
    if c["members"] != INPUT_MEMBERS:
        e.append("input_contract.members are not the members of the input")
    if c["support_entry_members"] != ["document", "locator", "found"]:
        e.append("input_contract.support_entry_members are not document, locator, found")
    pm = c["predecessor_members"]
    want = {"bundle_id", "snapshot_seq", "parameter_set", "manifest_sha256", "claims", roles.get("date_claim")}
    want |= set(roles.get("lineage_date_claims") or [])
    if not (_str_list(pm, nonempty=True) and set(pm) == want):
        e.append("input_contract.predecessor_members are not the members the lineage reads")
    if not (_str_list(c["subject_schemes"], nonempty=True)):
        e.append("input_contract.subject_schemes is not a list of schemes")
    lim = c["limits"]
    if not (isinstance(lim, dict) and set(lim) == set(LIMIT_NAMES) and all(_is_int(v) and v > 0 for v in lim.values())):
        e.append("input_contract.limits are not the technical limits of the format")
    cad = c["cadastral_jurisdictions"]
    if ("cadastral_ref" in (c["subject_schemes"] or [])) != (cad is not None):
        e.append("cadastral_jurisdictions is present exactly when the scheme cadastral_ref is")
    if cad is not None:
        rows = cad.get("rows") if isinstance(cad, dict) else None
        if not (
            isinstance(cad, dict)
            and set(cad) == {"version", "rows"}
            and isinstance(cad["version"], str)
            and isinstance(rows, list)
            and rows
        ):
            e.append("cadastral_jurisdictions is malformed")
        else:
            seen = []
            for row in rows:
                if not (
                    isinstance(row, dict)
                    and set(row) == {"jurisdiction", "local_pattern"}
                    and isinstance(row["jurisdiction"], str)
                    and CADASTRAL_JURISDICTION.match(row["jurisdiction"])
                    and isinstance(row["local_pattern"], str)
                ):
                    e.append("a cadastral jurisdiction row is malformed")
                    continue
                seen.append(row["jurisdiction"])
                e += [
                    "cadastral %s: %s" % (row["jurisdiction"], x)
                    for x in pattern_errors("^" + row["local_pattern"] + "$")
                ]
            if len(set(seen)) != len(seen):
                e.append("a cadastral jurisdiction has two rows")
    return e


# ---------------------------------------------------------------- the input schema

SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
SCHEMA_KEYWORDS = frozenset(
    {
        "$schema",
        "$id",
        "type",
        "const",
        "enum",
        "properties",
        "required",
        "additionalProperties",
        "propertyNames",
        "pattern",
        "minLength",
        "maxLength",
        "items",
        "maxItems",
        "maxProperties",
        "oneOf",
    }
)
SCHEMA_TYPES = ("object", "array", "string", "integer", "null")
DATE_PATTERN = "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
INSTANT_PATTERN = "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"
DOCUMENT_NAME_PATTERN = "^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$"


def pattern_errors(pattern: str) -> list[str]:
    """The lexical rules of a portable pattern (01-profile-format.md section 12.2)."""
    if not (isinstance(pattern, str) and pattern.isascii() and pattern.startswith("^") and pattern.endswith("$")):
        return ["a pattern is not an ASCII expression anchored by ^ and $"]
    body = pattern[1:-1]
    errs = []
    if "^" in body.replace("[^", "") or "$" in body:
        errs.append("a pattern has an anchor inside it")
    if re.search(r"\\[dDwWsSbBpPuxU0-9]", body) or "(?" in body:
        errs.append("a pattern uses a class or a group that ECMA-262 and Python read differently")
    depth = 0
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "\\":
            if i + 1 >= len(body) or body[i + 1] not in ".-/\\[](){}*+?|":
                errs.append("a pattern has an escape outside the portable ones")
            i += 2
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        elif ch == "." and depth == 0:
            errs.append("a pattern has an unescaped dot outside a class")
        i += 1
    try:
        re.compile(pattern)
    except re.error:
        errs.append("a pattern does not compile")
    return errs


def build_input_schema(pack: dict) -> dict:
    """The input schema of a release, as a function of its pack (01-profile-format.md section 12.1)."""
    ic = pack["input_contract"]
    lim = ic["limits"]
    text = {"type": "string", "maxLength": lim["text_length"]}
    exception = pack["input_refusal"]["exception_claim"]
    vt = pack["value_types"]

    def value_schema(c):
        t = c["value_type"]
        if c["id"] == exception or t == "string":
            return {"type": "string", "minLength": 1, "maxLength": lim["text_length"]}
        if t == "enum":
            return {"type": "string", "enum": list(c["values"])}
        if t == "decimal":
            return {
                "type": "string",
                "pattern": vt["decimal"]["pattern_nonnegative" if c.get("nonnegative") else "pattern"],
            }
        return {"type": "string", "pattern": vt[t]["pattern"]}

    support = {
        "type": "object",
        "additionalProperties": False,
        "required": ["document", "locator", "found"],
        "properties": {
            "document": {"type": "string", "minLength": 1, "maxLength": lim["document_name_length"]},
            "locator": text,
            "found": text,
        },
    }
    claims = {
        c["id"]: {
            "type": "object",
            "additionalProperties": False,
            "required": ["value", "support"],
            "properties": {
                "value": value_schema(c),
                "support": {"type": "array", "maxItems": lim["support_entries"], "items": support},
            },
        }
        for c in pack["claims"]
    }
    document = {
        "type": "object",
        "additionalProperties": False,
        "required": ["class", "as_of"],
        "properties": {
            "class": {"type": "string", "enum": [c["id"] for c in pack["document_classes"]]},
            "as_of": {"type": "string", "maxLength": lim["as_of_length"]},
        },
    }
    date_text = {"type": "string", "maxLength": lim["as_of_length"]}
    pred_props = {}
    for m in ic["predecessor_members"]:
        if m == "bundle_id":
            pred_props[m] = {"type": "string", "minLength": 1, "maxLength": lim["text_length"]}
        elif m == "snapshot_seq":
            pred_props[m] = {"type": "integer"}
        elif m == "parameter_set":
            pred_props[m] = {"type": "string", "pattern": SET_ID.pattern}
        elif m == "manifest_sha256":
            pred_props[m] = {"type": "string", "pattern": DIGEST.pattern}
        elif m == "claims":
            pred_props[m] = {
                "type": "object",
                "maxProperties": lim["predecessor_claims"],
                "propertyNames": {"pattern": CLAIM_ID.pattern},
                "additionalProperties": text,
            }
        elif m == pack["roles"]["date_claim"]:
            pred_props[m] = date_text
        else:  # another lineage date claim: null when the run before had no value
            pred_props[m] = {"oneOf": [{"type": "null"}, date_text]}
    predecessor = {
        "oneOf": [
            {"type": "null"},
            {
                "type": "object",
                "additionalProperties": False,
                "required": list(ic["predecessor_members"]),
                "properties": pred_props,
            },
        ]
    }
    sid = lim["subject_id_length"]
    if ic["cadastral_jurisdictions"] is None:
        subject = {
            "type": "object",
            "additionalProperties": False,
            "required": ["scheme", "id"],
            "properties": {
                "scheme": {"type": "string", "enum": list(ic["subject_schemes"])},
                "id": {"type": "string", "minLength": 1, "maxLength": sid},
            },
        }
    else:
        rows = ic["cadastral_jurisdictions"]["rows"]
        cad = "^(" + "|".join("%s:%s" % (r["jurisdiction"], r["local_pattern"]) for r in rows) + ")$"
        branches = []
        for scheme in ic["subject_schemes"]:
            idschema = (
                {"type": "string", "pattern": cad}
                if scheme == "cadastral_ref"
                else {"type": "string", "minLength": 1, "maxLength": sid}
            )
            branches.append(
                {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["scheme", "id"],
                    "properties": {"scheme": {"const": scheme}, "id": idschema},
                }
            )
        subject = {"oneOf": branches}
    return {
        "$schema": SCHEMA_DIALECT,
        "$id": ic["input_schema_version"],
        "type": "object",
        "additionalProperties": False,
        "required": list(ic["members"]),
        "properties": {
            "schema_version": {"const": ic["input_schema_version"]},
            "workflow": {"type": "string", "enum": list(pack["workflows"])},
            "evaluation_clock": {"type": "string", "pattern": INSTANT_PATTERN},
            "parameter_set": {"type": "string", "enum": [s["id"] for s in pack["parameter_sets"]]},
            "subject": subject,
            "claims": {"type": "object", "additionalProperties": False, "properties": claims},
            "documents": {
                "type": "object",
                "maxProperties": lim["documents"],
                "propertyNames": {"pattern": DOCUMENT_NAME_PATTERN, "maxLength": lim["document_name_length"]},
                "additionalProperties": document,
            },
            "predecessor": predecessor,
        },
    }


def schema_subset_errors(schema, path: str = "$") -> list[str]:
    """The closed keyword subset of 01-profile-format.md section 12.2, walked without recursion."""
    errs: list[str] = []
    stack = [(schema, path, False)]
    while stack:
        s, at, in_one_of = stack.pop()
        if not isinstance(s, dict):
            errs.append("%s: a schema is not an object" % at)
            continue
        for k in sorted(set(s) - SCHEMA_KEYWORDS):
            errs.append("%s: keyword %s is outside the subset" % (at, k))
        if at != "$" and ("$schema" in s or "$id" in s):
            errs.append("%s: $schema and $id belong to the root" % at)
        if "type" in s and s["type"] not in SCHEMA_TYPES:
            errs.append("%s: type is one type name" % at)
        if "additionalProperties" in s:
            ap = s["additionalProperties"]
            if ap is not False:
                if not ("propertyNames" in s and isinstance(ap, dict)):
                    errs.append("%s: additionalProperties is false or the values of a map" % at)
                else:
                    stack.append((ap, at + ".additionalProperties", False))
        if "pattern" in s:
            errs += ["%s: %s" % (at, x) for x in pattern_errors(s["pattern"])]
        for k in ("minLength", "maxLength", "maxItems", "maxProperties"):
            if k in s and not (_is_int(s[k]) and s[k] >= 0):
                errs.append("%s: %s is not a non-negative integer" % (at, k))
        if "properties" in s:
            if not isinstance(s["properties"], dict):
                errs.append("%s: properties is not an object" % at)
            else:
                for k, v in s["properties"].items():
                    stack.append((v, "%s.properties.%s" % (at, k), False))
        for k in ("items", "propertyNames"):
            if k in s:
                stack.append((s[k], "%s.%s" % (at, k), False))
        if "oneOf" in s:
            branches = s["oneOf"]
            nullable = isinstance(branches, list) and len(branches) == 2 and {"type": "null"} in branches
            by_scheme = isinstance(branches, list) and all(
                isinstance(b, dict)
                and isinstance(b.get("properties"), dict)
                and set(b["properties"].get("scheme", {})) == {"const"}
                for b in branches
            )
            if not (nullable or by_scheme):
                errs.append("%s: oneOf is used only for a member that may be null or for the subject" % at)
            for i, b in enumerate(branches if isinstance(branches, list) else []):
                stack.append((b, "%s.oneOf[%d]" % (at, i), True))
    return errs


def fullmatch_validator():
    """A Draft 2020-12 validator whose `pattern` matches the whole string, as ECMA-262 reads `^...$` without flags
    (Python's `re.search` lets `$` match before a final newline)."""
    import jsonschema  # optional dependency, needed only for the examples, the schemas and the vectors

    def pattern(validator, patrn, instance, schema):
        if validator.is_type(instance, "string") and not re.fullmatch(patrn[1:-1], instance):
            yield jsonschema.ValidationError("%r does not match %r" % (instance, patrn))

    return jsonschema.validators.extend(jsonschema.Draft202012Validator, {"pattern": pattern})


def _pointer(path) -> str:
    return "".join("/" + str(p).replace("~", "~0").replace("/", "~1") for p in path)


def schema_refusal(schema: dict, instance) -> str | None:
    """The refusal code of the first violation of an input (01-profile-format.md section 12.3), or None."""
    validator = fullmatch_validator()(schema)
    found = []
    for err in validator.iter_errors(instance):
        found.append((_pointer(err.absolute_path), err.validator, err.instance))
    if not found:
        return None
    pointer, keyword, value = min(found, key=lambda x: (x[0], x[1]))
    parts = pointer.split("/")
    if (
        len(parts) == 4
        and parts[1] == "claims"
        and parts[3] == "value"
        or (len(parts) > 4 and parts[1] == "claims" and parts[3] == "value")
    ):
        return "input_value_type"
    if keyword == "enum" and isinstance(value, str):
        if len(parts) == 4 and parts[1] == "documents" and parts[3] == "class":
            return "document_class_unknown"
        if pointer == "/parameter_set":
            return "parameter_set_unknown"
    return "input_shape"


# ---------------------------------------------------------------- releases, the index and the retired labels


def _release_dir(profile_dir: Path, version: str) -> Path:
    return profile_dir / version


def load_retired(root: Path) -> list[dict]:
    """The retired labels of profiles/retired.json (01-profile-format.md section 16). Raises ProfileError when the file
    is malformed: a list that cannot be read never lets a retired digest through."""
    doc = load_file(root / "profiles" / "retired.json")
    if not (
        isinstance(doc, dict)
        and set(doc) == {"schema_version", "note", "retired"}
        and doc["schema_version"] == "loquitur.profile_retired.v1"
        and isinstance(doc["note"], str)
        and isinstance(doc["retired"], list)
    ):
        raise ProfileError("profiles/retired.json is not a loquitur.profile_retired.v1 document")
    seen = set()
    for x in doc["retired"]:
        if not (
            isinstance(x, dict)
            and set(x) == {"policy_id", "label", "policy_pack_sha256", "evidence_model_sha256", "reason"}
            and isinstance(x["policy_id"], str)
            and re.fullmatch(r"loquitur\.policy\.[a-z0-9_]+", x["policy_id"])
            and isinstance(x["label"], str)
            and isinstance(x["reason"], str)
            and x["reason"].strip()
            and all(
                isinstance(x[k], str) and DIGEST.match(x[k]) for k in ("policy_pack_sha256", "evidence_model_sha256")
            )
        ):
            raise ProfileError("profiles/retired.json has a malformed entry")
        for k in ("policy_pack_sha256", "evidence_model_sha256"):
            if x[k] in seen:
                raise ProfileError("profiles/retired.json lists a digest twice")
            seen.add(x[k])
    return doc["retired"]


def retired_digests(root: Path) -> set[str]:
    return {x[k] for x in load_retired(root) for k in ("policy_pack_sha256", "evidence_model_sha256")}


def retired_labels(root: Path) -> set[tuple[str, str]]:
    """The policy id and label of every retired preview: no other release of that profile may carry the label. The
    bare label of a retired draft is reserved for the validated release and is not in the set (section 16)."""
    return {(x["policy_id"], x["label"]) for x in load_retired(root) if "-preview." in x["label"]}


def _model_names_errors(model: str, pack: dict) -> list[str]:
    """Every id of the pack appears in the evidence model as a literal string in backticks (a coarse check)."""
    ids = [c["id"] for c in pack.get("claims", []) if isinstance(c, dict) and isinstance(c.get("id"), str)]
    ids += [c["id"] for c in pack.get("document_classes", []) if isinstance(c, dict) and isinstance(c.get("id"), str)]
    ids += [r["id"] for r in pack.get("rules", []) if isinstance(r, dict) and isinstance(r.get("id"), str)]
    ids += [r["name"] for r in pack.get("rules", []) if isinstance(r, dict) and isinstance(r.get("name"), str)]
    ids += [p for p in pack.get("parameters", {}) if isinstance(p, str)]
    ids += [s["id"] for s in pack.get("parameter_sets", []) if isinstance(s, dict) and isinstance(s.get("id"), str)]
    ids += [s["id"] for s in pack.get("sources", []) if isinstance(s, dict) and isinstance(s.get("id"), str)]
    return [
        "the evidence model does not name %s" % x
        for x in ids
        if "`%s`" % x not in model and not ("-" in x and x in model)
    ]


def check_release(
    profile_dir: Path,
    version: str,
    *,
    catalog: dict | None = None,
    retired: set[str] | None = None,
    labels: set[tuple[str, str]] | None = None,
) -> list[str]:
    """Digests, structure, the input schema and the descriptor of one release, against the index."""
    errors: list[str] = []
    try:
        asset_type = profile_dir.name
        rd = _release_dir(profile_dir, version)
        for name in RELEASE_FILES:
            if not (rd / name).is_file():
                errors.append("the release has no %s" % name)
        mraw = _read(rd / "evidence-model.md")
        errors += model_bytes_errors(mraw)
        pack = load_file(rd / "policy-pack.json")
        errors += check_pack(pack, asset_type=asset_type, version=version, catalog=catalog)
        model_digest, pack_digest = sha(mraw), sha(jcs(pack))
        if isinstance(pack, dict) and pack.get("evidence_model_sha256") != model_digest:
            errors.append("the pack's evidence_model_sha256 is not the digest of the evidence model bytes")
        if isinstance(pack, dict):
            try:
                errors += _model_names_errors(mraw.decode("utf-8"), pack)
            except UnicodeDecodeError:
                pass
        if retired is not None and ({model_digest, pack_digest} & retired):
            errors.append("the release has a retired digest")
        if labels is not None and ("loquitur.policy.%s" % asset_type, version) in labels:
            errors.append("the release has a retired label")
        schema = load_file(rd / "input.schema.json")
        errors += schema_subset_errors(schema)
        if isinstance(pack, dict) and isinstance(pack.get("input_contract"), dict):
            if pack["input_contract"].get("input_schema_sha256") != sha(jcs(schema)):
                errors.append("the pack's input_schema_sha256 is not the digest of input.schema.json")
            if not errors:
                if schema != build_input_schema(pack):
                    errors.append("input.schema.json is not the schema the pack gives")
        index = load_file(profile_dir / "index.json")
        entries = [x for x in index.get("releases", []) if isinstance(x, dict) and x.get("version") == version]
        if len(entries) != 1:
            return errors + ["the index has %d entries for %s" % (len(entries), version)]
        entry = entries[0]
        if entry.get("policy_pack_sha256") != pack_digest:
            errors.append("the index pack digest is not the recomputed one")
        if entry.get("evidence_model_sha256") != model_digest:
            errors.append("the index model digest is not the recomputed one")
        rel = load_file(rd / "release.json")
        expected = {
            "schema_version": "loquitur.profile_release.v1",
            "profile_id": pack.get("profile_id") if isinstance(pack, dict) else None,
            "policy_id": pack.get("policy_id") if isinstance(pack, dict) else None,
            "version": version,
            "status": entry.get("status"),
            "note": pack.get("preview_notice") if isinstance(pack, dict) else None,
            "publication": rel.get("publication") if isinstance(rel, dict) else None,
            "parameters_notice": PARAMETERS_NOTICE,
            "policy_pack_sha256": pack_digest,
            "evidence_model_sha256": model_digest,
            "supersedes": entry.get("supersedes"),
        }
        if "superseded_by" in entry:
            expected["superseded_by"] = entry["superseded_by"]
        if rel != expected:
            errors.append("release.json differs from what the pack and the index give")
        if not isinstance(rel, dict) or rel.get("publication") not in PUBLICATION_VALUES:
            errors.append("release.json publication statement is not an accepted one")
    except ProfileError as ex:
        errors.append(str(ex))
    except (KeyError, TypeError, AttributeError, ValueError, IndexError, RecursionError) as ex:
        errors.append("malformed release: %s" % type(ex).__name__)
    return errors


def check_index(profile_dir: Path) -> list[str]:
    """One current release, the highest; every other superseded; the chain consistent; directories and entries match."""
    errors: list[str] = []
    try:
        index = load_file(profile_dir / "index.json")
        if not isinstance(index, dict):
            return ["index is not an object"]
        asset_type = profile_dir.name
        if index.get("schema_version") != "loquitur.profile_index.v1":
            errors.append("index schema_version is wrong")
        if (
            index.get("profile_id") != "loquitur.profile." + asset_type
            or index.get("policy_id") != "loquitur.policy." + asset_type
        ):
            errors.append("index ids do not match the asset type")
        if not (isinstance(index.get("note"), str) and index["note"].startswith(PREVIEW_PREFIX)):
            errors.append("index note does not state the preview status")
        if index.get("publication") not in PUBLICATION_VALUES:
            errors.append("index publication statement is not an accepted one")
        if sorted(index) != sorted(["schema_version", "profile_id", "policy_id", "note", "publication", "releases"]):
            errors.append("index has other members than the defined ones")
        rels = index.get("releases")
        if not (isinstance(rels, list) and rels):
            return errors + ["index has no releases"]
        versions = []
        for x in rels:
            if not (isinstance(x, dict) and isinstance(x.get("version"), str) and not version_errors(x["version"])):
                return errors + ["an index entry has no valid version"]
            versions.append(x["version"])
        if len(set(versions)) != len(versions):
            errors.append("index lists a version twice")
        if versions != sorted(versions, key=version_key):
            errors.append("index entries are not in ascending version order")
        dirs = sorted(p.name for p in profile_dir.iterdir() if p.is_dir())
        if sorted(versions) != dirs:
            errors.append("release directories and index entries differ")
        for i, x in enumerate(rels):
            last = i == len(rels) - 1
            allowed = {"version", "policy_pack_sha256", "evidence_model_sha256", "status", "supersedes"} | (
                set() if last else {"superseded_by"}
            )
            if set(x) != allowed:
                errors.append("%s: the index entry has other members than the defined ones" % x["version"])
            want = "current" if last else "superseded"
            if x.get("status") != want:
                errors.append("%s should be %s, the index says %s" % (x["version"], want, x.get("status")))
            if x.get("supersedes") != (rels[i - 1]["version"] if i else None):
                errors.append("%s: supersedes does not follow the chain" % x["version"])
            if last:
                if "superseded_by" in x:
                    errors.append("the current release has superseded_by")
            elif x.get("superseded_by") != rels[i + 1]["version"]:
                errors.append("%s: superseded_by does not follow the chain" % x["version"])
            for k in ("policy_pack_sha256", "evidence_model_sha256"):
                if not (isinstance(x.get(k), str) and DIGEST.match(x[k])):
                    errors.append("%s: %s is not a labelled digest" % (x["version"], k))
        digests = [x.get("policy_pack_sha256") for x in rels]
        if len(set(digests)) != len(digests):
            errors.append("two releases share a pack digest")
    except ProfileError as ex:
        errors.append(str(ex))
    except (OSError, KeyError, TypeError, AttributeError, ValueError) as ex:
        errors.append("malformed index: %s" % type(ex).__name__)
    return errors


def select_release(profile_dir: Path, version: str | None = None, *, for_new_run: bool = True) -> dict:
    """The release a new run uses. A superseded release is refused for a new run; the index must be valid."""
    problems = check_index(profile_dir)
    if problems:
        raise ProfileError("index refused: " + "; ".join(problems))
    index = load_file(profile_dir / "index.json")
    rels = index["releases"]
    if version is None:
        version = rels[-1]["version"]
    found = [x for x in rels if x["version"] == version]
    if len(found) != 1:
        raise ProfileError("no release %s" % version)
    if for_new_run and found[0]["status"] != "current":
        raise ProfileError("release %s is %s, not current" % (version, found[0]["status"]))
    return found[0]


def check_profile(profile_dir: Path, *, catalog: dict | None = None) -> list[str]:
    errors = ["%s: %s" % (profile_dir.name, x) for x in check_index(profile_dir)]
    try:
        retired = retired_digests(profile_dir.parent.parent)
        labels = retired_labels(profile_dir.parent.parent)
    except ProfileError as ex:
        errors.append("%s: %s" % (profile_dir.name, ex))
        retired = labels = None
    try:
        index = load_file(profile_dir / "index.json")
        versions = [x["version"] for x in index["releases"]]
    except (ProfileError, KeyError, TypeError, AttributeError):
        return errors
    if not versions:
        return errors
    for v in versions:
        errors += [
            "%s %s: %s" % (profile_dir.name, v, x)
            for x in check_release(profile_dir, v, catalog=catalog, retired=retired, labels=labels)
        ]
    try:
        current = load_file(profile_dir / versions[-1] / "policy-pack.json")
        if index.get("note") != current.get("preview_notice"):
            errors.append("%s: the index note is not the preview notice of the current pack" % profile_dir.name)
    except (ProfileError, AttributeError):
        errors.append("%s: the current pack cannot be read for the index note" % profile_dir.name)
    return errors


# ---------------------------------------------------------------- the examples


def load_catalog(protocol_root: Path) -> dict:
    path = protocol_root / "docs" / "specification" / "reason-codes" / "v2.0" / "catalog.json"
    data = load_file(path)
    entries = data.get("entries")
    if data.get("catalog_version") != CATALOG_VERSION or not isinstance(entries, dict) or len(entries) != 57:
        raise ProfileError("the catalog is not the 57-code catalog 2.0.0")
    return entries


def _validator(protocol_root: Path, name: str):
    import jsonschema  # optional dependency, needed only for the examples

    schema = load_file(protocol_root / "docs" / "specification" / "schemas" / (name + ".schema.json"), allow_float=True)
    return jsonschema.Draft202012Validator(schema)


def grounds_errors(summary: dict, catalog: dict) -> list[str]:
    """Rules VG-1 to VG-7 of verdict-grounds.md for a verification summary."""
    e = []
    codes = summary.get("reason_codes")
    if not isinstance(codes, list) or not codes:
        return ["VG-1: no reason codes"]
    if len(set(map(repr, codes))) != len(codes):
        e.append("VG-1: duplicate reason code")
    unknown = [c for c in codes if not isinstance(c, str) or c not in catalog]
    if unknown:
        return e + ["VG-2: code outside the catalog: %s" % unknown]
    top = max((catalog[c]["severity"] for c in codes), key=SEVERITY_ORDER.index)
    if summary.get("status") != STATUS_OF[top]:
        e.append("VG-3: status %r, grounds imply %r" % (summary.get("status"), STATUS_OF[top]))
    if summary.get("status") == "pass":
        if not any(catalog[c]["severity"] == "info" for c in codes):
            e.append("VG-4: pass without an info code")
    kc = summary.get("key_checks")
    if summary.get("status") == "pass" and not (isinstance(kc, (list, dict)) and kc):
        e.append("VG-5: pass without key_checks")
    ctx = summary.get("reason_context")
    names = set()
    if isinstance(ctx, list):
        for x in ctx:
            if not (isinstance(x, dict) and isinstance(x.get("code"), str)) or x["code"] not in catalog:
                e.append("VG-7: a context entry names no catalog code")
            else:
                names.add(x["code"])
    for c in codes:
        if catalog[c]["severity"] in ("review", "fail") and c not in names:
            e.append("VG-6: no context for %s" % c)
    return e


def _trace_codes(rules, pack: dict, catalog: dict, e: list[str]) -> list[str]:
    """The rule trace lists every rule of the pack, in its order, with the pack's name for it. An entry cites only
    codes its rule can cite, and its result is what those codes give: the highest severity among them (`info` is
    `pass`), or `pass` or `not_applicable` with no code. Appends the errors to `e`; returns the traced codes."""
    traced: list[str] = []
    if not (isinstance(rules, list) and all(isinstance(r, dict) for r in rules)):
        e.append("the rule trace is malformed")
        return traced
    if [r.get("rule_id") for r in rules] != [r["id"] for r in pack["rules"]]:
        e.append("the rule trace does not list every rule of the pack, in its order")
    by_id = {r["id"]: r for r in pack["rules"]}
    for r in rules:
        rule = by_id.get(r.get("rule_id"))
        if rule is None:
            continue
        rid = rule["id"]
        if r.get("name") != rule.get("name"):
            e.append("rule trace %s: the name is not the pack's name for the rule" % rid)
        result, codes = r.get("result"), r.get("codes")
        if result not in pack["summaries"]["rule_result"]:
            e.append("rule trace %s: the result is unknown" % rid)
        if not (isinstance(codes, list) and all(isinstance(c, str) for c in codes)) or len(set(codes)) != len(codes):
            e.append("rule trace %s: codes is not a list of distinct codes" % rid)
            continue
        traced += codes
        citable = {c for outcome in rule["cites"].values() for c in outcome}
        if set(codes) - citable:
            e.append("rule trace %s cites a code the rule cannot cite: %s" % (rid, sorted(set(codes) - citable)))
        severities = [catalog[c]["severity"] for c in codes if c in catalog]
        if not codes:
            if result not in ("pass", "not_applicable"):
                e.append("rule trace %s: a result of %s with no code" % (rid, result))
        elif len(severities) == len(codes):
            top = max(severities, key=SEVERITY_ORDER.index)
            if result != {"info": "pass"}.get(top, top):
                e.append("rule trace %s: the result is not the highest severity of its codes" % rid)
    return traced


def summary_errors(
    obj: dict, *, pack: dict | None, pack_digest: str | None, catalog: dict, protocol_root: Path | None
) -> list[str]:
    """Schema, grounds and consistency with the pack for one example summary."""
    e: list[str] = []
    ot = obj.get("object_type") if isinstance(obj, dict) else None
    if ot not in ("verification_summary", "coverage_summary", "change_summary", "lineage_summary"):
        return ["not a summary"]
    if protocol_root is not None:
        try:
            for err in _validator(protocol_root, ot).iter_errors(obj):
                e.append("schema: %s" % err.message[:120])
        except ImportError:
            e.append("jsonschema is not installed")
        except ProfileError as ex:
            e.append("schema unavailable: %s" % ex)
    if ot == "verification_summary":
        e += grounds_errors(obj, catalog)
        codes = [c for c in obj.get("reason_codes", []) if isinstance(c, str)]
        if any(c.startswith("AUTHORIZATION_") for c in codes):
            e.append("an AUTHORIZATION code in a policy-level example")
        if obj.get("key_checks") != [
            {"check_id": "structure", "status": "pass"},
            {"check_id": "integrity", "status": "pass"},
        ]:
            e.append("key_checks are not structure and integrity")
        if pack_digest is not None and obj.get("policy_pack_sha256") != pack_digest:
            e.append("policy_pack_sha256 is not the digest of the current pack")
        if pack is not None:
            if obj.get("policy_id") != pack["policy_id"]:
                e.append("policy_id differs from the pack")
            if obj.get("policy_version") != major_of(pack["version"]):
                e.append("policy_version is not the MAJOR of the pack version")
            surface = obj.get("policy_surface")
            set_ids = [s["id"] for s in pack["parameter_sets"]]
            if not (
                isinstance(surface, dict)
                and surface.get("parameter_set") in set_ids
                and surface.get("parameter_set_changed") in (True, False, None)
            ):
                e.append("policy_surface does not name a parameter set of the pack")
            pc = obj.get("policy_checks")
            if not isinstance(pc, dict):
                pc = {}
                e.append("policy_checks is not an object")
            if not _instant(pc.get("evaluation_clock_iso")):
                e.append("evaluation_clock_iso is not an instant")
            traced = _trace_codes(pc.get("rules"), pack, catalog, e)
            policy_codes = set(codes) & ALLOWED_CODES
            if set(traced) != policy_codes:
                e.append("the traced codes differ from the policy codes cited")
            # freshness posture agrees with the codes
            fp = obj.get("freshness_posture")
            if not isinstance(fp, dict):
                fp = {}
                e.append("freshness_posture is not an object")
            want = "warning" if "FRESHNESS_WARNING" in codes else None
            if "MARK_STALE" in codes and not fp.get("stale_document_classes"):
                e.append("MARK_STALE cited but no stale class in the freshness posture")
            if "FRESHNESS_WARNING" in codes and not fp.get("warning_document_classes"):
                e.append("FRESHNESS_WARNING cited but no warning class in the freshness posture")
            if "FRESHNESS_OK" in codes and (
                fp.get("status") != "pass" or fp.get("warning_document_classes") or fp.get("stale_document_classes")
            ):
                e.append("FRESHNESS_OK cited but the freshness posture is not pass")
            if want and fp.get("status") not in ("warning", "review"):
                e.append("FRESHNESS_WARNING cited but the freshness posture status is not warning")
    elif pack is not None:
        e += _pack_summary_errors(obj, ot, pack)
    return e


def _class_lists_ok(pack: dict, req: list, rec: list) -> bool:
    """Whether the required and recommended classes of a summary are those of a run of one workflow of the pack: a
    class without conditions is where its lists put it; a class with conditions is required, or, its conditions not
    holding, recommended where its workflow recommends it and absent otherwise."""
    for w in pack["workflows"]:
        ok = True
        for c in pack["document_classes"]:
            cid = c["id"]
            if "required_when" not in c:
                want_req, want_rec = w in c["required_in"], w in c["recommended_in"] and w not in c["required_in"]
                ok &= (cid in req) == want_req and (cid in rec) == want_rec
            elif cid in req:
                ok &= w in c["required_in"] and cid not in rec
            else:
                ok &= (cid in rec) == (w in c["recommended_in"])
        if ok and set(req) | set(rec) <= {c["id"] for c in pack["document_classes"]}:
            return True
    return False


def _pack_summary_errors(obj: dict, ot: str, pack: dict) -> list[str]:
    """The words and classes of a coverage, change or lineage summary against the pack."""
    e: list[str] = []
    if obj.get("asset_type") != pack["asset_type"]:
        e.append("asset_type is not the pack's")
    words = pack["summaries"]
    if ot == "coverage_summary":
        if not (
            isinstance(words.get("coverage_status"), list) and obj.get("coverage_status") in words["coverage_status"]
        ):
            e.append("coverage_status is not a word of the pack")
        req, rec = obj.get("required_document_classes"), obj.get("recommended_document_classes")
        if not (
            isinstance(req, list)
            and isinstance(rec, list)
            and all(isinstance(x, str) for x in req + rec)
            and _class_lists_ok(pack, req, rec)
        ):
            e.append("the required and recommended classes are not those of a workflow of the pack")
        present = obj.get("present_document_classes")
        missing = obj.get("missing_required_document_classes")
        if (
            isinstance(req, list)
            and isinstance(present, list)
            and isinstance(missing, list)
            and sorted(map(str, missing)) != sorted(str(x) for x in req if x not in present)
        ):
            e.append("missing_required_document_classes is not the required classes not present")
    elif ot == "lineage_summary":
        if not (
            isinstance(words.get("continuity_status"), list)
            and obj.get("continuity_status") in words["continuity_status"]
        ):
            e.append("continuity_status is not a word of the pack")
    elif ot == "change_summary":
        cs = words.get("change_summary")
        if not isinstance(cs, dict):
            e.append("the pack has no change_summary words")
        elif obj.get("mark_delta_k") != cs.get("mark_delta_k"):
            e.append("mark_delta_k is not what the pack sets")
        basis = obj.get("materiality_basis")
        claim_ids = {x["id"] for x in pack["claims"]}
        if isinstance(basis, dict) and basis.get("claim_type") not in claim_ids:
            e.append("materiality_basis names a claim the pack does not have")
    return e


def input_errors(inp, pack: dict, schema: dict | None = None) -> list[str]:
    """A canonical input of an example against the release's input schema (with the pattern semantics of the format)
    and the checks of 01-profile-format.md section 12.4. A missing claim, an unparseable `as_of` and a missing
    predecessor are inputs the rules judge, not refusals. One check is of the examples only: a support entry names a
    document of the input, of a class that may support the claim."""
    if schema is None:
        schema = build_input_schema(pack)
    try:
        code = schema_refusal(schema, inp)
    except ImportError:
        return ["jsonschema is not installed"]
    if code is not None:
        return ["the input schema refuses the input (%s)" % code]
    code = evaluator_refusal(inp, pack)
    if code is not None:
        return ["the input is refused after the schema (%s)" % code]
    e = []
    defs = {c["id"]: c for c in pack["claims"]}
    for cid, cl in inp["claims"].items():
        for s in cl["support"]:
            if s["document"] not in inp["documents"]:
                e.append("claim %s cites a document outside documents" % cid)
            elif inp["documents"][s["document"]]["class"] not in defs[cid]["supported_by"]:
                e.append("claim %s cites a document of a class that cannot support it" % cid)
    return e


WHITESPACE = frozenset(
    "\t\n\x0b\x0c\r\x1c\x1d\x1e\x1f \x85\xa0\u1680\u2000\u2001\u2002\u2003"
    "\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
)


def evaluator_refusal(inp: dict, pack: dict) -> str | None:
    """The refusals of 01-profile-format.md section 12.4, for an input the schema accepts."""
    defs = {c["id"]: c for c in pack["claims"]}
    exception = pack["input_refusal"]["exception_claim"]
    for cid in sorted(inp["claims"]):
        v = inp["claims"][cid]["value"]
        d = defs[cid]
        if cid != exception and all(ch in WHITESPACE for ch in v):
            return "input_value_type"
        if d["value_type"] == "date" and not _calendar_date(v):
            return "input_value_type"
        if d["value_type"] == "integer_string":
            lo, hi = d["range"]
            if int(v) < lo or (hi is not None and int(v) > hi):
                return "input_value_type"
    if not _instant(inp["evaluation_clock"]):
        return "input_shape"
    if all(ch in WHITESPACE for ch in inp["subject"]["id"]):
        return "input_shape"
    pred = inp["predecessor"]
    if pred is not None:
        if inp["workflow"] not in pack["predecessor_workflows"]:
            return "input_shape"
        if not (_is_int(pred["snapshot_seq"]) and pred["snapshot_seq"] >= 1):
            return "input_shape"
        roles = pack["roles"]
        for name in [roles["date_claim"], *roles["lineage_date_claims"]]:
            if name in pred["claims"] and pred["claims"][name] != pred.get(name):
                return "input_shape"
    return None


def check_examples(root: Path, protocol_root: Path, catalog: dict) -> list[str]:
    errors: list[str] = []
    for asset in ASSET_TYPES:
        pdir = root / "profiles" / asset
        try:
            current = select_release(pdir)
            pack = load_file(pdir / current["version"] / "policy-pack.json")
            schema = load_file(pdir / current["version"] / "input.schema.json")
        except ProfileError as ex:
            errors.append("%s: %s" % (asset, ex))
            continue
        digest = current["policy_pack_sha256"]
        edir = root / "docs" / "design" / "examples" / asset
        files = sorted(edir.glob("*.json")) if edir.is_dir() else []
        if not files:
            errors.append("%s: no examples" % asset)
        for f in files:
            try:
                obj = load_file(f, allow_float=True)
            except ProfileError as ex:
                errors.append("%s: %s" % (f.name, ex))
                continue
            try:
                if isinstance(obj, dict) and "object_type" in obj:
                    errs = summary_errors(
                        obj, pack=pack, pack_digest=digest, catalog=catalog, protocol_root=protocol_root
                    )
                else:
                    errs = input_errors(obj, pack, schema)
            except (KeyError, TypeError, AttributeError, ValueError, IndexError) as ex:
                errs = ["malformed example: %s" % type(ex).__name__]
            errors += ["%s: %s" % (f.name, x) for x in errs]
    return errors


# ---------------------------------------------------------------- the rule vectors

VECTOR_CATEGORIES = ("pass", "boundary", "just_outside", "missing", "malformed", "adversarial")
VECTOR_FREE_KINDS = ("required_when_regression", "material_change_regression", "end_to_end")
SUPPORT_WORDS = ("asserted", "document_supported", "located", "consistent")
EVALUATOR_REFUSALS = ("input_value_type", "input_shape")


def _vector_errors(v, path: Path, packs: dict, releases: dict, schemas: dict | None, catalog_status) -> list[str]:
    e: list[str] = []
    if not isinstance(v, dict):
        return ["not an object"]
    fmt = v.get("vector_format")
    kind = path.parent.name
    if v.get("kind") != kind or v.get("id") != "%s.%s" % (kind, path.stem):
        e.append("the id and the kind do not follow the file name")
    if v.get("category") not in VECTOR_CATEGORIES:
        e.append("unknown category")
    if not (isinstance(v.get("description"), str) and v["description"].strip()):
        e.append("no description")
    if fmt == "loquitur.verdict_horizon_vector.v1":
        if set(v) != {"vector_format", "id", "kind", "category", "description", "input", "expected"}:
            return e + ["a horizon vector has other members than the defined ones"]
        inp, exp = v["input"], v["expected"]
        if not (
            isinstance(inp, dict)
            and set(inp) == {"issued_at", "effective_at", "horizon_days", "clock"}
            and _is_int(inp["horizon_days"])
            and inp["horizon_days"] >= 0
        ):
            e.append("the horizon input is malformed")
        if not (
            isinstance(exp, dict)
            and (
                exp == {"refusal": exp.get("refusal")}
                and isinstance(exp.get("refusal"), str)
                or set(exp) == {"refusal", "base", "stale_on", "state"}
                and exp["refusal"] is None
                and _calendar_date(exp["base"])
                and _calendar_date(exp["stale_on"])
                and exp["state"] in ("current", "stale")
            )
        ):
            e.append("the horizon expectation is malformed")
        return e
    if fmt != "loquitur.profile_rule_vector.v1":
        return e + ["unknown vector_format"]
    if set(v) != {
        "vector_format",
        "id",
        "kind",
        "category",
        "description",
        "profile",
        "members",
        "canonical_input",
        "expected",
    }:
        return e + ["a rule vector has other members than the defined ones"]
    prof = v["profile"]
    asset = prof.get("policy_id", "").rsplit(".", 1)[-1] if isinstance(prof, dict) else None
    if not (
        isinstance(prof, dict)
        and set(prof) == {"policy_id", "version", "policy_pack_sha256"}
        and asset in packs
        and (prof["version"], prof["policy_pack_sha256"]) in releases.get(asset, ())
    ):
        return e + ["profile does not name a release of the index with its digest"]
    pack = packs[asset][prof["version"]]
    members = v["members"]
    if not (_str_list(members, nonempty=True) and "canonical_input.json" in members):
        e.append("members is not a list of member names with canonical_input.json")
    exp = v["expected"]
    if not isinstance(exp, dict) or "refusal" not in exp:
        return e + ["expected is malformed"]
    if exp["refusal"] is not None:
        if set(exp) != {"refusal"} or not isinstance(exp["refusal"], str):
            e.append("an expected refusal has other members")
    else:
        keys = {"refusal", "rules", "rules_exhaustive", "claim_levels", "codes", "status"}
        if not (keys <= set(exp) <= keys | {"continuity_status", "parameter_set_changed"}):
            return e + ["expected has other members than the defined ones"]
        rule_ids = [r["id"] for r in pack["rules"]]
        rules = exp["rules"]
        if not (
            isinstance(rules, list)
            and all(
                isinstance(r, dict)
                and set(r) == {"rule_id", "result", "codes"}
                and r["rule_id"] in rule_ids
                and r["result"] in pack["summaries"]["rule_result"]
                and _str_list(r["codes"])
                for r in rules
            )
        ):
            e.append("expected rules are malformed")
        elif exp["rules_exhaustive"] is True and [r["rule_id"] for r in rules] != rule_ids:
            e.append("an exhaustive trace does not list every rule of the pack in its order")
        if not isinstance(exp["rules_exhaustive"], bool):
            e.append("rules_exhaustive is not a boolean")
        cl = exp["claim_levels"]
        claim_ids = {c["id"] for c in pack["claims"]}
        if not (isinstance(cl, dict) and set(cl) <= claim_ids and all(x in SUPPORT_WORDS for x in cl.values())):
            e.append("claim_levels are malformed")
        codes = exp["codes"]
        if not (_str_list(codes, nonempty=True) and codes == sorted(codes) and set(codes) <= ALLOWED_CODES):
            e.append("codes is not a sorted list of policy codes")
        elif exp["status"] != catalog_status(codes):
            e.append("status is not the status of the codes")
        if exp.get("continuity_status", "first") not in pack["summaries"]["continuity_status"]:
            e.append("continuity_status is not a word of the pack")
        if exp.get("parameter_set_changed", False) not in (True, False):
            e.append("parameter_set_changed is not a boolean")
    if schemas is not None:
        try:
            code = schema_refusal(schemas[asset][prof["version"]], v["canonical_input"])
        except ImportError:
            return e + ["jsonschema is not installed"]
        if code is not None and exp["refusal"] != code:
            e.append("the schema refuses the input with %s, the vector expects %r" % (code, exp["refusal"]))
        if code is None and exp["refusal"] is not None and exp["refusal"] not in EVALUATOR_REFUSALS:
            e.append("the schema accepts the input, and %s is not a refusal after the schema" % exp["refusal"])
        if code is None and exp["refusal"] is None and evaluator_refusal(v["canonical_input"], pack) is not None:
            e.append("the input is refused after the schema, the vector expects no refusal")
        if (
            code is None
            and exp["refusal"] is not None
            and evaluator_refusal(v["canonical_input"], pack) != exp["refusal"]
        ):
            e.append("the refusal after the schema is not the expected one")
    return e


def check_vectors(root: Path, *, validate: bool) -> list[str]:
    """Shape, distinct ids, the release each vector names, coverage of the categories, and (with `validate`) the
    input schema of the release (01-profile-format.md section 15). The vectors are not evaluated here."""
    errors: list[str] = []
    vdir = root / "tests" / "rule-vectors"
    files = sorted(vdir.glob("*/*.json")) if vdir.is_dir() else []
    if not files:
        return ["tests/rule-vectors holds no vector"]
    packs: dict = {}
    releases: dict = {}
    schemas: dict | None = {} if validate else None
    for asset in ASSET_TYPES:
        try:
            index = load_file(root / "profiles" / asset / "index.json")
            for x in index["releases"]:
                releases.setdefault(asset, set()).add((x["version"], x["policy_pack_sha256"]))
                packs.setdefault(asset, {})[x["version"]] = load_file(
                    root / "profiles" / asset / x["version"] / "policy-pack.json"
                )
                if schemas is not None:
                    schemas.setdefault(asset, {})[x["version"]] = load_file(
                        root / "profiles" / asset / x["version"] / "input.schema.json"
                    )
        except (ProfileError, KeyError, TypeError) as ex:
            errors.append("vectors: the release of %s cannot be read: %s" % (asset, ex))
    severity = {
        c: s
        for c, s in (
            ("REQUIRED_CLAIMS_PRESENT", "info"),
            ("REQUIRED_EVIDENCE_PRESENT", "info"),
            ("FRESHNESS_OK", "info"),
            ("FRESHNESS_WARNING", "warn"),
            ("MARK_STALE", "warn"),
            ("MARK_ASOF_UNPARSEABLE", "warn"),
            ("MATERIAL_CHANGE_DETECTED", "warn"),
            ("POLICY_BUNDLE_EXTRA_FILES", "warn"),
        )
    }

    def status(codes):
        return STATUS_OF[max((severity.get(c, "review") for c in codes), key=SEVERITY_ORDER.index)]

    ids = set()
    coverage: dict[str, set] = {}
    for f in files:
        name = "%s/%s" % (f.parent.name, f.name)
        try:
            v = load_file(f)
        except ProfileError as ex:
            errors.append("%s: %s" % (name, ex))
            continue
        try:
            errs = _vector_errors(v, f, packs, releases, schemas, status)
        except (KeyError, TypeError, AttributeError, ValueError, IndexError) as ex:
            errs = ["malformed vector: %s" % type(ex).__name__]
        errors += ["%s: %s" % (name, x) for x in errs]
        if isinstance(v, dict):
            if v.get("id") in ids:
                errors.append("%s: the id is used twice" % name)
            ids.add(v.get("id"))
            coverage.setdefault(f.parent.name, set()).add(v.get("category"))
    for kind, cats in sorted(coverage.items()):
        if kind not in VECTOR_FREE_KINDS and set(VECTOR_CATEGORIES) - cats:
            errors.append("vectors of %s lack the categories %s" % (kind, sorted(set(VECTOR_CATEGORIES) - cats)))
    return errors


# ---------------------------------------------------------------- the lock and the base


def check_lock(root: Path, assets=ASSET_TYPES) -> list[str]:
    """The released digests are locked in tests/digests.lock.json: a release listed there cannot change a digest or a
    status, and cannot disappear, even if an attacker recomputes every digest in the release files. The lock is a file
    of the same tree, so a change that also rewrites it passes here; check_against_base compares with a base commit."""
    errors: list[str] = []
    try:
        lock = load_file(root / "tests" / "digests.lock.json")
        if not isinstance(lock, dict) or sorted(lock) != sorted(ASSET_TYPES):
            return ["the lock does not list the two profiles"]
        for asset in assets:
            index = load_file(root / "profiles" / asset / "index.json")
            entries = {x["version"]: x for x in index["releases"]}
            for version, want in lock[asset].items():
                e = entries.get(version)
                if e is None:
                    errors.append("%s %s is in the lock but not in the index" % (asset, version))
                    continue
                if [e.get("evidence_model_sha256"), e.get("policy_pack_sha256")] != want["digests"]:
                    errors.append("%s %s: digests differ from the lock" % (asset, version))
                if e.get("status") != want["status"]:
                    errors.append("%s %s: status differs from the lock" % (asset, version))
            for version in entries:
                if version not in lock[asset]:
                    errors.append("%s %s is in the index but not in the lock" % (asset, version))
    except ProfileError as ex:
        errors.append("lock: %s" % ex)
    except (KeyError, TypeError, AttributeError) as ex:
        errors.append("lock or index malformed: %s" % type(ex).__name__)
    return errors


def _git_show(root: Path, ref: str, path: str) -> bytes | None:
    """The bytes of `path` at commit `ref`, or None when the file does not exist there."""
    p = subprocess.run(["git", "-C", str(root), "cat-file", "-e", "%s:%s" % (ref, path)], capture_output=True)
    if p.returncode != 0:
        return None
    return subprocess.run(
        ["git", "-C", str(root), "show", "%s:%s" % (ref, path)], capture_output=True, check=True
    ).stdout


def check_against_base(root: Path, base: str, assets=ASSET_TYPES) -> list[str]:
    """The releases of commit `base` are unchanged in the tree at `root`: the lock in this tree cannot vouch for
    itself, because a change can rewrite a released file, every digest and the lock together. Every release the
    base lock lists keeps its pack, model and input schema bytes, its lock digests and its index digests. Its status
    keeps the base value, or moves from current to superseded when a later release is added. New releases may be
    added. A release of the base may leave the lock only into profiles/retired.json, with the same digests, and the
    retired list of the base only grows (01-profile-format.md section 16)."""
    errors: list[str] = []
    try:
        subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", base + "^{commit}"],
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return ["base %s is not a commit of this repository" % base]
    try:
        raw = _git_show(root, base, "tests/digests.lock.json")
        if raw is None:
            return []
        old_lock = load_strict(raw)
        new_lock = load_file(root / "tests" / "digests.lock.json")
        old_retired_raw = _git_show(root, base, "profiles/retired.json")
        old_retired = load_strict(old_retired_raw).get("retired", []) if old_retired_raw is not None else []
        try:
            new_retired = load_retired(root)
        except ProfileError as ex:
            errors.append("retired list: %s" % ex)
            new_retired = []
        for x in old_retired:
            if x not in new_retired:
                errors.append(
                    "the retired entry %s %s of %s is gone or changed" % (x.get("policy_id"), x.get("label"), base)
                )
        for asset in assets:
            old, new = old_lock.get(asset, {}), new_lock.get(asset, {})
            for version, want in old.items():
                got = new.get(version)
                if got is None:
                    digests = want.get("digests") or [None, None]
                    if not any(
                        r.get("policy_id") == "loquitur.policy." + asset
                        and r.get("label") == version
                        and [r.get("evidence_model_sha256"), r.get("policy_pack_sha256")] == digests
                        for r in new_retired
                    ):
                        errors.append(
                            "%s %s: the release of %s is gone from the lock and is not retired" % (asset, version, base)
                        )
                    continue
                if got.get("digests") != want.get("digests"):
                    errors.append("%s %s: the lock digests differ from %s" % (asset, version, base))
                later = [v for v in new if v not in old]
                if got.get("status") != want.get("status") and not (
                    want.get("status") == "current" and got.get("status") == "superseded" and later
                ):
                    errors.append(
                        "%s %s: the status moved from %s to %s"
                        % (asset, version, want.get("status"), got.get("status"))
                    )
                for name in ("policy-pack.json", "evidence-model.md", "input.schema.json"):
                    path = "profiles/%s/%s/%s" % (asset, version, name)
                    before = _git_show(root, base, path)
                    try:
                        now = (root / path).read_bytes()
                    except OSError:
                        now = None
                    if before != now:
                        errors.append("%s differs from %s" % (path, base))
                old_index = _git_show(root, base, "profiles/%s/index.json" % asset)
                if old_index is not None:
                    before_entry = [
                        x for x in load_strict(old_index).get("releases", []) if x.get("version") == version
                    ]
                    now_entry = [
                        x
                        for x in load_file(root / "profiles" / asset / "index.json").get("releases", [])
                        if x.get("version") == version
                    ]
                    keys = ("policy_pack_sha256", "evidence_model_sha256")
                    if [[e.get(k) for k in keys] for e in before_entry] != [
                        [e.get(k) for k in keys] for e in now_entry
                    ]:
                        errors.append("%s %s: the index digests differ from %s" % (asset, version, base))
    except ProfileError as ex:
        errors.append("base comparison: %s" % ex)
    except (OSError, subprocess.CalledProcessError, KeyError, TypeError, AttributeError) as ex:
        errors.append("base comparison failed: %s" % type(ex).__name__)
    return errors


def check_repo(root: Path, protocol_root: Path | None) -> list[str]:
    errors: list[str] = []
    catalog = None
    if protocol_root is not None:
        try:
            catalog = load_catalog(protocol_root)
        except ProfileError as ex:
            errors.append("catalog: %s" % ex)
    try:
        load_retired(root)
    except ProfileError as ex:
        errors.append("retired: %s" % ex)
    for asset in ASSET_TYPES:
        errors += check_profile(root / "profiles" / asset, catalog=catalog)
    errors += check_lock(root)
    errors += check_vectors(root, validate=protocol_root is not None)
    if protocol_root is not None and catalog is not None:
        errors += check_examples(root, protocol_root, catalog)
    return errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--protocol", help="checkout of loquitur-protocol at tag v0.1.1 (catalog and schemas)")
    ap.add_argument(
        "--no-examples", action="store_true", help="skip the catalog and the examples (they need --protocol)"
    )
    ap.add_argument(
        "--base", help="a commit whose releases must be unchanged here (a pull request's base, the last tag)"
    )
    ap.add_argument("--print-input-schema", metavar="PACK", help="print the input schema a pack gives, and stop")
    args = ap.parse_args(argv)
    if args.print_input_schema:
        try:
            pack = load_file(Path(args.print_input_schema))
            print(json.dumps(build_input_schema(pack), indent=2))
        except (ProfileError, KeyError, TypeError) as ex:
            print("error: %s" % ex, file=sys.stderr)
            return 1
        return 0
    if not args.protocol and not args.no_examples:
        print("error: --protocol is needed to check the examples; pass --no-examples to skip them", file=sys.stderr)
        return 2
    errors = check_repo(Path(args.root), Path(args.protocol) if args.protocol else None)
    if args.base:
        errors += check_against_base(Path(args.root), args.base)
    for x in errors:
        print("FAIL", x)
    print("failures: %d" % len(errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

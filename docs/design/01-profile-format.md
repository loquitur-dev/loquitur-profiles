# 01. Profile format

Status: design document of the reference profiles (preview). It describes the design; the release files under
`profiles/` are what a receipt cites. This text describes the second pack format, `loquitur.policy_pack.v2`, which
every release of this repository uses.

Preview: this is a reference profile, released in preview while the protocol is in preview Alpha. The releases are
labelled `1.0.0-preview.N` (`1.0.0-preview.3` for the current release of `fund_nav`, `1.0.0-preview.2` for that of
`property`): a preview label, not a validated version. A receipt cites the major number, `1`, as `policy_version`, an
integer of at least 1. The bare version `1.0.0` is reserved for the release that has passed validation. The label does
not mean that the rules are stable or final, and the profile is not an endorsed or industry rulebook. Every number in a
pack states its basis (section 9); a number marked `example_without_source` is an **example parameter**: not an industry
standard and not advice.

## 0. Terms

In this repository "profile" means only the **vertical rulebook** of an asset type: a pair of
documents, the **evidence model** (what an issuer claims, what supports each claim, when evidence is
stale, when sources conflict, what counts as a material change) and the **policy pack** (the
machine-readable rules that apply it). The other uses of the word in the 0.1.0 specification are
written in full: *conformance profile* (the corpus), *capability profile* (`profile_id` of the
cryptographic capabilities) and *disclosure profile* (`registry_entry.disclosure_profile`).

A profile has **releases**. A release is immutable. The policy pack of a release is what a receipt
cites by `policy_pack_sha256`.

Normative words: "must", "never" and "is refused" are requirements on every evaluator of these packs; "may" is a
permission. A **refusal** means that the producer writes no bundle: it is not a verdict and cites no reason code.

## 1. What the 0.1.0 specification fixes, and what it leaves to a profile

| Member | Where | Form | Fixed by the specification |
| --- | --- | --- | --- |
| `policy_id` | receipt, verification summary, registry entry | free string, not empty | compared by exact equality between entry and receipt (`registry-link.md` §3) |
| `policy_version` | registry entry | string `MAJOR.MINOR.PATCH[-label]` | only `MAJOR` is compared |
| `policy_version` | receipt, verification summary | integer, at least 1 | equals the entry's `MAJOR`, as decimal text |
| `policy_pack_sha256` | receipt, verification summary | `sha256:<64 hex>` or null | **opaque**: "the specification defines no policy pack" (`document-contracts.md` §8) |
| `values.*.profile` | registered vocabularies | not empty string, or null | nothing else: no grammar |

Three consequences shape everything below.

1. The registry entry carries no pack digest, and the link check does not compare the receipt's.
   An entry that says `policy_version` `1.2.0` is matched to its receipt on `MAJOR` alone. The only
   exact binding to a pack is the receipt's `policy_pack_sha256`, inside the private bundle.
   A public reader therefore needs a **public release index** to go from `(policy_id, policy_version)`
   to a digest (section 5). This is recorded as gap G-01 and G-02 in `spec-gaps.md`.
2. A receipt integer `policy_version` is at least 1, so **no release of a profile can have `MAJOR` 0**: a `0.x.y`
   release could never give a valid receipt under protocol 0.1. Releases that are not yet validated are therefore
   labelled `1.0.0-preview.N` (section 3); the entry's pattern admits the label and the link compares `MAJOR`.
3. The verdict is a function of the reason codes cited (`verdict-grounds.md`, VG-3: equality with
   the maximum severity). A pack cannot say "this rule gives WARN"; it can only say "this rule cites
   code C", and the verdict follows from the severity the catalog gives C.

## 2. Identifiers

| Identifier | Grammar | Example | Used as |
| --- | --- | --- | --- |
| profile id | `^loquitur\.profile\.[a-z0-9][a-z0-9_]{0,63}$` | `loquitur.profile.fund_nav` | `values.*.profile` in the registered vocabularies |
| policy id | `^loquitur\.policy\.[a-z0-9][a-z0-9_]{0,63}$` | `loquitur.policy.fund_nav` | `policy_id` of receipt, summary and registry entry |
| release version | `MAJOR.MINOR.PATCH` or `MAJOR.MINOR.PATCH-preview.N`, no leading zeros, `MAJOR >= 1`, `N >= 1` | `1.0.0-preview.1` | entry `policy_version`; receipt `policy_version` is `MAJOR` |
| document id | `loquitur.<name>.v<N>` | `loquitur.policy_pack.v2` | `schema_version` of the profile documents |
| parameter set id | `^[a-z][a-z0-9_]{0,47}$` | `quarterly_reporting` | `parameter_sets[].id`, `parameter_set` of the canonical input |
| parameter name | `^[a-z][a-z0-9_]{0,63}_(days\|bps\|points)$` | `rent_roll_fresh_days` | `parameters`, and every place a pack cites a number |
| source id | `^[a-z0-9][a-z0-9_]{0,63}$` | `aifmd_dr_231_2013_art74_2` | `sources[].id` |

- The tail of a profile id and of a policy id is the **asset type** the profile defines
  (`fund_nav`, `property`). One profile per asset type. Both workflows of an asset type belong to its
  profile, and so does the asset type value itself: all six registered values (two asset types, four
  workflows) name the same two profile ids.
- The two ids map to each other by replacing `profile` with `policy`. They are separate strings
  because they name different things: the profile is the pair of documents, the policy is the pack
  lineage a receipt cites. A policy id never carries a version: the version has its own members, and
  an id such as `loquitur.fund_nav.v1` (the informative example in `registry_entry.schema.json`)
  would repeat `MAJOR` in a second place that can disagree with the first.
- Neither id carries personal data (`registry-entry.md` §3), and both are lower-case ASCII, because the
  entry comparison is by exact code units. A parameter set id, a parameter name and a source id are compared by
  bytes too; their grammars admit no upper case, so no two spellings of one id exist.
- A parameter set id names the **basis** of the numbers (a reporting cadence, a category of fund), never an issuer,
  a client, a counterparty, a country of a project or a working name: from protocol 0.2 it can appear in public
  (section 9.6). It never names an authority as if the authority approved the set (`money_market`, not a name built
  on the authority's name); the authority is in `sources`.
- The `loquitur.` namespace is reserved for profiles in this repository. A third party's own policy
  uses its own prefix and needs no registration, since `policy_id` is a free string. It does not
  appear as a `values.*.profile`, which names the profile that *defines* a registered value.
- `reason_code_vocabulary_version` stays `loquitur.reason_codes.v1`; a pack pins the catalog version
  it was written against (section 4).

### Registering a profile (follow-up, not done here)

Naming the profile of a value whose profile is `null` is a **patch** release of that vocabulary
(`verification-vocabularies.md` §9): `asset_type` and `workflow` go from `1.0.0` to `1.0.1` with
`profile` filled in. It is a `vocabulary-registration`, approved by protocol governance, and it
changes no schema, no closed vocabulary and no rule. This is the answer to "no schema change to add
a profile". It changes corpus files of `loquitur-protocol`, so it belongs to the release 0.2 mint and is
a registration made in `loquitur-protocol`, listed in `spec-gaps.md` as R-01. Under protocol 0.1.0 a verifier holds `profile: null` and
works unchanged: the profile id is documentation, never an input to a check.

## 3. Versioning

| Part | Changes when | Digest of the pack |
| --- | --- | --- |
| `MAJOR` | any change that can alter the reason codes, or the verdict, that the pack gives to a bundle it already evaluated; any change to the required claims or the shape of the canonical input | changes |
| `MINOR` | additions that cannot alter the result for an existing valid bundle: a new optional document class, a new recommended claim, a new informative member of a summary | changes |
| `PATCH` | editorial correction with identical evaluation: wording, examples, typos, fixing a mismatch between evidence model and pack that does not change what is evaluated | changes if the evidence model text changes (see section 4), otherwise identical |
| `-preview.N` | any change before validation; `N` grows by one with each preview release of a profile | changes |

Rules:

1. A release is immutable. A published `(policy_id, version)` is never reused for different bytes.
2. Two releases of one profile never share a digest unless they are the same release.
3. `MAJOR` is the only part a machine compares between entry and receipt. `MINOR`, `PATCH` and the label are for
   readers and for the release index. A relying party that needs exactness uses the digest.
4. **Labels.** A release labelled `-preview.N` is indexed like any other release. Its precedence is that of
   Semantic Versioning 2.0.0 §11: `1.0.0-preview.1` < `1.0.0-preview.2` < `1.0.0`; preview numbers compare as
   integers. No other label is ever indexed: a `-draft.N` (or any other label) may be issued by a careless issuer,
   but the index has no digest for it, so the mapping of section 5 fails visibly. `tools/profilecheck.py` and the
   producer refuse any other label.
5. **The bare `MAJOR.MINOR.PATCH` of a preview series** (`1.0.0` after `1.0.0-preview.N`) is the gate of validation:
   it is added only after the conditions of validation are met, never as a rename of a preview.
6. **Retired labels.** A label that was used for draft content that was never published, and that is removed from
   the index before any publication, is listed with its digests in `profiles/retired.json` (section 16). No release
   may have a retired digest. A retired label is not a released version, so rule 1 does not cover it. A retired
   preview label is not given to another release of the same profile; only the bare `1.0.0` is used again, with
   other bytes, for the validated release.
7. A policy id never changes. A fork of the rules for a different purpose is a new profile, not a new id
   for the same asset type, and none is planned.

Under these rules two previews of one profile have the same `MAJOR`, so the link of an entry to its receipt does
not tell them apart. Exactness comes from the receipt's digest (section 5), and from protocol 0.2 from the digest and
the parameter set id in the entry (section 9.6).

## 4. The policy pack: serialization and digest

### 4.1 Files of a release

```text
profiles/<asset_type>/<version>/
    evidence-model.md      human-readable; the meaning and the reasons
    policy-pack.json       machine-readable; the rules; this is what is hashed
    input.schema.json      JSON Schema of the canonical input; pinned by the pack (section 12)
    release.json           release descriptor; NOT hashed; changes after publication
    MIGRATION.md           what changed from the release before, or from the retired draft
profiles/<asset_type>/index.json   public release index (section 5)
profiles/retired.json              retired labels and their digests (section 16)
docs/design/examples/<asset_type>/ synthetic data, never real names or figures
tests/rule-vectors/                rule vectors (section 15)
```

This is the layout of the releases. `release.json` and `index.json` carry the publication status; the
pack and the evidence model do not, because they are hashed and a status that changes would force a new
release. The status is one of two statements, and `tools/profilecheck.py` refuses any other:
`Not published: kept in a local repository.` while the repository is kept locally, and
`Published at https://github.com/loquitur-dev/loquitur-profiles` once it is public.

### 4.2 What is hashed

```text
policy_pack_sha256  = "sha256:" || lowercase-hex( SHA-256( JCS( policy-pack.json ) ) )
input_schema_sha256 = "sha256:" || lowercase-hex( SHA-256( JCS( input.schema.json ) ) )
```

- `JCS` is RFC 8785, the only canonical form the protocol defines
  (`canonicalization-and-hashing.md` §1). No domain prefix, like the manifest, P1 and receipt digests.
- The pack and the schema are read under the protocol's input strictness (`canonicalization-and-hashing.md` §6):
  no duplicate member names, no integer outside the safe range, finite numbers, Unicode scalar values,
  nesting depth at most 64. `tools/profilecheck.py` checks the depth before it parses a file.
- **The pack contains no floating-point number.** Every number is an integer: days, basis points, points. Amounts
  and ratios in the canonical input are decimal strings. Evaluation uses exact integer arithmetic (section 10),
  never binary floating point and never a decimal context with a limited precision. This keeps the digest
  independent of float formatting and keeps two independent evaluators in agreement.
- The pack contains no timestamp, author, or status. Those change without changing the rules and
  belong in `release.json`.
- The pack pins the input schema by `input_contract.input_schema_sha256`; the receipt pins the pack, so it pins the
  schema too.

### 4.3 Binding the human-readable half

The pack carries `evidence_model_sha256`: SHA-256 of the **raw bytes** of `evidence-model.md`, as
`sha256:<hex>` (the raw-bytes convention the manifest uses for files). Because the pack is hashed,
the receipt's `policy_pack_sha256` pins the exact evidence model text too. A reader who has the
receipt and the release can check both halves: pack by JCS digest, model by byte digest.

For the bytes to be reproducible: UTF-8 without BOM, LF line endings, final newline, and a
`.gitattributes` entry that stops a Windows checkout from rewriting line endings. The repository's
`.gitattributes` forces LF for `*.md`, `*.json` and `*.sha256`.

Consequence: any change to the evidence model text changes the pack digest. That is intended
(the text is part of what a receipt cites), and it means even a `PATCH` that edits the evidence model
produces a new digest. The release index records it.

### 4.4 Members of the policy pack (shape, not content)

| Member | Meaning |
| --- | --- |
| `schema_version` | `loquitur.policy_pack.v2` |
| `profile_id`, `policy_id`, `version`, `asset_type`, `workflows` | identity; `version` must equal the release directory |
| `reason_code_vocabulary_version`, `reason_code_catalog_version` | `loquitur.reason_codes.v1` and the catalog version the pack was written against (`2.0.0`); every code the pack names is checked against it |
| `evidence_model_sha256` | binding of section 4.3 |
| `input_contract` | the canonical input the pack reads: its `schema_version`, the digest of its JSON Schema (`input_schema_sha256`), the subject schemes, the members of the input, of the predecessor and of a support entry, the technical limits, and the table of cadastral jurisdictions (section 13) |
| `sources` | the sources the numbers of the pack cite (section 9.2) |
| `parameters` | every parameter name the pack uses, with its unit, the claim that keys it (or `null`) and its meaning; no number (section 9.1) |
| `parameter_sets` | the named sets of numbers; each gives every parameter a value and a basis (section 9.1) |
| `verdict_horizon` | the parameter that gives the freshness horizon of a verdict, computed outside the run (section 14) |
| `claims` | claim types: id, value type, key flag, which document classes may support it, its conditions (`required_when`), and for some types `values`, `range` or `nonnegative` |
| `document_classes` | classes: id, the workflows that require or recommend it, its conditions (`required_when`), its date rules (`date_rules`) and its freshness parameters (`freshness`) |
| `preview_notice`, `parameters_notice` | the reference-preview statement and the basis statement (section 9.5) |
| `support_levels`, `required_support_level` | the four levels and the minimum for a key claim |
| `inventory_exempt` | member names exempt from the inventory rule |
| `material_change`, `method_bound_by`, `identity_claim`, `mark_claim` | inputs of the material change, method binding and lineage rules; a move in `material_change.moves` names its claim, its parameter and its `measure`: `bps_of_predecessor` (basis points of the predecessor value) or `difference` (the absolute difference, in points of the claim's own basis points) |
| `value_types` | the value types a claim can have (`string`, `date`, `currency`, `decimal`, `integer_string`, `enum`) and the form each accepts (section 10.1) |
| `input_refusal` | the refusal code for a value that is not of its type (`input_value_type`), and the one claim whose value outside its list is a finding of a rule instead |
| `roles` | the claims the rules read by role: the date claim, the method claim, the frequency claim (`null` when the profile has none) and the lineage date claims |
| `reconciliation` | the claims of the reconciliation rule and when it applies, or `null` when the profile has no such rule |
| `predecessor_workflows` | the workflows whose input carries a predecessor; in any other workflow a predecessor is refused |
| `class_precedence` | how a class that is required in a run and recommended in its workflow is read (`required_over_recommended`) |
| `freshness_rules` | what a freshness result needs (`ok_requires_banded_document`) and what a missing band key means (`no_band`) |
| `agreement` | when two values agree: decimals within half a unit in the last place of the coarser one, other values when equal; the rules this applies to |
| `rules` | the rules: id, name, kind, workflows, the data of its kind, and for each outcome the exact reason codes it cites |
| `summaries` | how the coverage, change and lineage summaries are filled: status words, continuity words, the members of the materiality objects |

`tools/profilecheck.py` refuses a pack that lacks a member of this table or has a member that is not in it.

A rule is data of a **closed set of fifteen kinds**: `required_claims`, `date_coherence`,
`required_evidence`, `support_level`, `method_binding`, `source_conflicts`, `reconciliation`, `freshness`,
`inventory`, `lineage`, `material_change`, `part_of_whole`, `ratio_consistency`, `conditional_exclusion` and
`claim_conflict`. Section 11 fixes the semantics of each. The set is `RULE_KINDS` in `tools/profilecheck.py`; a
rule of any other kind is refused. There is no expression language and no script in a pack. A producer or a
verifier implements each kind once; a new profile reuses them. This is deliberate: a pack that could compute
anything could not be read by a verifier as a policy.

### 4.5 Human-readable and machine-readable, side by side

| | Evidence model | Policy pack |
| --- | --- | --- |
| Audience | reviewer, relying party, regulator | producer, verifier |
| Says | what each claim means, why a rule exists, why each number has its value, what a code stands for here, limits | which claim, which class, which number, which code |
| Authority | meaning and intent | evaluation |
| If they disagree | the release is defective; a corrected release is issued; the old digest stays valid for old receipts | same |

Every claim, class, rule, parameter, parameter set and source id of the pack appears in the evidence model as a
literal string, in backticks. `tools/profilecheck.py` checks that each id is there; it is a coarse check that does
not replace reading the two side by side. The evidence model also gives, for each parameter set, the table of
names, values, bases and sources (section 9.5).

## 5. The public release index

`profiles/<asset_type>/index.json` lists every released version of a profile:

```json
{
  "schema_version": "loquitur.profile_index.v1",
  "profile_id": "loquitur.profile.fund_nav",
  "policy_id": "loquitur.policy.fund_nav",
  "note": "Released as a reference preview while the protocol is in preview Alpha. ...",
  "publication": "Not published: kept in a local repository.",
  "releases": [
    {
      "version": "1.0.0-preview.1",
      "policy_pack_sha256": "sha256:...",
      "evidence_model_sha256": "sha256:...",
      "status": "current",
      "supersedes": null
    }
  ]
}
```

`publication` is one of the two statements of section 4.1. `status` is `current`, `superseded` or `withdrawn`. `withdrawn` means a defect was found; the
release stays in the index with its digest (an entry that cites it cannot be withdrawn), and the
reason is in `release.json`. The entries are in ascending precedence (section 3, rule 4). The index is the answer
to "which pack produced this receipt":

1. From a registry entry: `policy_id` gives the profile and `policy_version` its `MAJOR`, and no more.
   The link check compares `policy_version` on `MAJOR` only (`registry-link.md` §3), so an entry citing
   `1.0.0-preview.2` links with a receipt produced under `1.0.0-preview.1`: the entry alone cannot say which
   release ran (`spec-gaps.md` G-01). The exact release comes from the receipt, step 2.
2. From a receipt: `policy_pack_sha256` is looked up in the index; the release gives `policy_version`;
   its `MAJOR` must equal the receipt's integer. A digest listed in `profiles/retired.json` is a retired draft,
   not a release.
3. From a bundle that embeds the pack (section 6): hash the member and compare. The parameter set that ran is the
   `parameter_set` of the bundle's `canonical_input.json` (section 9.4).

## 6. Where the pack lives at verification time

- **Recommended to the producer:** the bundle carries the pack as a declared member
  (`policy/policy-pack.json`), and the receipt's `policy_pack_sha256` is the JCS digest of that member.
  The bundle then explains itself and an offline replay needs nothing else but the release's input schema, whose
  digest the pack pins. The member is private to the bundle like any other; the pack itself is public and may be
  published separately.
- The profile never selects what a verifier holds. As with vocabularies (`verification-vocabularies.md`
  §8), policy comes from the operator, never from the input. A pack inside a bundle is evidence of
  what was applied; whether to trust it is decided against the index.
- **Reserved bundle member names.** `document_index.json`, `claims_openings.json` and everything under
  `attestations/` are reserved for a later bundle version and give `OFFLINE_REVIEW` in 0.1.
  The evidence index of a profile therefore lives **inside `canonical_input.json`**, not in a member
  with a reserved name.
- The canonical input is committed whole. Under these profiles `p1.json` carries no `ik`, so `ih` covers
  everything the pack reads. The list of documents lives in the `documents` map of
  `canonical_input.json`; there is no separate evidence-set descriptor.

## 7. Evaluation contract (what any evaluator must do)

1. Read the canonical input and the manifest; read the pack for the claimed `(policy_id, version)` and the input
   schema whose JCS digest equals `input_contract.input_schema_sha256`. A schema of any other digest is never used.
2. Validate the canonical input against the input schema, then apply the checks the schema cannot express
   (section 12.4). A violation is a refusal with the stable code of section 12.3; no rule runs.
3. Select the parameter set named by `parameter_set` (section 9.4). Every number a rule uses comes from that set.
4. Take the **evaluation clock** from the canonical input (`evaluation_clock`), which must equal the
   receipt's `verified_at`; the summary records it as `policy_checks.evaluation_clock_iso`. A later replay
   uses that recorded instant, never the current time.
5. Apply each rule of the workflow in the order of section 11.1. Each rule yields a result
   (`pass`, `warn`, `review`, `not_applicable`) and zero or more codes. The trace keeps the order of the pack.
6. The cited codes are the **set** of codes of all rules, plus the codes the verifier layers add
   (`INTEGRITY_*`, `OFFLINE_*`, `VOCABULARY_*`, and `AUTHORIZATION_*` only where trust material was
   evaluated; the producer evaluates no trust registry and cites none). A pack never raises a code of
   those categories, and policy-level examples cite none of `AUTHORIZATION_*`. No code appears twice.
   A producer that publishes an object whose `asset_type` or `workflow` the vocabulary it holds does not register
   cites `VOCABULARY_VALUE_UNKNOWN`, with a context that names the member, the value and the vocabulary held
   (`reason-codes.md` section 11 of the protocol), so the object is a review; it never publishes such an object as
   a pass.
7. The status follows from the maximum severity (VG-3). A `pass` needs an `info` code (VG-4); the
   pack's `info` codes are the affirmative grounds when every condition holds.
8. The rule trace (`policy_checks.rules`) lists every rule with its result and codes. It is what lets a
   reader see which rule raised which code.
9. No rule raises a code for a claim another rule has already reported missing. Missing claims do not
   cascade into support, reconciliation, ratio or conflict findings: a rule with a missing operand is
   `not_applicable` and cites nothing, and the missing claim has already made the result `review` through the
   required-claims rule.
10. Evaluation is a pure function of the inputs above. It uses no network, no clock other than the
    recorded one, no model and no data outside the bundle and the release (no exchange rate, no index, no table
    of conversions).

## 8. What a producer of bundles relies on

A reference producer of bundles exists as a separate repository, `loquitur-producer`, which is to be
published with this repository or after it. Any producer that evaluates these profiles relies on the
following.

1. One policy id per asset type, for both of its workflows; the workflow is already in the entry.
2. The bundle is recommended to carry the pack as `policy/policy-pack.json` (section 6); the inventory
   rule exempts that member.
3. The canonical input is valid against the release's `input.schema.json` (section 12), and has the meaning of
   `02-evidence-model-fund-nav.md` section 3 (and of `03-evidence-model-property.md` for `property`).
4. The summaries' open members are filled as section 7 of the evidence model sets out.
5. The evaluation clock equals the receipt's `verified_at` (section 7).
6. The rule kinds are the closed set of section 4.4, named by the `kind` of each rule in the pack.
7. The pack carries its format as `schema_version` (`loquitur.policy_pack.v2`), the asset type and the
   workflows it serves.
8. The receipt is unchanged in shape: the parameter set is bound by the canonical input, not by a new member
   (section 9.6).

The rules of a profile have **one implementation** today: the reference producer (Python). The verifiers
(`loquitur-verify` and the TypeScript verifier) do not rerun the rules of a profile. The rule vectors of section 15
are written for a second, independent evaluator (planned in TypeScript after protocol 0.2): they refer to no Python
structure, the arithmetic is defined on integers, the expressions are ASCII and the input schema uses a portable
subset of JSON Schema. Until that evaluator exists the statement is "evaluated by one implementation, with public
vectors".

## 9. Parameter sets

### 9.1 Shape in the pack

Three members hold every number of a pack's rules:

```json
{
  "sources": [
    {
      "id": "aifmd_dr_231_2013_art74_2",
      "title": "Commission Delegated Regulation (EU) No 231/2013",
      "locator": "Article 74(2)",
      "url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32013R0231",
      "nature": "regulation",
      "jurisdiction": "EU",
      "consulted": "2026-11-19",
      "confirmed": true
    }
  ],
  "parameters": {
    "valuation_report_fresh_days": {
      "unit": "days",
      "keyed_by": null,
      "meaning": "age of the valuation report up to which it is fresh"
    }
  },
  "parameter_sets": [
    {
      "id": "quarterly_reporting",
      "title": "Annual valuation cycle, quarterly reporting",
      "values": {
        "valuation_report_fresh_days": {
          "value": 365,
          "basis": { "kind": "sourced", "sources": ["aifmd_dr_231_2013_art74_2"] }
        }
      }
    }
  ]
}
```

Rules of shape, all checked by `tools/profilecheck.py`:

1. `parameters` declares **every** parameter name once, with `unit` (closed list: `days`, `bps`, `points`),
   `keyed_by` (`null` or the id of a claim of type `enum`) and `meaning` (a short English phrase). It holds no number.
   The suffix of the name agrees with the unit (`_days` with `days`, `_bps` with `bps`, `_points` with `points`).
2. Each set of `parameter_sets` has in `values` **exactly** the names of `parameters`: none missing, none more.
   There is no default value outside the sets.
3. A parameter with `keyed_by: null` has `{"value", "basis"}`. A parameter with `keyed_by` has
   `{"by_key": {"<enum value>": {"value", "basis"}, ...}}` with **every** value of the enum as a key and no other key.
   When the keying claim is missing in a run, the parameter has no value in that run, and a rule that needs it
   behaves as a missing band key (section 11.9: it contributes to no positive result; the missing claim is reported
   by the required-claims rule).
4. `value` is a JSON integer with `0 <= value <= 100000` (a technical limit: 100000 days is about 274 years, and
   every number of domain read so far is below it). No fraction anywhere in a pack.
5. `basis.kind` is one of four values, and the basis has exactly the members listed:
   - `sourced`: `sources` (not empty). The number appears in each listed source for the same quantity. At least one
     listed source is `confirmed: true`.
   - `derived`: `rule` (a short English sentence saying how the number follows) and either `sources` (not empty)
     or `from_parameters` (not empty: names of other parameters of the same set and key, from which the number is
     derived by `rule`). A derivation never names itself, and the derivations of a set have no cycle.
   - `analogy`: `sources` (not empty) and `note` (a short English sentence saying which different quantity the
     source measures).
   - `example_without_source`: no other member.
6. `sources[]`: `id` (grammar of section 2, distinct), `title`, `locator`, `url` (`https://`), `nature`
   (`regulation`, `authority_guidance`, `standard`, `industry_practice`), `jurisdiction` (an ISO 3166-1 alpha-2
   code, `EU` or `global`), `consulted` (a calendar date), `confirmed` (`true` only when the number was read in the
   primary text). Every source is cited by at least one value; a value cites only sources of the list.
7. Numbers elsewhere in the pack are cited **by name**: `document_classes[].freshness` is
   `{"fresh": "<name>", "stale": "<name>"}` or `null`; `material_change.moves[].parameter`, the date rules with a
   window, the gap of the lineage rule and the verdict horizon cite names. Outside `parameter_sets` the pack holds
   integers only in `range` of a claim, in the technical limits of `input_contract.limits`, as the `scale` of a
   ratio rule, which is always 10000 (the definition of a basis point), and as the number of decimals of the
   descriptive `mark_delta_pct` (`summaries.change_summary.mark_delta_pct_decimals`). `tools/profilecheck.py` walks the whole
   pack and refuses an integer anywhere else.
8. For a freshness pair the `fresh` and `stale` parameters have the same `keyed_by`, and in every set and key the
   fresh value is below the stale value.

A number of a set is never a limit on a value of the subject: the sets hold freshness bands, date windows,
thresholds of **change** and horizons only. A parameter whose name contains `max_`, `min_`, `limit`, `cap` or
`threshold_value` is refused; this name check is coarse and mechanical, and a reviewer reads the rest.

### 9.2 Why the numbers live inside the pack

The pack is already what the receipt cites (`policy_pack_sha256`). With the sets inside the pack, one digest fixes
the rules and the numbers, and the pair (pack digest, set id) identifies exactly the numbers that were applied. A
separate file pinned by digest would add a second digest to bind and remove nothing.

### 9.3 Names and immutability

A set is immutable inside a release, since the pack is. Changing a number makes a new release; the set id may stay
the same in the new release, because what identifies the numbers is the pair (pack digest, set id).

### 9.4 Choice by the issuer

- The canonical input has a required member `parameter_set` (a string): the id of the chosen set. There is no
  default.
- Member absent or not a string: refusal `input_shape`. A string that is not, byte for byte, the id of a set of
  this pack: refusal `parameter_set_unknown`. Without numbers the rules cannot be evaluated, and choosing a set in
  place of the issuer would be a permissive default.
- The predecessor carries the `parameter_set` of the run before (a string of the set id grammar; it may name a set
  of an earlier release). A change of set between the predecessor and the current run does **not** change the
  outcome of any rule (the rules use the current set). It is reported as an informative member of the verification
  summary, `policy_surface.parameter_set_changed` (`true` or `false`; `null` without a predecessor): the change
  summary is a closed object in protocol 0.1, so the member cannot live there.
- The verification summary records the choice in `policy_surface` (an open object in schema 0.1):
  `{"parameter_set": "<id>"}`. The reference producer also writes `material_change_detected` there: `true` or
  `false`, `null` when there is a predecessor and the comparison of section 11.13 is not evaluable and finds no
  material move, and `false` without a predecessor.

### 9.5 How a number carries its source

The source is data of the pack (rules 5 and 6 of section 9.1), so the digest fixes it and a machine can read it. The
evidence model repeats it in prose and says **why** that number and not another, with one table per set: name,
value, basis, sources. The verification summary does not repeat the sources; whoever has the pack finds them.

A set whose every number is `example_without_source` is admitted, but its `title` must contain the word "example"
and the evidence model must say so; `tools/profilecheck.py` checks the title.

`parameters_notice` is the statement: "Every number in this pack states its basis. A number marked
example_without_source is an example parameter: it is not an industry standard and not advice."

### 9.6 How a receipt records the set today, and in protocol 0.2

Under protocol 0.1 the receipt is closed and has no member for the set. The record is still exact, by digests that
are already normative:

1. `policy_pack_sha256` (receipt) is the JCS digest of the pack, which holds every set with its numbers;
2. `manifest_sha256` (receipt, required) covers the bytes of every declared member of the bundle, among them
   `canonical_input.json`, which holds `parameter_set`; `p1_sha256`, when present, covers it through `ih`;
3. so whoever has the receipt and the bundle derives (pack digest, set id) without ambiguity, and nobody can change
   the set after signing without breaking the manifest.

Limits, stated in every evidence model: a reader of the **public entry** under 0.1 sees neither the pack digest
(G-01) nor the set; only the holder of the bundle sees them. The 0.1 verifiers do not read `parameter_set` and do not
apply a relying party's declaration of accepted sets (section 9.7): under 0.1 that check is informative, not a
check of the protocol.

Proposed for the protocol 0.2 mint (protocol text, not profile text; recorded in `spec-gaps.md` G-11): entry members
`policy_pack_sha256` and `parameter_set_id`; a receipt member `parameter_set_id`; a link comparison of both by bytes,
whose mismatch is a `fail`; and an acceptance check, whose failure is a `review`.

### 9.7 How a relying party declares the sets it accepts

A document of the verifier's operator, supplied out of band (like vocabularies: policy comes from the operator,
never from the input):

```json
{
  "schema_version": "loquitur.accepted_parameter_sets.v1",
  "accept": [
    {
      "policy_id": "loquitur.policy.property",
      "policy_pack_sha256": "sha256:<64 hex>",
      "parameter_sets": ["quarterly_reporting", "monthly_reporting"]
    }
  ]
}
```

- Objects are closed; `accept` is not empty; one row per `policy_pack_sha256`; `parameter_sets` is not empty, has no
  duplicate and holds ids of the grammar of section 2. The document is read under the protocol's strict parser.
- There is no wildcard ("every set of this pack"): whoever accepts every set lists them, so that a set added in a
  later release is never accepted without being named.
- Result: a pair listed is accepted; any other is not accepted. Under protocol 0.1 the check is informative and
  belongs to the reader of the relying party, never to the producer; it does not touch the verdict.

## 10. Arithmetic

### 10.1 Representation of values

| Value type | Form (ASCII only) | Notes |
| --- | --- | --- |
| `string` | 1 to 512 characters, not only whitespace | whitespace is the set W of `bundle-objects.md` §2 |
| `date` | `^[0-9]{4}-[0-9]{2}-[0-9]{2}$` and a date of the Gregorian calendar | no time, no zone |
| `currency` | `^[A-Z]{3}$` | compared by bytes; never converted |
| `decimal` | `^-?[0-9]{1,18}(\.[0-9]{1,12})?$`; with `nonnegative: true`, `^[0-9]{1,18}(\.[0-9]{1,12})?$` | leading zeros accepted; no exponent, separator, space or `+` |
| `integer_string` | `^(0\|[1-9][0-9]{0,8})$` and within the claim's `range` | leading zeros refused; `range` is `[low, high]`, `high` may be `null` (no upper bound) |
| `enum` | one of the claim's `values` | compared by bytes |

- The digits are ASCII `0` to `9` only. A pattern of a pack or a schema never uses `\d` (which in Python also matches
  other Unicode digits, such as full-width ones), `\w`, `\s` or a Unicode class.
- The limits (18 integer digits and 12 decimals for a decimal; 9 digits for an integer string, below 2^53, so the
  value is also a JSON number in the summaries) are technical limits on the work an input can cause. They are not
  numbers of domain.
- Minor units (cents) are not used. The precision written in the document is data of the evidence: agreement and the
  tolerance of a ratio depend on how many digits the document wrote, and converting `1000000` and `1000000.00` to
  minor units would lose that difference.
- A missing claim is an **absent member** of `claims`. An empty string, or a string made only of whitespace, is not a
  value of any type and is refused as `input_value_type`.

### 10.2 Reading a decimal as integers

A decimal string `x` is read as a pair of integers (`m_x`, `p_x`): `p_x` is the number of digits after the point
(0 when there is none), and `m_x` is the integer written by the digits with the point removed, with its sign, so that
`x = m_x / 10^p_x`. An `integer_string` is read with `p_x = 0`.

Each operand of a check has a **precision**, which the rule states for it:

- `as_written`: the number was rounded to the precision written. Its half unit is `h_x = 1 / (2 * 10^p_x)`.
- `exact`: the number is exact (a count, such as `units_let`). Its half unit is `h_x = 0`.

For a check over operands with scales `p_1 .. p_k`, let `P = max(p_i)` and `K = 2 * 10^P`. Every operand and every
half unit is then an integer once multiplied by `K`:

```text
X = x * K = m_x * 2 * 10^(P - p_x)
H = h_x * K = 10^(P - p_x)   for as_written
H = 0                        for exact
```

Every check of sections 10.3 to 10.5 and 11 is one or two inequalities between products of these integers.
Python `int` and TypeScript `BigInt` are exact on them. No division, no rounding and no decimal context takes part in
a check: a fixed-precision decimal type (such as Python's `decimal` with its default 28 digits) is never used on the
path of the verdict, because a product of two 30-digit decimals has 60 digits.

The only roundings that remain are those of descriptive members of the summaries, which no rule reads:
`delta_bps` and `delta_points` of `materiality_basis` (rounded down) and `mark_delta_pct` (four places).

### 10.3 Tolerance

The only tolerance is that of the stated precisions, from the half units: there is no tolerance parameter and no
percentage. Rounding by the issuer is admitted **to the nearest** only, with a tie going either way (a closed
interval). Truncation is not admitted: a ratio of 6500.6 basis points written as `6500` is a mismatch. This choice is
to be confirmed with a credit analyst and, for the NAV, with a fund valuation expert before validation.

### 10.4 Agreement

Two decimals `a` and `b` agree when `|a - b| <= h` where `h` is the half unit of the coarser of the two
(`min(p_a, p_b)` decimals). In integers, with `P = max(p_a, p_b)` and `c = min(p_a, p_b)`:
`|m_a * 10^(P - p_a) - m_b * 10^(P - p_b)| * 2 <= 10^(P - c)`. Values of the other types agree when they are equal
by bytes.

Agreement follows the value type the pack declares for the claim (`claims[].value_type`), never the look of the two
strings. Only the values of a `decimal` claim are read as decimals; the values of a `string`, `enum`, `currency`,
`date` or `integer_string` claim are compared by bytes, also when both look like decimals. The property references
`12.10` and `12.1`, or `0012345` and `12345`, are different references, and a `found` of `7500.4` does not support the
`integer_string` value `7500`. The rule holds wherever agreement is used: support (section 11.4), source conflicts
(section 11.5) and the comparisons with the predecessor (section 11.13).

### 10.5 Currencies and units

Every amount of a rule is in one currency: a rule lists the currency claims that must be equal by bytes
(`same_currency`); when they differ the outcome is `currency_mismatch`. There is no conversion of currency, ever.

`bps` is a ratio times 10000 (1 basis point is 0.01 per cent). `points` is a difference between two values that are
already in basis points (the move of an occupancy or of an LTV). Areas are never converted: a ratio of two areas of
one rent roll does not depend on the unit, and the unit is a claim (`rent_roll_area_unit`, `sqm` or `sqft`).

## 11. Rules

### 11.1 Order of evaluation

The rules that feed the support scale run before the others, in this fixed order of kinds: `source_conflicts`,
`claim_conflict`, `reconciliation`, `ratio_consistency`, `part_of_whole`, `conditional_exclusion`; then every other
rule, in the order of the pack. Rules of one kind keep the order of the pack. The trace is in the order of the pack.
A rule that passes adds the claims it lists below to the set of **cross-checks that held** (the `consistent` level
becomes possible); `source_conflicts`, `claim_conflict` and `conditional_exclusion` add their claims to the set of
**conflicts** (never `consistent`), and so do a `reconciliation` that does not hold (`mismatch`: its price, quantity
and total), a `part_of_whole` that is `violated` (the claims of the constraints that do not hold) and a
`ratio_consistency` whose outcome is `mismatch` (`R`, `N` and `D`): a claim that took part in a cross-check that failed
never reaches `consistent` through another one.

The support levels are computed after every rule has run; the support rule reads the level `located`, which no
cross-check and no conflict changes.

### 11.2 Conditions: `required_when`

A claim or a document class may carry `required_when`, a list of conditions that must **all** hold. A condition is
`{"claim": X, "in": [...]}` or `{"claim": X, "not_in": [...]}`, exactly one of the two lists, not empty, with values of
`X`. `X` is a claim of type `enum`.

- A condition holds when the value of `X` is in `in` (or not in `not_in`). **When `X` has no valid value** (missing,
  or, for the method claim, a value outside its list), **the condition holds**: the dependent claim or class is
  required. This is fail closed: a missing condition never lowers what is required. The verdict does not change
  (the missing `X` already gives `review`), but the trace may.
- A claim is required in a run when it has no `required_when`, or when all its conditions hold. A class is required
  in a run when the workflow is in its `required_in` and all its conditions hold. A class whose conditions do not
  hold is recommended when the workflow is in its `recommended_in`, and otherwise neither.
- A condition reads the **value** of `X`, never whether `X` is required, so no evaluation recurses. When `X` itself has
  a `required_when`, the dependent's list must contain every condition of `X` too, so that the dependent is never
  required where `X` is not; `X` is never the dependent itself, and a class or claim without `required_when` cannot
  be both in `required_in` and `recommended_in` of one workflow. `tools/profilecheck.py` checks all three.
- `required_claims`, `required_evidence`, `support_level` and `freshness` read the **effective** sets of the run.

### 11.3 Date rules

`document_classes[].date_rules` is a list; all its entries must hold for a document to support anything. An entry is
`{"op": ...}` with the members its operation needs, and optionally `workflows` (a list): outside those workflows the
entry does not apply.

| `op` | Other members | Holds when |
| --- | --- | --- |
| `not_after_clock` | none | `as_of <= ` the date of the evaluation clock |
| `equals_claim` | `claim` | `as_of = ` the value of the claim |
| `not_after_claim` | `claim` | `as_of <= ` the value of the claim |
| `not_before_claim` | `claim` | `as_of >= ` the value of the claim |
| `within_days_before_claim` | `claim`, `parameter` | `value - parameter <= as_of <= value`, in days |

- `claim` is a claim of type `date`; `parameter` is a parameter of unit `days`.
- A document whose `as_of` is not a calendar date fails every entry; an empty list always holds.
- When the referenced claim is missing, or the parameter has no value in the run, the entry **does not hold**: the
  document supports nothing (closed).
- Dates are Gregorian calendar dates; a difference in days is the difference of the calendar (no zone, no time).
- The forms of format v1 translate without loss: `equals_valuation_date` is `equals_claim valuation_date`;
  `not_after_valuation_date` is `not_after_claim valuation_date`; `none` is the empty list.

### 11.4 The support scale

| Level | Reached when |
| --- | --- |
| `asserted` | the claim has a value and nothing more |
| `document_supported` | a support entry cites a document that is in `documents`, of a class the claim may be supported by, whose date rules hold, and `found` agrees with the declared value (section 10.4) |
| `located` | `document_supported`, and the entry has a non-empty `locator` |
| `consistent` | `located`, and the claim took part in at least one cross-check that held (an agreeing second source, a reconciliation, a ratio, a part of a whole, or the alignment of a date claim with the `as_of` of a supporting document through an `equals_claim` date rule), and has no conflict |

`consistent` means that no contradiction was found among the evidence supplied; it never means correct. A
predecessor comparison never lifts a claim to `consistent`. A claim whose `key` is `false` (a declaration, such as
`debt_present`) has no supporting class and is not on the scale; its absence is reported by the required-claims rule
like any other required claim.

### 11.5 Kinds of format v1, as they read v2

The kinds `required_claims`, `required_evidence`, `support_level`, `method_binding`, `source_conflicts`,
`reconciliation`, `freshness`, `inventory` and `material_change` keep the semantics of the evidence models, with
these changes:

- `required_claims`: the required set is the effective set of section 11.2. The rule cites `missing` (or
  `mark_field_missing` when a missing claim is a mark field) when a required claim has no value, and, in a
  predecessor workflow, when the predecessor is `null`.
- `date_coherence`: the rule lists `date_claims`; it is violated when one of those claims, or the `as_of` of any
  document, is a date after the date of the evaluation clock.
- `support_level`: every key claim that is required in the run and has a value must reach `required_support_level`.
- `source_conflicts`: for each key claim, the support entries whose `document` is a key of `documents` are compared
  **in pairs**: every entry with every entry of another document, by the agreement of section 10.4. One pair that
  disagrees puts the claim in the conflicts, whatever the order of the entries. Two entries of one document are not
  compared with each other, because the rule is about sources in different documents; an entry whose `found` does not
  agree with the declared value supports nothing (section 11.4). When at least two documents cite the claim, no pair
  disagrees and every entry agrees with the declared value, the claim took part in a cross-check that held.
- `reconciliation` (`fund_nav` FN-007): with `N` the price, `U` the quantity (exact) and `T` the total, both
  `as_written`, the rule holds when `|N * U - T| <= U * h_N + h_T`, computed in the integers of section 10.2 with
  `P` the largest scale of the three. A reconciliation that does not hold puts its three claims in the conflicts
  (section 11.1).
- `freshness`: the bands of a class are the values of its `fresh` and `stale` parameters in the selected set (and
  key). A class whose parameter has no value in the run has no band in that run (section 11.9).
- `material_change`: a move with `measure` `bps_of_predecessor` is material when
  `|now - before| * 10000 >= threshold * |before|` (integers of section 10.2); with a predecessor value of zero any
  change is material. A move with `measure` `difference` is material when `|now - before| >= threshold`, on two
  `integer_string` values in basis points; its unit is `points`. When several moves are material the basis of the
  materiality is the **first material move in the order of the pack** (moves in different units are never compared).
  A structural change is the basis only when no move is material. Each comparison with the predecessor follows
  section 11.13. When a comparison applies and is not evaluable, the rule cites the codes of `not_evaluable`, with
  those of `material` when a move is also material or a structural claim also differs, and its result is `review`;
  a comparison that is not evaluable is never the basis of the materiality. With `not_evaluable` and nothing
  material, `material_change` of the change summary is `null` (not known), never `false`.

### 11.6 `lineage`

The pack names the candidates for the lineage date in order, `roles.lineage_date_claims` (`property`:
`reporting_date`, then `valuation_date`; `fund_nav`: `valuation_date`), and the rule names its gap parameter
(`gap_parameter`). The **lineage date** of a run is the first claim of the list that is **required** in the run
(section 11.2): it depends on what is required, never on what the issuer chose to fill in (for `property`, a property
whose use is `land` has no rent roll and no `reporting_date`, so its lineage date is `valuation_date`). The last claim
of the list is required in every run. The predecessor carries the values of the date claim and of every lineage date
claim as header members of the same names, and the comparison uses the predecessor member of the same claim. The date
claim is always a string there; another lineage date claim is a string, or `null` when the run before had no value.
When the predecessor's `claims` also carries one of these claims, its value is the header member's (section 12.4). In
a predecessor workflow:

1. Identity claim or lineage date claim of the current run missing: no lineage is stated, the rule is
   `not_applicable` (the required-claims rule reports the missing claim).
2. `broken`: the identity claim differs from the predecessor's; or the predecessor's lineage date is `null`, does not
   parse or is after the current one; or the current date claim is before the predecessor's (a valuation older than the one
   already used). When the date claim is not the lineage date and the predecessor's date claim does not parse, that
   last comparison is not evaluable (section 11.13): it is not a reason for `broken`, the status follows items 3 to 5,
   and the rule cites the codes of `not_evaluable`, with result `review`.
3. `restated`: the same lineage date.
4. `gap`: the lineage dates are more than the gap parameter apart, in days (reported, no code).
5. `linked`: otherwise. With `reporting_date` as lineage date, the same `valuation_date` with a later
   `reporting_date` is `linked`: a periodic update that reuses the valuation.

`restated`, `broken` and `not_evaluable` cite `NEEDS_REVIEW` in the released packs.

### 11.7 `part_of_whole`

- **Purpose.** Totals of one document are coherent: a part never exceeds its whole. The profile reads totals only,
  never rows.
- **Data.** `constraints`: a list of `{"part": {"claim", "precision"}, "whole": {"claim", "precision"}}`, on claims of
  type `decimal` or `integer_string`.
- **Algorithm.** For each constraint in order: when `part` or `whole` has no value, the constraint is skipped.
  Otherwise it holds when `part - h_part <= whole + h_whole`, that is, in the integers of section 10.2,
  `X_part - H_part <= X_whole + H_whole`. Result: no constraint applicable, `not_applicable`; every applicable
  constraint holds, `pass`; otherwise `violated`.
- **Outcomes.** `pass`: no code; the claims of every applicable constraint enter the cross-checks that held.
  `violated`: the codes of `cites.violated`.
- **What it does not say.** That the totals are complete, that the areas are well measured, or that the leases exist.

### 11.8 `ratio_consistency`

- **Purpose.** A declared ratio agrees with the ratio of two other claims within the stated precisions.
- **Data.** `declared` (`{"claim", "precision"}`), `scale` (10000), `select_by` (a claim of type `enum`, or `null`),
  `cases` (an object: with `select_by` `null`, the one key `all`; otherwise one key per value of `select_by`, every
  value present), each case `null` or `{"numerator": {"claim", "precision"}, "denominator": {"claim", "precision"}}`,
  `same_currency` (a list of currency claims, possibly empty) and `applies_when` (`null` or a list of conditions in
  the form of section 11.2; the rule applies when all hold, and a condition whose claim has no value does **not**
  hold here: a missing claim makes the rule `not_applicable`, never required).
- **Algorithm.** With `R` the declared value, `N` the numerator, `D` the denominator and `S` the scale:
  1. `applies_when` does not hold: `not_applicable`.
  2. `select_by` has no value, or its case is `null`: `not_applicable` (the basis cannot be reconciled with the
     totals; the declared claim stays at `located`, never `consistent`).
  3. `R`, `N`, `D` or a claim of `same_currency` has no value: `not_applicable`.
  4. The claims of `same_currency` are not all equal by bytes: `currency_mismatch`.
  5. `D - h_D <= 0`: `undetermined` (a denominator of zero, or not distinguishable from zero at the written
     precision).
  6. Otherwise the ratios compatible with `N` and `D` are `[S * (N - h_N) / (D + h_D), S * (N + h_N) / (D - h_D)]`
     (the operands are not negative) and those compatible with `R` are `[R - h_R, R + h_R]`. The rule passes when
     the two intervals meet, that is when both hold:

     ```text
     (R - h_R) * (D - h_D) <= S * (N + h_N)
     (R + h_R) * (D + h_D) >= S * (N - h_N)
     ```

     In the integers of section 10.2, with `P` the largest scale of `R`, `N` and `D`:

     ```text
     (X_R - H_R) * (X_D - H_D) <= S * K * (X_N + H_N)
     (X_R + H_R) * (X_D + H_D) >= S * K * (X_N - H_N)
     ```

     Otherwise `mismatch`.
- **Outcomes.** `pass`: no code; `R`, `N` and `D` enter the cross-checks that held. `mismatch`, `undetermined`,
  `currency_mismatch`: the codes the pack cites for each.
- **Worked examples** (checked with exact rationals): `750.00` over `1000.00` gives 7500, which passes; 7499 and
  7505 do not. One unit let of three (`exact`) gives 3333 bps, which passes; 3334 does not. `0` over `0` is
  `undetermined`. Debt `650000.00` over value `1000000.00`: 6500 passes. Debt `650050.00` (exact ratio 6500.5):
  6500 and 6501 both pass, the tie. Debt `650060.00`: 6500 fails, 6501 passes. Debt `1200000.00`: 12000 passes
  (there is no cap). Debt `650000` over value `1000000`, no decimals: 6500 passes.
- **What it does not say.** That the ratio is high or low, that the basis is the best one, or that the numbers are
  true.

### 11.9 Missing band key and missing parameter value

When the claim that keys a parameter is missing, the parameter has no value in the run. A freshness class without a
value has no band in that run: it contributes neither to `FRESHNESS_OK` nor to a warning. A date rule that needs the
parameter does not hold. A move of the material change rule without a threshold is skipped. The lineage rule without
a gap value never says `gap`.

### 11.10 `conditional_exclusion`

- **Purpose.** The "otherwise absent" half of a conditional requirement. The "required when" half is
  `required_when` (section 11.2).
- **Data.** `condition` (one condition in the form of section 11.2, with `in`), `excluded_claims`,
  `excluded_classes`.
- **Algorithm.** The condition claim has no value: `not_applicable` (the required-claims rule reports it, and the
  "required when" half has already made everything required). The condition holds: `pass`. It does not hold: when at
  least one excluded claim has a value, or at least one document is of an excluded class, `present_when_excluded`;
  otherwise `pass`.
- **Outcomes.** `pass`: no code. `present_when_excluded`: the codes of `cites.present_when_excluded`; the excluded
  claims that have a value, and the condition claim, enter the conflicts.

### 11.11 `claim_conflict`

- **Purpose.** Two claims, from different sources, that cannot both hold.
- **Data.** `combinations`: a list of forbidden combinations; each combination is a list of at least two
  `{"claim", "equals"}` on claims of type `enum`, with `equals` a value of the claim.
- **Algorithm.** For each combination: when a claim has no value, the combination is skipped; when every equality
  holds, it is a conflict. At least one conflict: `conflict`; at least one combination evaluated and no conflict:
  `pass`; none evaluated: `not_applicable`. The rule has no date condition.
- **Outcomes.** `conflict`: the codes of `cites.conflict`; the claims of every conflicting combination enter the
  conflicts. The conflict is reported, never resolved: the profile does not say which document is right.

### 11.12 Context

Every cited code of an actionable severity gets a `reason_context` entry with `subject` (the ids of the claims, or the
classes), `observed` and `expected` in words, **without figures**, and `window` with the evaluation clock.

### 11.13 Comparisons with the predecessor

The predecessor block is the issuer's statement of the run before: its header members and its `claims`, which carry
the plain values of the claims of that run (a claim that run did not have is an absent member). Every comparison of
the material change rule (section 11.5), and the comparison of the date claim in the lineage rule (section 11.6), has
one of three results:

- **changed** or **unchanged**: both values are there and can be read, and they are compared as the rule says (the
  agreement of section 10.4 for a structural claim, the `measure` of a move);
- **not evaluable**: the comparison applies, and the predecessor's value is missing or cannot be read.

A comparison of a move or of a structural claim **applies** when the claim has a value in the current run and was
required in the run before. Whether it was required is decided by its `required_when` on the values of the
predecessor's `claims` (section 11.2), fail closed: a condition whose claim the predecessor does not carry, or carries
with a value outside its list, holds. A claim that was not required in the run before and that the predecessor does
not carry is newly applicable: no comparison is made, and the change is the structural claim that made it required,
when that claim moved (for `property`, `debt_present` from `no` to `yes`). A predecessor value made only of whitespace
is missing. A predecessor value cannot be read when it is not a decimal string of section 10.1, for a move and for a
structural claim of type `decimal`; the values of the other types are compared by bytes. A move whose threshold has no
value in the run (section 11.9) is skipped: it is not a comparison that applies.

A comparison that is not evaluable is never read as unchanged: the rule cites the codes of `not_evaluable`, with a
context that names the claims. `fields_changed` of the change summary lists the claims found changed; it is
descriptive, no rule reads it, and a claim the predecessor does not carry is not in it.

## 12. The canonical input schema

### 12.1 One schema per release

Every release carries `input.schema.json` beside the pack: a JSON Schema of dialect **2020-12**, the dialect of the
seven schemas of `loquitur-schemas` 0.1.0. The pack pins it: `input_contract.input_schema_sha256` is the JCS digest
of section 4.2. `schema_version` of the input is `loquitur.<asset_type>.input.v2` (a `const` in the schema).

The schema is a function of the pack: `tools/profilecheck.py` builds it from the pack and refuses a committed schema
that differs, so the schema and the pack never disagree on claim ids, value forms, classes, sets or subject schemes.

### 12.2 The closed subset of keywords

So that different validators (Python `jsonschema`, the reference producer's own validator, a future TypeScript one)
give the same result, a schema uses only: `$schema`, `$id`, `type` (one type name, never a list), `const`, `enum`,
`properties`, `required`, `additionalProperties` (`false`, or the schema of the values of a map whose names
`propertyNames` fixes: `documents` and the predecessor's `claims`), `propertyNames`, `pattern`, `minLength`,
`maxLength`, `items`, `maxItems`, `maxProperties`, and `oneOf`, used only for a member that may be `null` (two
branches: `{"type": "null"}` and the other form, as for the predecessor and its lineage dates) and for the subject
(one closed branch per scheme, told apart by a `const` scheme). Refused: `format` (in 2020-12 an
annotation, not an assertion), `$ref`, `if`, `then`, `else`, `dependentSchemas`, `unevaluated*`, and every other
keyword.

A `pattern` starts with `^` and ends with `$`, and uses only literal ASCII characters, explicit classes (`[0-9]`,
`[A-Z]`, `[A-Za-z0-9._-]`), groups, alternation and the quantifiers `*`, `+`, `?` and `{m,n}`. It never uses `\d`,
`\w`, `\s`, `\b`, a lookaround, `(?`, an unescaped `.` outside a class, or a Unicode class: ECMA-262 and Python `re`
differ on these. A pattern matches the **whole** string: an evaluator matches it as ECMA-262 does without flags (in
Python, `re.fullmatch` of the expression between `^` and `$`), so that a value with a final newline never matches.
`minLength` and `maxLength` count Unicode code points.

### 12.3 What the schema fixes, and the refusals

The schema fixes the **shape**: closed objects, members, types, the patterns of values, the limits of length and
number. It does not fix that a claim is present: a missing claim stays a `review` (the required-claims rule), never a
refusal.

| Violation (instance location, keyword) | Refusal code |
| --- | --- |
| under `/claims/<id>/value` | `input_value_type` |
| `/documents/<name>/class`, `enum`, the value a string | `document_class_unknown` |
| `/parameter_set`, `enum`, the value a string | `parameter_set_unknown` |
| any other | `input_shape` |

When an input has several violations, the code is that of the violation whose instance location (a JSON Pointer)
sorts first by code points, then by keyword name. The message carries the pointer.

Technical limits (in `input_contract.limits`): at most 256 documents, 16 support entries per claim, 64 claims in a
predecessor; `locator`, `found` and a string value at most 512 characters; `as_of` at most 32; a document name at most
255 characters, in the portable member-name grammar of the protocol.

### 12.4 What the evaluator checks after the schema

- A `date` value that is not a Gregorian calendar date (`2026-02-30` passes the pattern): `input_value_type`.
- A `string` value made only of whitespace: `input_value_type`.
- An `integer_string` outside the claim's `range`: `input_value_type`.
- `evaluation_clock` that is not a calendar instant: `input_shape`.
- A `subject.id` made only of whitespace: `input_shape`.
- A predecessor in a workflow that takes none, or in a predecessor workflow a `snapshot_seq` that is not an integer
  of at least 1 written without a fraction or an exponent: `input_shape`.
- A predecessor whose `claims` carries the date claim or a lineage date claim with another value than the header
  member of the same name (a `null` header member included): `input_shape`. The header is what the lineage rule
  reads, and a block that states two values for one date contradicts itself.
- The method claim (`input_refusal.exception_claim`) accepts any non-empty string in the schema; a value outside its
  list is a finding of the method binding rule, never a refusal.
- `as_of` of a document is a string; one that is not a calendar date is a finding of the freshness rule.

## 13. Subject references and the salt

### 13.1 `cadastral_ref`

A `subject.id` of scheme `cadastral_ref` has the grammar

```text
cadastral_id = jurisdiction ":" local [ "#" unit ]
```

`jurisdiction` is an ISO 3166-1 alpha-2 code (or ISO 3166-2 when a reference is distinct only inside a subdivision);
`local` is the components of the jurisdiction's row, separated by `/`; only `A-Z`, `0-9`, `/`, `:` and `#`; upper
case; no space. The **table of jurisdictions** is `input_contract.cadastral_jurisdictions` in the pack, with a version;
a jurisdiction without a row is refused (`input_shape`), and the issuer uses `issuer_property_ref` instead.

| Jurisdiction | Form | Pattern |
| --- | --- | --- |
| `ES` | the referencia catastral of the Dirección General del Catastro: 20 upper-case letters and digits (parcel 14, property 4, check characters 2), written without spaces | `ES:[0-9A-Z]{20}` |
| `IT` | `comune/sezione/foglio/particella[#subalterno]`: the cadastral code of the municipality (a letter and three digits), the section (empty or up to three letters and digits; an empty position stays), the sheet and the parcel (digits, no leading zero, up to five), and the optional subunit (digits, no leading zero, up to four) | `IT:[A-Z][0-9]{3}/[A-Z0-9]{0,3}/[1-9][0-9]{0,4}/[1-9][0-9]{0,4}(#[1-9][0-9]{0,3})?` |

Example (illustrative): `ES:9872023VH5797S0001WX`, `IT:A058//12/345#6`. The Spanish check characters are not checked:
only the grammar, until the algorithm is read in a primary source. The Italian layout is **to be confirmed** against a
primary text; a parcel with letters is refused until then. Other countries are added after a
primary reading.

Rows are only ever added: a row never changes its rules of normalization. A real correction needs a new scheme
(`cadastral_ref_v2`), because a change of form changes the `subject_ref_hash` of the same property and would break
every series silently. Under protocol 0.1 the input schema of the profile applies the table; from protocol 0.2 the
table is expected to belong to the protocol (the hash is the protocol's), and the profile will cite it by digest.

`cadastral_ref` identifies a property; it does not prove title. An issuer **must not** use `cadastral_ref` with the
disclosure profile `minimal_public` for a property of a natural person without its own assessment; for such cases
`issuer_property_ref` is preferred. The identifiers without a jurisdiction prefix of the earlier synthetic examples
change hash; no real series exists.

### 13.2 The salt of the subject (normative)

1. The salt of a subject is **at least 256 bits** drawn from a cryptographic generator of the system; it is never
   derived from the subject reference, the issuer, a date or another identifier; one salt per series of a subject.
2. The protection against enumeration that the protocol states **depends** on the salt: a verifier cannot check that
   a salt is random, and this text says so.
3. The salt is a secret of the issuer: never in a summary, a log or an output, except in the opening
   (`subject_ref_opening.json`) when the issuer decides to disclose it.

The reference producer draws 32 bytes from the system generator and refuses a salt of one repeated byte.

## 14. The verdict horizon (computed outside the run)

The pack names a parameter of unit `days`: `"verdict_horizon": {"parameter": "verdict_horizon_days"}` (for `fund_nav`
it is keyed by `nav_frequency`). It is not a rule: it cites no code and changes no verdict, receipt or entry. A
reader (the reader of the relying party, the interface of a demonstration, a tool of a relying party) computes it:

- `base` is the UTC date of `min(effective_at, issued_at)` of the entry (`issued_at` when `effective_at` is `null`).
  The minimum stops an issuer from lengthening the horizon by dating `effective_at` forward.
- `stale_on = base + verdict_horizon_days` calendar days.
- With the reader's explicit clock `t` (an instant `YYYY-MM-DDTHH:MM:SSZ`): `current` when the date of `t` is at most
  `stale_on`, otherwise `stale`. An instant of any other form is refused by the reader.
- The value of the horizon comes from the set the bundle names, and for a keyed parameter from the key the bundle
  states. Under protocol 0.1 only the holder of the bundle knows the set; from 0.2 anyone who has the entry and the
  public index does.

## 15. Rule vectors

The shared corpus is `tests/rule-vectors/<kind>/<case>.json` in this repository (not under `tests/vectors/`, which
holds third-party data under another license). It is written before the code of an evaluator, and an evaluator reads
it at a fixed commit.

```json
{
  "vector_format": "loquitur.profile_rule_vector.v1",
  "id": "ratio_consistency_ltv.just_outside",
  "kind": "ratio_consistency_ltv",
  "category": "just_outside",
  "description": "Debt 650060.00 over value 1000000.00 is 6500.6 bps; 6500 is outside the rounding bound.",
  "profile": { "policy_id": "loquitur.policy.property", "version": "1.0.0-preview.2", "policy_pack_sha256": "sha256:<64 hex>" },
  "members": ["canonical_input.json", "documents/valuation_report.pdf"],
  "canonical_input": { "schema_version": "loquitur.property.input.v2" },
  "expected": {
    "refusal": null,
    "rules": [ { "rule_id": "PR-013", "result": "review", "codes": ["NEEDS_REVIEW"] } ],
    "rules_exhaustive": false,
    "claim_levels": { "ltv_bps": "located" },
    "codes": ["FRESHNESS_OK", "NEEDS_REVIEW", "REQUIRED_CLAIMS_PRESENT", "REQUIRED_EVIDENCE_PRESENT"],
    "status": "review"
  }
}
```

- `kind` is the directory name: a rule kind, or a group of cases of one mechanism (`ratio_consistency_occupancy`,
  `ratio_consistency_ltv`, `conditional_requirement`, `date_rules_and_lineage`, `parameter_sets`,
  `required_when_regression`, `material_change_regression`, `end_to_end`, `verdict_horizon`).
- `category` is one of `pass`, `boundary` (exactly on the bound, passes), `just_outside`, `missing` (gives `review`,
  never `pass`; for the reader's horizon vectors, the absent `effective_at`), `malformed` (a refusal) and
  `adversarial`. Every kind has at least one vector of each category, except `required_when_regression`,
  `material_change_regression` and `end_to_end`, which hold regression cases of the rules of format v1 and whole
  traces.
- `canonical_input` is always **complete**: no patch to apply, so every evaluator reads the same document. A
  generator in the repository (`tools/make_rule_vectors.py`) builds the cases from a base and one change, and writes
  the expanded files, with the expected outcomes written by hand in the generator; the committed files are the
  contract, the generator is not.
- `members` are the member names of the bundle the rules see (the documents and the exempt names).
- `expected.refusal` is a refusal code or `null`; with a refusal no other member of `expected` is present.
- `expected.rules` lists rules with their result and codes; `rules_exhaustive: true` means the list is the whole
  trace. `expected.claim_levels` lists some claims with their support level. `expected.codes` is **the whole set** of
  policy codes cited, sorted, and `expected.status` the status they give (without the verifier layers). Two optional
  members: `continuity_status` (the lineage word of the run) and `parameter_set_changed` (section 9.4).
- `tools/profilecheck.py` checks the shape of every vector, that its ids are distinct, that `profile` names a release
  of the index with its digest, and that the coverage of categories is complete. It validates the input against the
  release's schema: an input the schema refuses must expect the code that section 12.3 gives its first violation; an
  input the schema accepts must expect `null` or a refusal of section 12.4. It does **not** evaluate the
  vectors: it is not an evaluator. The reference producer evaluates them; the tests of this repository recompute the
  arithmetic outcomes of the ratio and part-of-whole vectors with exact rationals, as a cross-check of the expected
  results.

The vectors of the verdict horizon (section 14) are in `tests/rule-vectors/verdict_horizon/`, of format
`loquitur.verdict_horizon_vector.v1`: `input` (`issued_at`, `effective_at`, `horizon_days`, `clock`) and `expected`
(`refusal`, or `base`, `stale_on` and `state`). They are for a reader; the producer does not compute the horizon.

## 16. Retired labels

`profiles/retired.json` lists the labels that were used for draft content that was never published:

```json
{
  "schema_version": "loquitur.profile_retired.v1",
  "note": "...",
  "retired": [
    {
      "policy_id": "loquitur.policy.property",
      "label": "1.0.0",
      "policy_pack_sha256": "sha256:...",
      "evidence_model_sha256": "sha256:...",
      "reason": "..."
    }
  ]
}
```

- No release may have a retired pack digest or a retired evidence model digest, and no release may have a retired
  preview label of its own profile, whatever its digests; `tools/profilecheck.py` refuses both, and the reference
  producer refuses to apply a pack whose digest or preview label is retired.
- The list only grows: the comparison with a base commit (`--base`) refuses a retired entry that disappears or
  changes. A release that the base lock lists may leave the lock only into this list, with the same digests.
- The digests of the first draft, labelled `1.0.0` and never published, are in the list. Whoever saw them in a local
  demonstration finds them there; the validated `1.0.0` will have other bytes.
- The digests of `1.0.0-preview.1` are in the list too. That label was given to the first preview while it was kept
  in a local repository; its rules changed before any publication (agreement by value type, conflicts compared in
  pairs, a failed reconciliation in the conflicts, comparisons with the predecessor that can be not evaluable, and the
  bases of two numbers), so the first published preview is `1.0.0-preview.2`, and the label `1.0.0-preview.1` is not
  given to a release again.
- The digests of `fund_nav` `1.0.0-preview.2` are in the list as well. A count of units in issue could be negative
  under that preview; `units_outstanding` became not negative before any publication, so the first published preview
  of `fund_nav` is `1.0.0-preview.3`, and its label `1.0.0-preview.2` is not given to a `fund_nav` release again. The
  `property` release `1.0.0-preview.2` did not change and is not retired.

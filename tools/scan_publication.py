"""Publication scanner: looks for what must not leave this repository.

    python tools/scan_publication.py            # the tracked files of the working tree
    python tools/scan_publication.py --history  # also every commit reachable from HEAD: added lines and messages
    python tools/scan_publication.py --range BASE..HEAD  # the history of the commits a pull request or a push adds

It looks for private key material and key or salt values written next to their name, local paths, personal email
addresses, references to working sessions, internal notes and internal work items, words that overstate what the
code shows, work files, trade-mark signs and, in the history, commit messages and trailers that do not follow the
repository's rules: every commit carries a Signed-off-by line that matches its own author, once; no commit is a merge
commit; a message holds no key, token or secret and none of the words the wording rules refuse; a commit Dependabot
authors carries Dependabot's own sign-off, and its message, written from the release notes of the dependency, is held
to the rules on secrets, email addresses and local paths only. The history is the commits reachable from HEAD, so other branches (a dependency update
waiting for review, for example) do not decide the result for the branch being checked. For a pull request, CI scans
the commits it adds, not the merge commit GitHub builds to test it; for a push to main, the commits the push adds; for
a tag, every commit reachable from it. It prints one line per finding and exits 1 if there is any. Standard library
and git only.

This file is the same, byte for byte, in each repository that carries it. It is derived from the scanner of
loquitur-profiles (tools/scan_publication.py), whose rules it keeps, with rules for key and salt values, personal
email addresses and internal work items added, and phrases of code and its tests (an RFC 6962 audit path, a pytest
fixture scope, a type annotation) allowed.

The rules are general: they name no note, folder, person or partner. A list of private names would be published
with every copy of this file, so it is not kept here.

A tracked file that holds a NUL byte (a binary file, or text saved as UTF-16) is a finding, since its content cannot be
read as text, unless its name ends with one of the suffixes the published .gitattributes mark binary (BINARY_SUFFIXES).
A zip archive among them, known by its content whatever the suffix, is opened, and the name and the text of each member are held to the rules as a tracked file
is; a member that cannot be read is a finding. A zip inside a zip is opened the same way, down to MAX_ZIP_DEPTH levels;
one nested deeper is a finding. The comment of an archive and of each member, and each member's name, are held to the
content rules too; the extra fields of a member are not read as text. The raw bytes of every binary file, an archive
included, are held to the rules on private keys and service tokens. The license texts are the LICENSE files at the root and
the files of the LICENSES directory that REUSE keeps. The history is read with a fixed diff style that the caller's
git configuration does not change, every file as text and with its name unquoted, so no file of a commit is left out;
a zip archive that a commit adds or changes is also opened from its blob, as in the tree, so content that only its
compressed bytes hold is read even after a later commit removes the archive.

The scanner holds its own rules, so it exempts itself and its test from the content rules (SELF_EXEMPT); the
license texts are exempt from the wording rules.
"""

from __future__ import annotations

import argparse
import io
import re
import subprocess
import sys
import zipfile
from collections.abc import Sequence
from pathlib import Path

SELF_EXEMPT = {"tools/scan_publication.py", "tests/test_scan_publication.py"}
LICENSE_FILES = {"LICENSE", "LICENSE-APACHE", "LICENSE-MIT", "LICENSE-docs"}

# Addresses that name no person: the documentation domains of RFC 2606 and RFC 6761, GitHub's no-reply addresses and
# Dependabot's sign-off, and the project's own domain.
EMAIL_ALLOWED_DOMAINS = (
    r"example\.(?:com|org|net)|[A-Za-z0-9.-]+\.(?:example|test|invalid|localhost)|users\.noreply\.github\.com|"
    r"github\.com|loquitur\.dev"
)

# (rule name, regex, applies to license files?)
# A key armour line and the names of model vendors and their tools are spelled in pieces, so that this file holds
# none of them itself.
CONTENT_RULES = [
    (
        "private-key",
        re.compile(r"-----BEGIN [A-Z0-9 ]*" + "PRIVATE" + r" KEY-----|BEGIN OPENSSH PRIVATE|BEGIN PGP PRIVATE"),
        True,
    ),
    (
        "secret-assignment",
        # the name alone or as a part of a longer one (client_secret, auth_token_value)
        re.compile(
            r"(?i)(?:\b|_)(api[_-]?key|secret|passw(or)?d|token)(?:\b|_\w*)"
            r"[\"']?\s*[:=]\s*[\"']?[A-Za-z0-9/+_\-]{12,}(?![\w(.])"
        ),
        True,
    ),
    ("github-token", re.compile(r"(?<![A-Za-z0-9])(ghp|gho|ghs|ghu|ghr|github_pat)_[A-Za-z0-9_]{20,}"), True),
    # The tokens of other common services, a signed JSON Web Token and the private member of a JSON Web Key.
    (
        "service-token",
        re.compile(
            r"(?<![A-Za-z0-9])(?:(?:AKIA|ASIA)[0-9A-Z]{16}|xox[abprs]-[A-Za-z0-9-]{10,}|npm_[A-Za-z0-9]{36}|"
            r"pypi-AgEIcHlwaS5vcmc[A-Za-z0-9_-]{16,}|AIza[0-9A-Za-z_-]{35}|"
            r"eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{16,})|\"d\"\s*:\s*\"[A-Za-z0-9_-]{43,}\""
        ),
        True,
    ),
    # 32 bytes in hexadecimal written as the value of a name that holds salt, key, secret or seed: a private key or a
    # salt, whatever the case and with or without 0x. A public key (65 bytes) or a digest named as one is not.
    (
        "key-or-salt-value",
        re.compile(r"(?i)(?:salt|key|secret|seed)\w*[\"']?\s*[:=]\s*[\"']?(?:0x)?[0-9a-f]{64}(?![0-9a-z])"),
        True,
    ),
    (
        "local-path",
        re.compile(r"(?i)[A-Z]:[\\/]+Users[\\/]|/Users/[A-Za-z]|/home/[a-z]|\bOneDrive\b|[A-Z]:\\\\|\\\\Users\\\\"),
        True,
    ),
    (
        "personal-email",
        re.compile(
            r"(?<![\w.%+-])[A-Za-z0-9._%+-]+@(?!(?:" + EMAIL_ALLOWED_DOMAINS + r")(?![\w.-]))"
            r"(?:\w[\w-]*\.)+(?!(?:json|txt|js|ts|html|css|toml|ya?ml)\b)(?:[^\W\d_]{2,}|xn--[A-Za-z0-9-]+)\b"
        ),
        True,
    ),
    # Working sessions in general. The names of the maintainer's own notes and folders are not listed here: a
    # published scanner would publish them.
    ("session-reference", re.compile(r"\bsessions?\b(?! (?:key|token|cookie))|\.cla" r"ude"), True),
    # The words in any case; work files by their upper-case hyphenated names (ALPHA-BETA-GAMMA.txt), in that case only.
    (
        "internal-note",
        re.compile(
            r"(?i:\bowner\b|\bTODO\b|\bFIXME\b|\bXXX\b|\bWIP\b)|"
            r"\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+\.(?:md|txt)\b"
        ),
        False,
    ),
    # Items of a private plan, review or rule list, by their number: a reader of a published copy cannot look them up.
    (
        "internal-reference",
        re.compile(r"(?i)\b(?:audit|plan|review) items? (?:[a-z]+-)?[0-9]|\bprinciples? [0-9]{1,3}\b"),
        False,
    ),
    # Decisions of a private register by their code (decision H2, a bare K5), and private proposals and drafts by their
    # number (the 5a proposal, 5d D9): a reader of a published copy cannot look them up either. A list of points that a
    # repository defines in its own documents (R1 to R18 of a draft it describes) is not one of these.
    (
        "internal-decision",
        re.compile(
            r"\bdecisions? [A-Z][0-9]{1,2}\b|(?<![\w+/=-])[HIJKL][0-9]{1,2}(?![\w+/=-])|"
            r"\b[0-9][a-z] D[0-9]{1,2}\b|\bTV-[0-9][a-z]-|"
            r"(?i:\b[0-9][a-z](?:/[0-9][a-z]| and [0-9][a-z])?(?:'s)? (?:proposals?|drafts?|annex)\b|"
            r"\blifecycle proposal\b)"
        ),
        False,
    ),
    ("private-backend", re.compile(r"(?i)\bthe (private )?backend\b"), True),
    (
        "overstating-word",
        re.compile(
            r"(?i)\bcertified\b|\bcertify(?:ing|ies)?\b|\bguarantee[sd]?\b|\bsecure[ds]?\b|\bsecurely\b|\bcompliant\b|"
            r"\bconforming\b|\baudited by\b|(?<!not )(?<!not an )\baudit\b(?!ed financial)|\bin production\b|"
            r"production-ready|\bworld-first\b|\bfirst-ever\b|\bfirst of its kind\b|"
            r"\bthe only (?:one|platform|protocol|solution|way)\b|\bunique\b|\bindustry standard\b(?! and not)"
        ),
        False,
    ),
    ("trade-mark-sign", re.compile("™|®|\\(TM\\)|\\(R\\)"), True),
    ("em-dash", re.compile("—|–"), True),
    (
        "ai-attribution",
        re.compile(r"(?i)co-authored-by|generated with|generated by cla" r"ude|\bcla" r"ude\b|\banthro" r"pic\b"),
        True,
    ),
]
# Phrases that legitimately hold a word a rule refuses: a technical term, a word named in negation, a mention of a
# word in quotes, or a document class. Each is removed and the line is searched again, so it hides nothing else.
LINE_ALLOW = {
    "overstating-word": re.compile(
        r"(?i)compliance_certificate|developer certificate of origin|not an audit|not an industry standard|"
        r"example parameter|\baudit[ _-]paths?\b|\bAUDIT_PATH\b|\bnever (?:accepted )?in production\b|"
        r"\bin production paths\b|[\"'](?:certified|guarantee[sd]?|secure|unique|audit)[\"']|\bsecure\.[a-z]"
    ),
    "session-reference": re.compile(r"(?i)\bsession key\b|\bscope=[\"']session[\"']"),
    # a property's owner of record is a field of the demonstration's documents
    "internal-note": re.compile(r"(?i)\bowner of record\b"),
    # a Python type annotation, `token: TimeStampToken`, names a type and holds no value
    "secret-assignment": re.compile(r"\btoken: [A-Z][A-Za-z]*\b(?![/+_-])"),
    # a Windows path that names no person, in a test of how a command line is quoted
    "local-path": re.compile(r"[A-Z]:\\+Program Files\b"),
}
WORK_FILE_NAMES = re.compile(
    r"(?i)(^|/)(notes?|todo|prompt|status|scratch|draft|handoff)[^/]*\.(md|txt)$|\.(bak|orig|rej|swp|tmp)$|"
    r"(^|/)(\.env|\.cla"
    r"ude|__pycache__|\.pytest_cache|\.ruff_cache|\.mypy_cache)(/|$)|\.pyc$|"
    r"(^|/)id_(rsa|ed25519|ecdsa)|\.(pem|key|p12|pfx)$|(^|/)\.DS_Store$|(^|/)Thumbs\.db$|"
    r"(^|/)[^/]*\.salt$|(^|/)[^/]*salt[^/]*\.(txt|hex|bin)$"
)
TRAILER = re.compile(r"^Signed-off-by: (.*)$", re.M)
# The rules a commit message is held to (see _message_findings).
SECRET_RULES = ("private-key", "github-token", "service-token", "secret-assignment", "key-or-salt-value")
# The rules a message Dependabot writes is held to as well, its own sign-off line aside.
PERSONAL_RULES = ("personal-email", "local-path")
# The rules the raw bytes of a binary file are held to: the forms that bytes with no meaning do not take by chance.
BINARY_RULES = ("private-key", "github-token", "service-token")
MESSAGE_WORDING_RULES = (
    "ai-attribution",
    "em-dash",
    "local-path",
    "personal-email",
    "session-reference",
    "private-backend",
    "trade-mark-sign",
    "overstating-word",
    "internal-note",
    "internal-reference",
    "internal-decision",
)
# Dependabot authors its commits under this identity and signs them off under another; that sign-off is accepted for
# the commits it authors, and only for those.
DEPENDABOT_AUTHOR = "dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>"
DEPENDABOT_SIGN_OFF = "dependabot[bot] <support@github.com>"
# A merge commit carries no sign-off, a squash merge of several commits carries the author's sign-off once per commit,
# and a squash merge of several authors adds Co-authored-by lines: pull requests are merged with "Rebase and merge"
# only, which keeps each commit as it was checked (CONTRIBUTING.md).
MERGE_RULE = (
    'pull requests are merged with "Rebase and merge" only; a merge commit or a squash merge is refused '
    "(CONTRIBUTING.md)"
)


# The history is read with a fixed diff style, so that the caller's git configuration cannot change what is parsed:
# names unquoted and with the a/ and b/ prefixes, every file as text, no conversion and no external diff, no renames,
# and a merge commit against its first parent.
HISTORY_GIT = (
    "-c",
    "core.quotePath=false",
    "-c",
    "diff.noprefix=false",
    "-c",
    "diff.mnemonicPrefix=false",
    "-c",
    "diff.relative=false",
    "-c",
    "color.ui=never",
)
HISTORY_DIFF = (
    "--format=",
    "--no-color",
    "-U0",
    "--text",
    "--no-textconv",
    "--no-ext-diff",
    "--no-renames",
    "--src-prefix=a/",
    "--dst-prefix=b/",
    "--diff-merges=first-parent",
)
# Tracked files that may hold a NUL byte, by name and by the suffixes the published .gitattributes mark binary; any
# other tracked file that does is a finding.
BINARY_FILES: frozenset[str] = frozenset()
BINARY_SUFFIXES = (".zip", ".bin", ".pdf", ".png", ".jpg")


def binary_allowed(path: str) -> bool:
    return path in BINARY_FILES or path.lower().endswith(BINARY_SUFFIXES)


MAX_ZIP_DEPTH = 4


def is_zip(path: str, data: bytes) -> bool:
    """Whether the file is opened as a zip archive: by its name, or, under another binary suffix, by its content."""
    return path.lower().endswith(".zip") or (binary_allowed(path) and zipfile.is_zipfile(io.BytesIO(data)))


def scan_binary(path: str, data: bytes) -> list[str]:
    """The raw bytes of a file that is not read as text, held to BINARY_RULES. In a zip archive they are also what
    lies outside its members, before the first one for example."""
    text = data.decode("latin-1")
    rules = [(name, rx) for name, rx, _ in CONTENT_RULES if name in BINARY_RULES]
    return [f"{path}: {name}: in the bytes of a binary file" for name, rx in rules if rx.search(text)]


def scan_zip(path: str, data: bytes, depth: int = 1) -> list[str]:
    """What scan_zip_members finds, and what the raw bytes of the archive hold under a rule no member was found by."""
    out = scan_zip_members(path, data, depth)
    raw = scan_binary(path, data)
    return out + [x for x in raw if not any(f": {x.split(': ')[1]}: " in y for y in out)]


def scan_zip_members(path: str, data: bytes, depth: int) -> list[str]:
    """The members of a zip archive, each held to the rules of a tracked file under the name `path!member`. A member
    that is itself a zip is opened the same way, as `path!member!inner`, down to MAX_ZIP_DEPTH levels."""
    out: list[str] = []
    if depth > MAX_ZIP_DEPTH:
        return [f"{path}: archive: nested more than {MAX_ZIP_DEPTH} levels deep, not opened"]
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            out.extend(_scan_zip_comment(f"{path} (archive comment)", z.comment))
            for info in z.infolist():
                name = f"{path}!{info.filename}"
                if WORK_FILE_NAMES.search(info.filename):
                    out.append(f"{name}: work-file: archive member looks like a work or secret file")
                out.extend(scan_text(f"{name} (member name)", info.filename))
                out.extend(_scan_zip_comment(f"{name} (member comment)", info.comment))
                if info.is_dir():
                    continue
                member = z.read(info)
                if is_zip(info.filename, member):
                    out.extend(scan_zip(name, member, depth + 1))
                    continue
                if b"\0" in member and not binary_allowed(info.filename):
                    out.append(f"{name}: binary: archive member has a NUL byte")
                    continue
                try:
                    text = member.decode("utf-8")
                except UnicodeDecodeError:
                    if binary_allowed(info.filename):
                        out.extend(scan_binary(name, member))
                    else:
                        out.append(f"{name}: encoding: archive member is not UTF-8")
                    continue
                out.extend(scan_text(name, text))
    except (zipfile.BadZipFile, OSError, RuntimeError, ValueError) as e:
        out.append(f"{path}: archive: cannot be read ({type(e).__name__})")
    return out


def _scan_zip_comment(name: str, comment: bytes) -> list[str]:
    """A comment of an archive or of a member, held to the content rules; one that is not UTF-8 is a finding."""
    if not comment:
        return []
    try:
        return scan_text(name, comment.decode("utf-8"))
    except UnicodeDecodeError:
        return [f"{name}: encoding: comment is not UTF-8"]


C_ESCAPES = {"a": 7, "b": 8, "t": 9, "n": 10, "v": 11, "f": 12, "r": 13, '"': 34, "\\": 92}


def git(root: Path, *args: str) -> str:
    p = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if p.returncode != 0:
        raise RuntimeError("git {} failed: {}".format(" ".join(args), p.stderr.strip()))
    return p.stdout


def git_bytes(root: Path, *args: str) -> bytes:
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if p.returncode != 0:
        raise RuntimeError("git {} failed: {}".format(" ".join(args), p.stderr.decode("utf-8", "replace").strip()))
    return p.stdout


def scan_text(path: str, text: str) -> list[str]:
    out: list[str] = []
    if path in SELF_EXEMPT:
        return out
    license_text = Path(path).name in LICENSE_FILES or Path(path).parent.name == "LICENSES"
    rules = [(name, rx) for name, rx, in_license in CONTENT_RULES if in_license or not license_text]
    for n, line in enumerate(text.split("\n"), 1):
        for name, hit in _line_hits(line, rules):
            out.append(f"{path}:{n}: {name}: {hit[:60]!r}")
    return out


def _line_hits(line: str, rules: Sequence[tuple[str, re.Pattern[str]]]) -> list[tuple[str, str]]:
    """The (rule name, matched text) of each rule that finds something in one line, after its allowed phrases."""
    hits = []
    for name, rx in rules:
        m = rx.search(line)
        if not m:
            continue
        allow = LINE_ALLOW.get(name)
        if allow and allow.search(line):
            # remove the allowed phrase and look again, so one allowed phrase does not hide another hit
            m = rx.search(allow.sub("", line))
            if not m:
                continue
        hits.append((name, m.group(0)))
    return hits


def scan_tree(root: Path) -> list[str]:
    findings = []
    files = [x for x in git(root, "ls-files", "-z").split("\0") if x]
    for f in files:
        if WORK_FILE_NAMES.search(f):
            findings.append(f"{f}: work-file: tracked file looks like a work or secret file")
        p = root / f
        try:
            data = p.read_bytes()
        except OSError:
            findings.append(f"{f}: unreadable")
            continue
        if is_zip(f, data):
            findings.extend(scan_zip(f, data))
            continue
        if b"\0" in data:
            # a binary file, or text in UTF-16: its content cannot be read as UTF-8 text, so it is not let through
            if binary_allowed(f):
                findings.extend(scan_binary(f, data))
            else:
                findings.append(f"{f}: binary: tracked file has a NUL byte")
            continue
        if data.startswith(b"\xef\xbb\xbf"):
            findings.append(f"{f}: bom: byte order mark")
        if b"\r" in data and not f.endswith((".cmd", ".bat")):
            findings.append(f"{f}: line-ending: carriage return")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            findings.append(f"{f}: encoding: not UTF-8")
            continue
        findings += scan_text(f, text)
    return findings


def scan_history(root: Path, revisions: str = "HEAD") -> list[str]:
    """The commits of `revisions` (as `git rev-list` reads it): every commit reachable from HEAD by default, or the
    commits a pull request adds, `BASE..HEAD`."""
    findings = []
    shas = git(root, "rev-list", revisions).split()
    opened: set[str] = set()
    for sha in shas:
        short = sha[:9]
        parents, author, body = git(root, "show", "-s", "--format=%P%x00%an <%ae>%x00%B", sha).split("\0", 2)
        trailers = TRAILER.findall(body)
        dependabot = author == DEPENDABOT_AUTHOR
        signer = DEPENDABOT_SIGN_OFF if dependabot else author
        if len(parents.split()) > 1:
            findings.append(f"{short}: merge-commit: a merge commit is not accepted: {MERGE_RULE}")
        elif trailers.count(signer) > 1:
            findings.append(
                f"{short}: commit-trailer: the author {author} is signed off {trailers.count(signer)} times, "
                f"as a squash merge of several commits writes it: {MERGE_RULE}"
            )
        elif trailers.count(signer) != 1:
            findings.append(
                f"{short}: commit-trailer: the author {author} is not signed off once: Signed-off-by lines {trailers!r}"
            )
        # The bot writes its message from the release notes of the dependency, which follow other rules, so only the
        # secret and the personal rules read it; what its commit changes is scanned below like any other commit.
        findings += _message_findings(short, body, dependabot=dependabot)
        # the added lines and the names of files of the commit
        names = git(root, *HISTORY_GIT, "show", "--name-only", "-z", "--no-renames", "--format=", sha).split("\0")
        for f in names:
            f = f.strip("\n")
            if f and WORK_FILE_NAMES.search(f):
                findings.append(f"{short}: work-file: {f}")
        findings += _diff_findings(short, git(root, *HISTORY_GIT, "show", *HISTORY_DIFF, sha))
        findings += _zip_blob_findings(root, short, sha, parents.split(), opened)
    return findings


def _zip_blob_findings(root: Path, short: str, sha: str, parents: list[str], opened: set[str]) -> list[str]:
    """Each zip archive the commit adds or changes against its first parent, opened from its blob as the tree scan
    opens one. A blob already opened for another commit is not opened again."""
    findings: list[str] = []
    base = [parents[0], sha] if parents else ["--root", "--no-commit-id", sha]
    raw = git_bytes(root, *HISTORY_GIT, "diff-tree", "-r", "-z", "--no-renames", "--diff-filter=AM", *base)
    # with -z each change is a status record ":mode mode old new X" followed by its path
    fields = raw.split(b"\0")
    for meta, path in zip(fields[0::2], fields[1::2], strict=False):
        status = meta.decode("ascii", "replace").split()
        name = path.decode("utf-8", "replace")
        if len(status) < 5 or not binary_allowed(name) or status[3] in opened:
            continue
        opened.add(status[3])
        data = git_bytes(root, "cat-file", "blob", status[3])
        if not is_zip(name, data):
            continue  # its added lines are read as text with the rest of the diff
        for x in scan_zip(name, data):
            findings.append(f"{short}: history: {x}")
    return findings


def _diff_findings(short: str, diff: str) -> list[str]:
    """The added lines of one commit's diff, each scanned as a line of the file it belongs to. A header line counts
    only before the first hunk of a file, so an added line that starts with "++" is not taken for one, and an added
    line with no file is a finding rather than skipped."""
    findings: list[str] = []
    current: str | None = None
    in_header = False
    for line in diff.split("\n"):
        if line.startswith("diff --git "):
            current, in_header = None, True
        elif in_header and line.startswith("+++ "):
            name = line[4:].rstrip("\t")
            name = _unquote(name) if name.startswith('"') else name
            current = name[2:] if name.startswith("b/") else None
        elif in_header and line.startswith("@@"):
            in_header = False
        elif not in_header and line.startswith("+"):
            if current is None:
                findings.append(f"{short}: history: an added line with no file header")
                continue
            if "\0" in line and not binary_allowed(current):
                findings.append(f"{short}: history: binary: a NUL byte in {current}")
            for x in scan_text(current, line[1:]):
                findings.append(f"{short}: history: {x.split(':', 2)[2].strip()} in {current}")
    return findings


def _unquote(name: str) -> str:
    """A name as git quotes it ("b/a\\tb.md", with C escapes and octal bytes), unquoted."""
    body, out, i = name[1:-1], bytearray(), 0
    while i < len(body):
        c = body[i]
        if c != "\\" or i + 1 == len(body):
            out += c.encode("utf-8")
            i += 1
        elif body[i + 1] in "01234567":
            out.append(int(body[i + 1 : i + 4], 8) & 0xFF)
            i += 4
        else:
            n = body[i + 1]
            out += bytes([C_ESCAPES[n]]) if n in C_ESCAPES else n.encode("utf-8")
            i += 2
    return out.decode("utf-8", errors="replace")


def _message_findings(short: str, body: str, *, dependabot: bool = False) -> list[str]:
    """The rules a commit message is held to: the secret and the personal rules for every message, Dependabot's
    included, and the wording rules for every message but Dependabot's, which it writes from the release notes of the
    dependency. Git does not authenticate an author, so a message under that name is not let through unread."""
    names = SECRET_RULES + (PERSONAL_RULES if dependabot else MESSAGE_WORDING_RULES)
    rules = [(n, r) for n, r, _ in CONTENT_RULES if n in names]
    findings: list[str] = []
    seen: set[str] = set()
    for line in body.split("\n"):
        if dependabot and line == f"Signed-off-by: {DEPENDABOT_SIGN_OFF}":
            continue
        for name, hit in _line_hits(line, rules):
            if name in seen:
                continue
            seen.add(name)
            hint = ": " + MERGE_RULE if hit.lower() == "co-authored-by" else ""
            findings.append(f"{short}: commit-message: {name}: {hit[:60]!r}{hint}")
    return findings


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--history", action="store_true", help="also scan every commit reachable from HEAD")
    ap.add_argument(
        "--range",
        metavar="BASE..HEAD",
        help="scan the history of these commits only, the ones a pull request or a push adds (implies --history)",
    )
    args = ap.parse_args(argv)
    root = Path(args.root)
    findings = scan_tree(root)
    if args.range:
        if not re.fullmatch(r"[0-9a-f]{7,64}\.\.[0-9a-f]{7,64}", args.range):
            ap.error("--range takes two commit ids, BASE..HEAD")
        findings += scan_history(root, args.range)
    elif args.history:
        findings += scan_history(root)
    for x in findings:
        print("FOUND", x)
    print(f"findings: {len(findings)}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())

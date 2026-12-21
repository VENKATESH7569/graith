"""Read haud rule files and check them.

Two kinds of rule file:

- ``.lp``: answer-set programming denials, ``:- body.``, as haud reads them.
  ``%`` starts a comment.
- ``.txt``: English rules, one per line, translated by haud's templates.
  ``#`` starts a comment line.

graith carries its own syntax check for denials, so ``graith verify`` works
without haud installed. When haud is importable, rules are also compiled
with :func:`haud.compile_rules`, which is the check that counts at run time.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

ASP_SUFFIXES = {".lp", ".asp"}
ENGLISH_SUFFIXES = {".txt", ".rules"}


class RuleSyntaxError(ValueError):
    pass


@dataclass
class RuleFile:
    path: str
    kind: str  # "asp" or "english"
    rules: list[str] = field(default_factory=list)


# -- a small parser for haud's denial subset ---------------------------------

_TOKEN = re.compile(
    r"\s*(?:(?P<imp>:-)|(?P<op><=|>=|!=|<>|==|=|<|>)|(?P<num>-?\d+)|(?P<var>[A-Z_][A-Za-z0-9_]*)"
    r"|(?P<name>[a-z][A-Za-z0-9_]*)|(?P<str>\"[^\"]*\")|(?P<punct>[(),.]))"
)


def _tokens(text: str) -> list[tuple[str, str]]:
    out, i = [], 0
    text = text.rstrip()
    while i < len(text):
        m = _TOKEN.match(text, i)
        if not m or m.end() == i:
            raise RuleSyntaxError(f"unexpected character {text[i:i + 10]!r}")
        kind = m.lastgroup
        out.append((kind, m.group(kind)))
        i = m.end()
    return out


class _Parser:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self, k=0):
        j = self.i + k
        return self.t[j] if j < len(self.t) else ("eof", "")

    def take(self, kind=None, value=None):
        tok = self.peek()
        if (kind and tok[0] != kind) or (value and tok[1] != value):
            want = value or kind
            raise RuleSyntaxError(f"expected {want!r}, found {tok[1] or 'end of rule'!r}")
        self.i += 1
        return tok

    def denial(self):
        self.take("imp")
        self.literal()
        while self.peek() == ("punct", ","):
            self.take()
            self.literal()
        self.take("punct", ".")
        if self.peek()[0] != "eof":
            raise RuleSyntaxError(f"text after the end of the rule: {self.peek()[1]!r}")

    def literal(self):
        if self.peek() == ("name", "not"):
            self.take()
            self.atom()
            return
        # comparison or atom
        if self.peek()[0] == "name" and self.peek(1)[0] != "op":
            self.atom()
            return
        self.term()
        self.take("op")
        self.term()

    def atom(self):
        self.take("name")
        if self.peek() == ("punct", "("):
            self.args()

    def args(self):
        self.take("punct", "(")
        self.term()
        while self.peek() == ("punct", ","):
            self.take()
            self.term()
        self.take("punct", ")")

    def term(self):
        kind, _ = self.peek()
        if kind in ("num", "var", "str"):
            self.take()
        elif kind == "name":
            self.atom()  # constant or function term
        elif self.peek() == ("punct", "("):
            self.args()  # tuple
        else:
            raise RuleSyntaxError(f"expected a term, found {self.peek()[1] or 'end of rule'!r}")


def check_denial(rule: str) -> None:
    """Raise :class:`RuleSyntaxError` unless ``rule`` is one well-formed denial."""
    _Parser(_tokens(rule)).denial()
    body = rule.split(":-", 1)[1]
    # Safety: a variable in a 'not' literal or a comparison must occur in a positive atom.
    positive, guarded = set(), set()
    for lit in _split_body(body.rstrip().rstrip(".")):
        lit = lit.strip()
        names = set(re.findall(r"(?<![A-Za-z0-9_\"])([A-Z][A-Za-z0-9_]*)", lit))
        if lit.startswith("not ") or re.search(r"<=|>=|!=|<>|==|=|<|>", lit) and not re.match(r"^[a-z]", lit):
            guarded |= names
        else:
            positive |= names
    unsafe = sorted(guarded - positive)
    if unsafe:
        raise RuleSyntaxError(f"unsafe variable(s) {', '.join(unsafe)}: they must occur in a positive atom")


def _split_body(body: str) -> list[str]:
    parts, depth, cur = [], 0, []
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return parts


def split_program(text: str) -> list[str]:
    """Split an ASP file into statements (comments removed)."""
    lines = [ln.split("%", 1)[0] for ln in text.splitlines()]
    text = " ".join(ln.strip() for ln in lines if ln.strip())
    stmts, depth, cur = [], 0, []
    for ch in text:
        cur.append(ch)
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "." and depth == 0:
            stmts.append("".join(cur).strip())
            cur = []
    rest = "".join(cur).strip()
    if rest:
        stmts.append(rest)  # missing final '.': check_denial reports it
    return stmts


def read_rule_file(path: str | Path, rel: str | None = None) -> RuleFile:
    path = Path(path)
    rel = rel or path.name
    text = path.read_text(encoding="utf-8")
    if path.suffix in ASP_SUFFIXES:
        return RuleFile(rel, "asp", split_program(text))
    if path.suffix in ENGLISH_SUFFIXES:
        rules = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        return RuleFile(rel, "english", rules)
    raise RuleSyntaxError(f"{rel}: unknown rule file type {path.suffix!r} (use .lp for ASP, .txt for English)")


def haud_available() -> bool:
    try:
        import haud  # noqa: F401
    except ImportError:
        return False
    return True


def check_rule_file(rf: RuleFile) -> tuple[list[str], list[str]]:
    """Check one rule file. Returns ``(errors, notes)``."""
    errors, notes = [], []
    if not rf.rules:
        errors.append(f"{rf.path}: no rules")
        return errors, notes
    if rf.kind == "asp":
        for r in rf.rules:
            try:
                check_denial(r)
            except RuleSyntaxError as e:
                errors.append(f"{rf.path}: {r!r}: {e}")
    if haud_available():
        import haud

        try:
            compiled = haud.compile_rules(rf.rules)
            notes.append(f"{rf.path}: {len(compiled)} rule(s) compiled by haud")
        except Exception as e:  # haud raises ValueError subclasses; report any failure
            errors.append(f"{rf.path}: haud could not compile the rules: {e}")
    elif rf.kind == "english":
        notes.append(f"{rf.path}: English rules need haud to translate; haud is not installed, so not checked")
    return errors, notes

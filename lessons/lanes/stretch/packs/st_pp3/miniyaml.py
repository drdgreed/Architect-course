"""A small parser for the YAML subset that CI workflow files use. Provided.

Supports: comments, nested mappings, lists of scalars and of mappings, quoted and plain scalars, true/false/null,
integers, flow lists like [a, b], and `|`, `|-` and `|+` block scalars (edited after the code review: chomping is honoured and a line
indented below the first line of a block is an error). It does NOT support anchors, multi-document files, tabs,
`>` folding or flow mappings, and it raises ValueError on anything it cannot read. The key `on` stays the string
"on" (some YAML libraries turn it into True). It exists so the pack needs only the standard library.
"""
import re

_KV = re.compile(r"""^([A-Za-z0-9_.\-/]+|"[^"]*"|'[^']*')\s*:(\s+(.*))?$""")


def _strip_comment(s):
    out, q = [], None
    for i, ch in enumerate(s):
        if q:
            if ch == q:
                q = None
        elif ch in "\"'" and (i == 0 or s[i - 1] in " ([,:"):
            q = ch
        elif ch == "#" and (i == 0 or s[i - 1] == " "):
            break
        out.append(ch)
    return "".join(out).rstrip()


def _scalar(s):
    s = s.strip()
    if s == "" or s in ("null", "~"):
        return None
    if s in ("true", "false"):
        return s == "true"
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    if re.match(r"^-?\d+$", s):
        return int(s)
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        return [_scalar(x) for x in inner.split(",")] if inner else []
    if s.startswith("{") or s[0] in "&*!":
        raise ValueError("unsupported YAML construct: %r" % s)
    return s


class _Parser(object):
    def __init__(self, text):
        if "\t" in "".join(l[:len(l) - len(l.lstrip())] for l in text.split("\n")):
            raise ValueError("tabs are not allowed for indentation")
        self.lines = text.split("\n")
        self.i = 0

    def peek(self):
        while self.i < len(self.lines):
            raw = self.lines[self.i]
            body = raw.strip()
            if body and not body.startswith("#"):
                return len(raw) - len(raw.lstrip()), _strip_comment(body)
            self.i += 1
        return None

    def block(self, indent):
        t = self.peek()
        if t is None:
            return None
        return self.seq(t[0]) if (t[1].startswith("- ") or t[1] == "-") else self.mapping(t[0])

    def mapping(self, indent):
        d = {}
        while True:
            t = self.peek()
            if t is None or t[0] < indent:
                break
            if t[0] > indent:
                raise ValueError("unexpected indent at line %d" % (self.i + 1))
            if t[1].startswith("- "):
                break
            m = _KV.match(t[1])
            if not m:
                raise ValueError("cannot read line %d: %r" % (self.i + 1, t[1]))
            key = m.group(1).strip("\"'")
            rest = (m.group(3) or "").strip()
            if key in d:
                raise ValueError("duplicate key %r at line %d" % (key, self.i + 1))
            self.i += 1
            d[key] = self.value(rest, indent)
        return d

    def value(self, rest, indent):
        if rest in ("|", "|-", "|+"):
            return self.literal(indent, rest)
        if rest == "":
            t = self.peek()
            if t and (t[0] > indent or (t[0] == indent and t[1].startswith("- "))):
                return self.block(t[0])
            return None
        return _scalar(rest)

    def literal(self, indent, style="|"):
        """A block scalar. `|` clips to one trailing newline, `|-` strips it, `|+` keeps trailing blank lines.
        A line indented less than the first line of the block is an error, not a silently shortened line."""
        out, block_indent = [], None
        while self.i < len(self.lines):
            raw = self.lines[self.i]
            if raw.strip() == "":
                out.append("")
                self.i += 1
                continue
            ind = len(raw) - len(raw.lstrip())
            if ind <= indent:
                break
            if block_indent is None:
                block_indent = ind
            elif ind < block_indent:
                raise ValueError("block scalar line %d is indented less than its first line" % (self.i + 1))
            out.append(raw[block_indent:])
            self.i += 1
        if style == "|+":
            if self.i >= len(self.lines) and out and out[-1] == "":
                out.pop()          # the empty piece after the file's final newline is not a blank line
            return "\n".join(out) + "\n" if out else ""
        while out and out[-1] == "":
            out.pop()
        if not out:
            return ""
        return "\n".join(out) + ("" if style == "|-" else "\n")

    def seq(self, indent):
        out = []
        while True:
            t = self.peek()
            if t is None or t[0] != indent or not (t[1].startswith("- ") or t[1] == "-"):
                break
            rest = t[1][2:].strip() if len(t[1]) > 1 else ""
            if rest and _KV.match(rest) and not rest[0] in "\"'":
                self.lines[self.i] = " " * (indent + 2) + rest
                out.append(self.mapping(indent + 2))
            elif rest == "":
                self.i += 1
                out.append(self.block(indent + 2) if self.peek() and self.peek()[0] > indent else None)
            else:
                self.i += 1
                out.append(_scalar(rest))
        return out


def load(text):
    p = _Parser(text)
    v = p.block(0)
    if p.peek() is not None:
        raise ValueError("unparsed content at line %d" % (p.i + 1))
    return v

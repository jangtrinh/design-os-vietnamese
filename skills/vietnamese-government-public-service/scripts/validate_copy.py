#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# synced from shared/scripts/validate_copy.py (a006a91dacb9bfe6) — edit shared/ source, not this copy
"""DESIGN:OS Vietnamese Copy, Typography, & Compliance Validator (vi-VN).

Pure Python 3.9+ standard library. Zero external pip dependencies.

Usage:
    python3 validate_copy.py copy.md
    python3 validate_copy.py src/messages/ --register ux-microcopy --strict
    python3 validate_copy.py copy.md --doctype commit
    python3 validate_copy.py copy.md --json
    python3 validate_copy.py copy.md --fix             # repairs NFC violations in place
    python3 validate_copy.py copy.md --fix-tone new    # normalizes oa/oe/uy to kiểu mới (or old)

Exit codes:
    0 = clean (or warnings only without --strict)
    1 = errors present (or any warning when --strict is set)
    2 = invalid CLI arguments or missing target files (also when only some are missing;
        the files that do exist are still checked and reported)
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import unicodedata
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

ERROR = "error"
WARN = "warning"

EXCLUDED_DIRS = frozenset({
    ".git", ".hg", ".svn", "node_modules", ".next", ".nuxt", "dist", "build", "out",
    "target", "vendor", ".venv", "venv", "__pycache__", ".cache", ".turbo", ".yarn",
    "coverage", ".pytest_cache", ".mypy_cache", ".tox", "_evidence",
})

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
REF_DIR = SKILL_DIR / "references"

DEFAULT_EXTENSIONS = (
    ".md", ".mdx", ".markdown", ".txt", ".json", ".html", ".htm",
    ".yaml", ".yml", ".ts", ".tsx", ".js", ".jsx", ".vue", ".svelte", ".css",
)

DEFAULT_REGISTERS: Dict[str, dict] = {
    "ux-microcopy":    {"expects": "bạn",           "forbids": ("quý khách", "quý vị", "mày", "cậu")},
    "saas":            {"expects": "bạn",           "forbids": ("quý khách", "quý vị")},
    "re":              {"expects": "quý khách",     "forbids": ("bạn", "mình", "cả nhà")},
    "formal":          {"expects": "quý vị",        "forbids": ("bạn", "mình", "cả nhà")},
    "consult":         {"expects": "anh/chị",       "forbids": ("bạn", "quý vị")},
    "b2b":             {"expects": "anh/chị",       "forbids": ("bạn", "quý vị", "cả nhà")},
    "zns":             {"expects": "quý khách",     "forbids": ("bạn", "mình", "cả nhà")},
    "press":           {"expects": "quý vị",        "forbids": ("bạn", "mình", "bọn mình", "cả nhà")},
    "livestream":      {"expects": "cả nhà",        "forbids": ("quý vị", "quý khách")},
    "eng-impersonal":  {"expects": "",              "forbids": ("bạn", "quý khách", "quý vị", "anh/chị", "em", "con")},
    "eng-readme":      {"expects": "bạn",           "forbids": ("quý khách", "quý vị")},
    "finance-formal":  {"expects": "quý khách",     "forbids": ("bạn", "mình", "cả nhà")},
    "edu-k12":            {"expects": "em",            "forbids": ("bạn", "quý khách", "quý vị")},
    "edu-k12-primary":    {"expects": "con",           "forbids": ("bạn", "quý khách", "quý vị", "em")},
    "edu-preschool":      {"expects": "con",           "forbids": ("bạn", "quý khách", "quý vị", "em")},
    "edu-parent":         {"expects": "quý phụ huynh", "forbids": ("bạn", "mình", "quý khách", "em", "con")},
    "edu-uni":            {"expects": "",              "forbids": ("bạn", "con", "em", "quý khách")},
    "edu-postgrad":       {"expects": "",              "forbids": ("bạn", "con", "em", "quý khách", "mình", "cả nhà")},
    "gov-admin":          {"expects": "",              "forbids": ("bạn", "mình", "em", "con", "cả nhà")},
    "healthcare":         {"expects": "quý khách",     "forbids": ("bạn", "mình", "cả nhà")},
    "healthcare-clinical":{"expects": "",              "forbids": ("bạn", "mình", "cả nhà", "cậu", "mày")},
    "legal-contract":     {"expects": "",              "forbids": ("bạn", "mình", "cả nhà", "em", "con", "cậu")},
    "hospitality-luxury": {"expects": "quý khách",     "forbids": ("bạn", "mình", "cả nhà", "cậu", "mày")},
    "hr-candidate":       {"expects": "anh/chị",       "forbids": ("mày", "cậu", "con", "cả nhà")},
    "realestate-luxury":  {"expects": "quý khách",     "forbids": ("bạn", "mình", "cả nhà", "cậu", "mày")},
    "construction-b2b":   {"expects": "",              "forbids": ("bạn", "mình", "cả nhà", "em", "con", "cậu", "mày")},
    "ecommerce-shopper":  {"expects": "bạn",           "forbids": ("quý vị", "mày", "cậu")},
    "public-citizen":     {"expects": "ông/bà",        "forbids": ("bạn", "mình", "cả nhà", "cậu", "mày")},
    "insurance-policyholder": {"expects": "quý khách", "forbids": ("bạn", "mình", "cả nhà", "cậu", "mày")},
    "infosec-advisory":   {"expects": "",              "forbids": ("mình", "cả nhà", "cậu", "mày", "em", "con")},
    "crisis-comms":       {"expects": "quý vị",        "forbids": ("bạn", "mình", "cả nhà", "cậu", "mày")},
}

FORMAL_PRONOUNS = ("quý khách", "quý vị", "quý phụ huynh")
CASUAL_PRONOUNS = ("bạn",)

# Non-pronoun compound words containing "bạn", "quý" or "con" that must never trigger PRO001/PRO002.
# "con" is a noun when it is a classifier ("con số", "con trỏ") or a "child/sub-" suffix
# ("thư mục con", "tiến trình con"); it stays a pronoun when it addresses the reader ("Con hãy…").
PRONOUN_COMPOUND_EXEMPT_RE = re.compile(
    r"(?<!\w)(?:"
    # Heads that are also verbs or school nouns (cái gì, lắc đầu, khóa, nhóm, lệnh, khối, hàm) are
    # left out on purpose; "con dấu bài", "con trỏ giúp", "lớp con học", "tập con nộp" are address.
    r"con\s+(?:số|người|đường|chip|bot|tem|mắt|vật|tàu|thuyền|sông|dao|dốc|ốc|vít|lăn|chuột|"
    r"dấu(?!\s+bài(?!\w))|trỏ(?!\s+(?:giúp|cho\s+(?:mẹ|bố|ba|má|cô|thầy|bà|ông))(?!\w)))|"
    r"lớp\s+con(?!\s+học(?!\w))|tập\s+con(?!\s+nộp(?!\w))|"
    r"(?:công\s+ty|tiến\s+trình|thư\s+mục|mục|bảng|chuỗi|nút|node|phần\s+tử|luồng|mạng|"
    r"tên\s+miền|miền|module|component|tác\s+vụ|task|trang|menu|cửa\s+sổ|nhánh|"
    r"đồ\s+thị|cây|quy\s+trình|danh\s+mục|tài\s+khoản|biểu\s+mẫu)\s+con|"
    r"bạn\s+(?:bè|đọc|hàng|đời|học|đồng\s+hành|hữu|nhỏ|trai|gái|diễn|tình|thân|đường|cùng\s+phòng|cùng\s+lớp|tri\s+kỷ)|"
    r"(?:kết|tình|nhóm|hội|cùng|người|những\s+người|một\s+người|các\s+người)\s+bạn|"
    r"quý\s+(?:giá|hiếm|báu|trọng|mến|nhân|tộc|danh|tính|I|II|III|IV|1|2|3|4|đầu|cuối|này|trước|sau|tới|vừa\s+qua|cơ\s+quan|công\s+ty|doanh\s+nghiệp|đối\s+tác|đơn\s+vị)"
    r")(?!\w)",
    re.IGNORECASE,
)


class Finding:
    __slots__ = ("rule", "severity", "path", "line", "col", "text", "message", "hint")

    def __init__(self, rule: str, severity: str, path: pathlib.Path, line: int,
                 col: int, text: str, message: str, hint: str = ""):
        self.rule = rule
        self.severity = severity
        self.path = path
        self.line = line
        self.col = col
        self.text = text
        self.message = message
        self.hint = hint

    def as_dict(self) -> dict:
        return {
            "rule": self.rule,
            "severity": self.severity,
            "file": str(self.path),
            "line": self.line,
            "column": self.col,
            "text": self.text,
            "message": self.message,
            "hint": self.hint,
        }

    def render(self) -> str:
        tag = "error" if self.severity == ERROR else "warn "
        head = f"{self.path}:{self.line}:{self.col}: {tag} {self.rule}  {self.message}"
        if self.hint:
            head += f"\n      → {self.hint}"
        return head


def unreadable(path: pathlib.Path, exc: Exception) -> Finding:
    hint = "save the file as UTF-8, then check it again" if isinstance(exc, UnicodeDecodeError) else ""
    return Finding("IO001", ERROR, path, 1, 1, "", f"cannot read UTF-8 file: {exc}", hint)


# --------------------------------------------------------------------------- #
# Markdown Table Parsing
# --------------------------------------------------------------------------- #
def _table_with_header(text: str, marker: str) -> Tuple[List[str], List[List[str]]]:
    idx = text.find(marker)
    if idx == -1:
        return [], []
    rows: List[List[str]] = []
    started = False
    for raw in text[idx + len(marker):].splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            if started:
                break
            continue
        started = True
        if set(line) <= set("|-: "):
            continue
        cells = [
            c.replace(r"\|", "|").strip()
            for c in re.split(r"(?<!\\)\|", line)[1:-1]
        ]
        if cells:
            rows.append(cells)
    if not rows:
        return [], []
    return [c.strip().lower() for c in rows[0]], rows[1:]


def _table_after_marker(text: str, marker: str) -> List[List[str]]:
    return _table_with_header(text, marker)[1]


def _severity_column(header: Sequence[str]) -> int:
    for i, cell in enumerate(header):
        if cell in ("severity", "mức độ"):
            return i
    return -1


def _parse_severity(cell: str) -> Optional[str]:
    value = _unwrap(cell).lower()
    if value in ("error", "lỗi"):
        return ERROR
    if value in ("warn", "warning", "cảnh báo"):
        return WARN
    return None


def _unwrap(cell: str) -> str:
    return cell.strip().strip("`").strip()


def _split_alternatives(cell: str) -> List[str]:
    return [
        _unwrap(part)
        for part in cell.split("/")
        if _unwrap(part) and _unwrap(part) != "—"
    ]


BUILTIN_CALQUES: Tuple[Tuple[str, str, str, str], ...] = (
    ("làm ơn nhập của bạn mật khẩu", "Vui lòng nhập mật khẩu của bạn", "builtin", ERROR),
    ("của bạn mật khẩu", "mật khẩu của bạn", "builtin", ERROR),
    ("của bạn tài khoản", "tài khoản của bạn", "builtin", ERROR),
    ("làm ơn nhập", "Vui lòng nhập", "builtin", ERROR),
)

DOMAIN_SKILL_MAP: Dict[str, str] = {
    "ux": "vn-design-system-ux",
    "vn-design-system-ux": "vn-design-system-ux",
    "landing": "vietnamese-landing-copy",
    "vietnamese-landing-copy": "vietnamese-landing-copy",
    "tech": "vietnamese-tech-writing",
    "vietnamese-tech-writing": "vietnamese-tech-writing",
    "biz": "vietnamese-business-comms",
    "business": "vietnamese-business-comms",
    "vietnamese-business-comms": "vietnamese-business-comms",
    "finance": "vietnamese-finance-copy",
    "vietnamese-finance-copy": "vietnamese-finance-copy",
    "edu": "vietnamese-education-copy",
    "education": "vietnamese-education-copy",
    "vietnamese-education-copy": "vietnamese-education-copy",
    "healthcare": "vietnamese-healthcare-copy",
    "medical": "vietnamese-healthcare-copy",
    "vietnamese-healthcare-copy": "vietnamese-healthcare-copy",
    "legal": "vietnamese-legal-contracts",
    "contracts": "vietnamese-legal-contracts",
    "vietnamese-legal-contracts": "vietnamese-legal-contracts",
    "hospitality": "vietnamese-hospitality-travel",
    "travel": "vietnamese-hospitality-travel",
    "vietnamese-hospitality-travel": "vietnamese-hospitality-travel",
    "hr": "vietnamese-hr-recruitment",
    "recruitment": "vietnamese-hr-recruitment",
    "vietnamese-hr-recruitment": "vietnamese-hr-recruitment",
    "realestate": "vietnamese-real-estate-construction",
    "construction": "vietnamese-real-estate-construction",
    "vietnamese-real-estate-construction": "vietnamese-real-estate-construction",
    "ecommerce": "vietnamese-ecommerce-retail",
    "retail": "vietnamese-ecommerce-retail",
    "vietnamese-ecommerce-retail": "vietnamese-ecommerce-retail",
    "gov": "vietnamese-government-public-service",
    "public-service": "vietnamese-government-public-service",
    "vietnamese-government-public-service": "vietnamese-government-public-service",
    "insurance": "vietnamese-insurance-insurtech",
    "insurtech": "vietnamese-insurance-insurtech",
    "vietnamese-insurance-insurtech": "vietnamese-insurance-insurtech",
    "cybersecurity": "vietnamese-cybersecurity-infosec",
    "infosec": "vietnamese-cybersecurity-infosec",
    "vietnamese-cybersecurity-infosec": "vietnamese-cybersecurity-infosec",
    "media": "vietnamese-media-journalism-pr",
    "journalism": "vietnamese-media-journalism-pr",
    "pr": "vietnamese-media-journalism-pr",
    "vietnamese-media-journalism-pr": "vietnamese-media-journalism-pr",
}


class Blocklists:
    """Calques, superlative patterns, and register profiles loaded from Markdown."""

    def __init__(self, ref_dir: "pathlib.Path | Sequence[pathlib.Path]" = REF_DIR):
        self.calques: List[tuple] = list(BUILTIN_CALQUES)
        self.superlatives: List[tuple] = []
        self.registers: Dict[str, dict] = dict(DEFAULT_REGISTERS)
        self.missing: List[str] = []
        ref_dirs = [ref_dir] if isinstance(ref_dir, pathlib.Path) else list(ref_dir)
        resolved_targets = {d.resolve() for d in ref_dirs if d.exists()}
        shared_loaded = False
        for candidate_shared in (
            SKILL_DIR / "references" if SKILL_DIR.name == "shared" else None,
            SKILL_DIR.parent / "shared" / "references",
            SKILL_DIR.parent.parent / "shared" / "references",
        ):
            if candidate_shared is not None and candidate_shared.is_dir():
                if candidate_shared.resolve() not in resolved_targets:
                    self._load_glossary(candidate_shared / "glossary.md")
                    self._load_banned(candidate_shared / "banned-phrases.md")
                    shared_loaded = True
                break
        for rdir in ref_dirs:
            self._load_glossary(rdir / "glossary.md", optional=shared_loaded)
            self._load_banned(rdir / "banned-phrases.md", optional=shared_loaded)
            self._load_registers(rdir / "register-matrix.md", optional=True)
        # Deduplicate calques while preserving order
        deduped_calques: List[tuple] = []
        seen_calques: set = set()
        for phrase, suggestion, source, severity in self.calques:
            key = (phrase.lower(), suggestion.lower(), severity)
            if key not in seen_calques:
                seen_calques.add(key)
                deduped_calques.append((phrase, suggestion, source, severity))
        self.calques = deduped_calques

    def _read(self, path: pathlib.Path, optional: bool = False) -> Optional[str]:
        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            if not optional:
                self.missing.append(str(path))
            return None

    def _load_glossary(self, path: pathlib.Path, optional: bool = False) -> None:
        text = self._read(path, optional=optional)
        if text is None:
            return
        header, rows = _table_with_header(text, "<!-- machine-readable: glossary -->")
        sev_col = _severity_column(header)
        for row in rows:
            if len(row) < 3:
                continue
            bad, good = _unwrap(row[1]), row[2]
            alternatives = _split_alternatives(good)
            if not bad or bad == "—":
                continue
            if bad in alternatives:
                continue
            severity = _parse_severity(row[sev_col]) if 0 <= sev_col < len(row) else None
            self.calques.append((bad, " / ".join(alternatives), "glossary.md", severity))

    def _load_banned(self, path: pathlib.Path, optional: bool = False) -> None:
        text = self._read(path, optional=optional)
        if text is None:
            return
        header, rows = _table_with_header(text, "<!-- machine-readable: calques -->")
        sev_col = _severity_column(header)
        for row in rows:
            if len(row) < 2:
                continue
            bad, good = _unwrap(row[0]), _unwrap(row[1])
            severity = _parse_severity(row[sev_col]) if 0 <= sev_col < len(row) else None
            if bad and bad != "—":
                self.calques.append((bad, good, "banned-phrases.md", severity))
        for row in _table_after_marker(text, "<!-- machine-readable: superlatives -->"):
            if not row:
                continue
            pattern = _unwrap(row[0])
            note = row[2] if len(row) > 2 else ""
            try:
                self.superlatives.append((re.compile(pattern, re.IGNORECASE), note))
            except re.error as exc:
                print(
                    f"warning: bad superlative regex {pattern!r} in banned-phrases.md: {exc}",
                    file=sys.stderr,
                )

    def _load_registers(self, path: pathlib.Path, optional: bool = False) -> None:
        text = self._read(path, optional=optional)
        if text is None:
            return
        loaded = {}
        for row in _table_after_marker(text, "<!-- machine-readable: registers -->"):
            if len(row) < 3:
                continue
            name = _unwrap(row[0])
            if not name:
                continue
            forbids = tuple(
                _unwrap(part)
                for part in row[2].split(",")
                if _unwrap(part) and _unwrap(part) != "—"
            )
            loaded[name] = {"expects": _unwrap(row[1]), "forbids": forbids}
        if loaded:
            self.registers.update(loaded)

    def compiled_calques(self):
        for phrase, suggestion, source, severity in self.calques:
            body = r"[\s\u00A0]+".join(re.escape(w) for w in phrase.split())
            yield (
                re.compile(rf"(?<!\w){body}(?!\w)", re.IGNORECASE),
                phrase,
                suggestion,
                source,
                severity,
            )


# --------------------------------------------------------------------------- #
# Code, JSON Key & URL Masking
# --------------------------------------------------------------------------- #
FENCE_RE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
URL_RE = re.compile(r"(?:https?://|www\.)\S+")
JSON_KEY_RE = re.compile(r'(?:^|[{,])(\s*"(?:\\.|[^"\\])*"\s*:)')


def mask_code(lines: Sequence[str], is_markdown: bool, is_json: bool = False) -> List[str]:
    masked: List[str] = []
    in_fence = False
    for line in lines:
        if is_markdown and FENCE_RE.match(line):
            in_fence = not in_fence
            masked.append(" " * len(line))
            continue
        if in_fence:
            masked.append(" " * len(line))
            continue
        out = line
        if is_json:
            out = JSON_KEY_RE.sub(
                lambda m: m.group(0)[: m.start(1) - m.start(0)] + (" " * len(m.group(1))),
                out,
            )
        if is_markdown:
            out = INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), out)
        out = URL_RE.sub(lambda m: " " * len(m.group(0)), out)
        masked.append(out)
    return masked


VIETNAMESE_LETTERS = (
    "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ"
)
CODE_COPY_RE = re.compile(
    r"/\*.*?(?:\*/|\Z)|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`", re.DOTALL
)
JSON_STRING_RE = re.compile(r'"(?:\\.|[^"\\\n])*"')
# A comment is matched first so that “<script>” mentioned inside it does not open a block.
HTML_CODE_BLOCK_RE = re.compile(
    r"<!--.*?(?:-->|\Z)|<(style|script)\b[^>]*(?<!/)>(?P<code>.*?)(?=</\1|\Z)", re.DOTALL | re.IGNORECASE
)
HTML_TAG_RE = re.compile(
    r"</?[a-z][^\s\"'<>/=]*"
    r"(?:\s+[^\s\"'<>/=,%]+(?:\s*=\s*(?:\"[^\"]*\"|'[^']*'|\{[^{}]*\}|[^\s\"'<>=`]+))?)*\s*/?>",
    re.IGNORECASE,
)
# Inside a script, “a<b … c>d” is a comparison: only a tag whose attributes are all quoted counts.
QUOTED_TAG_RE = re.compile(
    r"</?[a-z][^\s\"'<>/=]*(?:\s+[^\s\"'<>/=]+=(?:\"[^\"]*\"|'[^']*'))*\s*/?>", re.IGNORECASE
)
HTML_ATTRIBUTE_RE = re.compile(r"([\w:@.-]+)\s*=\s*(\"[^\"]*\"|'[^']*')")
VISIBLE_ATTRIBUTES = ("alt", "title", "placeholder", "label", "content", "summary", "aria-label")
VIETNAMESE_COPY_RE = re.compile("[₫" + VIETNAMESE_LETTERS + "]|(?<![A-Za-z])(?:VND|vnd)\\b")


def _keep_only(regex: "re.Pattern[str]", text: str, is_copy) -> str:
    """Blank everything except the matches that are copy; length and line breaks stay the same."""
    out: List[str] = []
    end = 0
    for m in regex.finditer(text):
        if is_copy(m):
            out += [_blank(text[end:m.start()]), m.group(0)]
            end = m.end()
    return "".join(out) + _blank(text[end:])


def _blank(text: str) -> str:
    return re.sub(r"[^\n]", " ", text)


def _copy_in_code(text: str) -> str:
    """Comments and quoted strings of a style sheet or script that hold Vietnamese text or a price in đồng."""
    return _keep_only(CODE_COPY_RE, text, lambda m: VIETNAMESE_COPY_RE.search(m.group(0)))


def _copy_in_tag(match: "re.Match[str]") -> str:
    return _keep_only(
        HTML_ATTRIBUTE_RE, match.group(0),
        lambda m: m.group(1).lower() in VISIBLE_ATTRIBUTES or VIETNAMESE_COPY_RE.search(m.group(2)),
    )


def _copy_in_markup(text: str) -> str:
    out: List[str] = []
    end = 0
    for block in HTML_CODE_BLOCK_RE.finditer(text):
        if block.group("code") is None:
            continue
        out.append(HTML_TAG_RE.sub(_copy_in_tag, text[end:block.start("code")]))
        out.append(QUOTED_TAG_RE.sub(_copy_in_tag, _copy_in_code(block.group("code"))))
        end = block.end()
    return "".join(out) + HTML_TAG_RE.sub(_copy_in_tag, text[end:])


def mask_machine_numbers(lines: Sequence[str], masked: Sequence[str], suffix: str) -> List[str]:
    """Copy of ``masked`` for the number-format rules: numbers that only a machine reads are blanked.

    Quotes and tags are paired on the original ``lines``; ``masked`` has lost the quote after a URL.
    """
    if suffix not in (".css", ".json", ".xcstrings", ".html", ".htm", ".vue", ".svelte"):
        return list(masked)
    text = "\n".join(lines)
    if suffix == ".css":
        text = _copy_in_code(text)
    elif suffix in (".json", ".xcstrings"):
        text = _keep_only(JSON_STRING_RE, text, lambda m: True)
    else:
        text = _copy_in_markup(text)
    return [
        "".join(ch if seen != " " else " " for ch, seen in zip(line, visible))
        for line, visible in zip(masked, text.split("\n"))
    ]


# --------------------------------------------------------------------------- #
# Suppression Directives
# --------------------------------------------------------------------------- #
_END = r'[^>*"\n]*'
FILE_DISABLE_RE = re.compile(
    rf"(?:vlc|vncopy)-(?:disable|ignore):\s*({_END}?)(?:-->|\*/|\"|$)",
    re.IGNORECASE,
)
LINE_DISABLE_RE = re.compile(
    rf"(?:vlc|vncopy)-(?:disable|ignore)-line(?:\s*:?\s*({_END}?))?(?:-->|\*/|\"|$)",
    re.IGNORECASE,
)
PROOF_RE = re.compile(r"(?:<!--|//|/\*|#)\s*proof\s*:", re.IGNORECASE)
NEGATION_PREFIX_RE = re.compile(
    r"(?:không\s+phải\s+(?:là\s+)?|chưa\s+phải\s+(?:là\s+)?|đừng\s+tin\s+vào\s+|không\s+cam\s+kết\s+|"
    r"không\s+được(?:\s+phép)?\s+(?:quảng\s+cáo|tuyên\s+bố|cam\s+kết|dùng|sử\s+dụng)?\s*|"
    r"nghiêm\s+cấm\s+(?:quảng\s+cáo|tuyên\s+bố|cam\s+kết|dùng|sử\s+dụng)?\s*|"
    r"tránh\s+(?:viết|dùng|sử\s+dụng|quảng\s+cáo)\s+)(?:\S+\s+){0,4}$",
    re.IGNORECASE,
)
ORDINAL_SO_1_PREFIX_RE = re.compile(
    r"(?:bước|trang|điều|khoản|mục|phần|phụ\s+lục|bảng|hình|phương\s+án|kênh|cổng|lần|câu|bài|quyển|tập|"
    r"mẫu|cửa|quầy|tầng|phòng|nhóm|đội|ca|loại|cấp|mức|hạng\s+mục|giai\s+đoạn|đợt|ưu\s+tiên|nguyên\s+tắc|"
    r"quy\s+tắc|thứ\s+tự|vị\s+trí)\s+$",
    re.IGNORECASE,
)
BENIGN_DUY_NHAT_PREFIX_RE = re.compile(
    r"(?:một\s+lần|1\s+lần|mã\s+xác\s+thực|mã\s+otp|định\s+danh|khóa\s+chính|cửa\s+sổ|phiên)\s+$",
    re.IGNORECASE,
)
BENIGN_TOT_NHAT_PREFIX_RE = re.compile(
    r"(?:để\s+có\s+trải\s+nghiệm|trải\s+nghiệm|cố\s+gắng|nỗ\s+lực|chuẩn\s+bị)\s+$",
    re.IGNORECASE,
)


def _is_benign_superlative(line: str, start: int, matched: str) -> bool:
    prefix = line[max(0, start - 35):start]
    low = re.sub(r"\s+", " ", matched.strip().lower())
    if low in ("số 1", "số một") and ORDINAL_SO_1_PREFIX_RE.search(prefix):
        return True
    if low == "duy nhất" and BENIGN_DUY_NHAT_PREFIX_RE.search(prefix):
        return True
    if low == "tốt nhất" and BENIGN_TOT_NHAT_PREFIX_RE.search(prefix):
        return True
    return False


def file_disabled_rules(text: str) -> set:
    rules = set()
    for match in FILE_DISABLE_RE.finditer(text):
        tokens = [t.strip().upper() for t in re.split(r"[,\s]+", match.group(1) or "") if t.strip()]
        if not tokens:
            rules.add("ALL")
        else:
            rules.update(tokens)
    return rules


def line_disabled_rules(line: str) -> set:
    rules = set()
    for match in LINE_DISABLE_RE.finditer(line):
        tokens = [t.strip().upper() for t in re.split(r"[,\s]+", match.group(1) or "") if t.strip()]
        if not tokens:
            rules.add("ALL")
        else:
            rules.update(tokens)
    return rules


# --------------------------------------------------------------------------- #
# Universal Rule Patterns (v5.1 DESIGN:OS Engine)
# --------------------------------------------------------------------------- #
# Multi-domain high-confidence unaccented Vietnamese phrase detector (120+ phrases across UI, SaaS, Tech, Finance, Edu, Real Estate)
DIACRITIC_PHRASES = (
    # UI / UX / Auth / Controls
    "dang ky", "dang nhap", "dang xuat", "mat khau", "quen mat khau", "tai khoan",
    "cai dat", "thiet lap", "thong bao", "xac nhan", "huy bo", "luu thay doi",
    "khong the", "vui long", "he thong", "du lieu", "ung dung", "trang chu",
    "tim kiem", "tim hieu", "tim hieu them", "xem chi tiet", "xem them",
    "lien he", "ho va ten", "so dien thoai", "dia chi", "cam on", "gioi thieu",
    "san pham", "dich vu", "gio hang", "thanh toan", "mien phi", "bat dau ngay",
    "dung thu", "tai xuong", "tai len", "chia se", "sao chep", "xoa tai khoan",
    "trang thai", "ket qua", "danh sach", "cap nhat", "thanh cong", "that bai",
    # Business / E-commerce / Marketing
    "khach hang", "quy khach", "uu dai", "bao gia", "nhan bao gia", "so luong co han",
    "dat lich", "tu van", "chinh sach", "dieu khoan", "bao mat", "doi tra",
    "van chuyen", "giao hang", "don hang", "ma giam gia", "khuyen mai",
    # Real Estate & Architecture
    "can ho", "du an", "tien ich", "bat dong san", "mat bang", "phap ly",
    "chu dau tu", "tong quan", "nha mau", "tien do", "thiet ke", "vi tri",
    "lien ket vung",
    # Finance & Banking
    "chuyen khoan", "so du", "lai suat", "hoa don", "bao cao tai chinh",
    "thue gia tri gia tang", "nguoi thu huong", "sao ke", "tin dung", "khoan vay",
    # Education & EdTech (7-Tier: Mầm non -> Tiến sĩ)
    "hoc sinh", "sinh vien", "phu huynh", "giao vien", "bai tap", "kiem tra",
    "bang diem", "hoc ba", "ket qua hoc tap", "mam non", "mau giao", "luan van",
    "luan an", "nghien cuu sinh", "khoa luan tot nghiep",
    # Healthcare, Legal, Hospitality & HR
    "kham chua benh", "benh nhan", "nguoi benh", "don thuoc", "thuc pham chuc nang",
    "hop dong", "boi thuong thiet hai", "bat kha khang", "giai quyet tranh chap",
    "khach san", "dat phong", "nhan phong", "tra phong", "chuyen bay", "hanh ly",
    "tuyen dung", "ung vien", "thu viec", "bao hiem xa hoi", "hop dong lao dong",
    # Real Estate, E-Commerce, Gov DVC, Insurance, Cybersecurity & Media PR
    "giay chung nhan", "dien tich thong thuy", "kinh phi bao tri", "ban giao can ho",
    "da thong bao bo cong thuong", "da dang ky bo cong thuong", "mien phi van chuyen",
    "dich vu cong truc tuyen", "the can cuoc", "dinh danh dien tu", "so ho khau",
    "hop dong bao hiem", "phi bao hiem", "loai tru trach nhiem", "gia tri hoan lai",
    "an toan thong tin", "lo hong bao mat", "du lieu ca nhan nhay cam", "tan cong mang",
    "thong cao bao chi", "cai chinh xin loi", "co quan bao chi",
)
DIACRITIC_RE = re.compile(
    r"(?<![\w/-])(" + "|".join(re.escape(p) for p in DIACRITIC_PHRASES) + r")(?![\w/-])",
    re.IGNORECASE,
)

# Mojibake (UTF-8 bytes decoded as Latin-1 / Windows-1252)
def _build_mojibake_re() -> "re.Pattern[str]":
    """Match every Vietnamese letter as it looks after its UTF-8 bytes were read as CP1252 or Latin-1.

    Correct uppercase text can hold “Ã” before a quote, a no-break space or a bullet (“MÃ”, ĐÃ LÊN),
    so those pairs need more evidence: a lowercase letter before, or a letter right after. A garbled
    “CÓ” or “VÕ” at the end of an uppercase word looks the same as “MÃ“” or “XÃ•” and is not reported.
    """
    garbled = set()
    for raw in (letter.encode("utf-8") for letter in VIETNAMESE_LETTERS):
        garbled.add(raw.decode("latin-1"))
        garbled.add("".join(bytes([b]).decode("cp1252", errors="ignore") or chr(b) for b in raw))
    ambiguous = {"Ã" + ch for ch in "\u00a0\u00ad’“”•"}
    letter = r"[^\W\d_]"
    upper = "[A-Z" + VIETNAMESE_LETTERS[len(VIETNAMESE_LETTERS) // 2:] + "]"
    after_lowercase = f"(?<={letter})(?<!{upper})Ã[ \u00a0\u00ad’“”•]"
    starts_a_word = f"(?<!{letter})Ã\u00ad(?={letter})"
    before_a_letter = f"Ã(?:[’”•]|“(?![^”\\n]{{0,80}}”))(?={letter})"
    plain = "|".join(re.escape(g) for g in sorted(garbled - ambiguous, key=len, reverse=True))
    return re.compile(f"{plain}|{after_lowercase}|{starts_a_word}|{before_a_letter}")


MOJIBAKE_RE = _build_mojibake_re()

# Syntactic translationese patterns (structural English word-order calques)
SYNTACTIC_CALQUES: Tuple[Tuple[re.Pattern, str, str], ...] = (
    (
        re.compile(r"(?<!\w)như\s+một\s+([^,\n]{2,60}?),?\s+tôi\s+muốn(?!\w)", re.IGNORECASE),
        "English user-story calque “Như một ..., tôi muốn”",
        "write “Là [vai trò], tôi muốn…”",
    ),
    (
        re.compile(r"(?<!\w)nó\s+là\s+(?:rất\s+)?(?:quan\s+trọng|cần\s+thiết)\s+để(?!\w)", re.IGNORECASE),
        "dummy-subject calque “Nó là quan trọng/cần thiết để”",
        "recast with a direct clause: “Cần…” or “Việc … rất quan trọng”",
    ),
    (
        re.compile(r"(?<!\w)(?:làm|thực\s+hiện)\s+một\s+quyết\s+định(?!\w)", re.IGNORECASE),
        "light-verb calque “làm/thực hiện một quyết định” (make a decision)",
        "write “đưa ra quyết định” or simply “quyết định”",
    ),
    (
        re.compile(r"(?<!\w)lấy\s+một\s+hành\s+động(?!\w)", re.IGNORECASE),
        "calque “lấy một hành động” (take an action)",
        "write “thực hiện hành động” or name the exact verb",
    ),
    (
        # “bị” marks an unwanted event; pairing it with a success marker or a
        # benefit verb is the English passive carried over word by word.
        # Compounds that end in “bị”, negation (with or without a hedge word) and
        # clause breaks are screened by ADVERSITY_PASSIVE_BLOCKED_PREFIX_RE and the
        # gap pattern below.
        re.compile(
            r"(?<!\w)bị\s+(?:"
            r"(?:nâng\s+cấp|thăng\s+chức|khen\s+thưởng|trao\s+tặng|cộng\s+điểm)(?!\w)"
            r"|(?:(?!(?:và|rồi|nhưng|nên|sau|khi|thì|để|mà|do|vì)(?!\w))\w+\s+){1,2}thành\s+công(?!\w)"
            r")",
            re.IGNORECASE,
        ),
        "adversity passive “bị” paired with a positive outcome (bị hủy thành công, bị nâng cấp)",
        "use “được …” or an active verb (“đã hủy”, “đã nâng cấp”); keep “bị” for unwanted events",
    ),
    (
        re.compile(r"(?<!\w)chỉ\s+vì\s+[^,.\n]{3,40}\s+nên\s+là(?!\w)", re.IGNORECASE),
        "“chỉ vì … nên là …” (English “just because …, it is …”) leaves the claim half-built",
        "state the cause and the result as two plain clauses: “… nên …” or “vì … nên …”",
    ),
    (
        re.compile(r"(?<!\w)không\s+\w+(?:\s+\w+)?\s+được\s+mà\s+không(?!\w)", re.IGNORECASE),
        "“không … được mà không …” (English “cannot … without …”) double negation",
        "say it positively: “phải … trước khi …” or “muốn … thì phải …”",
    ),
    (
        re.compile(
            r"(?<!\w)(?:trạng\s+thái|luật|logic|quy\s+tắc)\s+nằm\s+(?:trong|ở)"
            r"(?!\s+(?:file|chat|prompt|code|ổ\s+đĩa)(?!\w))(?!\w)",
            re.IGNORECASE,
        ),
        "“trạng thái/luật/logic nằm trong …” (English “lives in …”) uses a physical verb for an abstract thing",
        "use “được lưu trong …”, “được định nghĩa ở …” or “thuộc về …”",
    ),
    (
        re.compile(r"(?<!\w)(?:bắt\s+đầu|kết\s+thúc)\s+bằng\s+việc(?!\w)", re.IGNORECASE),
        "“bắt đầu/kết thúc bằng việc …” (English “starting/ending with …ing”)",
        "name the step directly: “bắt đầu bằng <danh từ>” or “đầu tiên, …”",
    ),
    (
        re.compile(r"(?<!\w)ai\s+cần\s+[^,.\n]{3,40}\s+thì\s+bị(?!\w)", re.IGNORECASE),
        "“ai cần … thì bị …” turns a requirement into an adversity passive",
        "use an active clause: “ai cần … thì phải …”",
    ),
)
ADVERSITY_PASSIVE_RE = next(t[0] for t in SYNTACTIC_CALQUES if t[1].startswith("adversity passive"))
# Text right before a “bị” match that means it is not the passive marker:
# compounds (thiết bị, chuẩn bị, trang bị, dự bị) or a negated passive.
ADVERSITY_PASSIVE_BLOCKED_PREFIX_RE = re.compile(
    r"(?<!\w)(?:thiết|chuẩn|trang|dự|hề|(?:không|chưa|chẳng|chả)(?:\s+(?:hề|từng|có))?)\s+$",
    re.IGNORECASE,
)

# Regex-driven CAL001 calques that the literal tables cannot enumerate: the
# English “Please …” and possessive “your …” carried over word by word. A match
# that overlaps a literal table hit is dropped so each span yields one finding.
_LAM_ON_VERBS = (
    r"đăng\s+nhập|đăng\s+ký|xác\s+nhận|xác\s+minh|kiểm\s+tra|cập\s+nhật|quay\s+lại|"
    r"đồng\s+ý|làm\s+mới|tải\s+lại|liên\s+hệ|cung\s+cấp|kích\s+hoạt|cài\s+đặt|"
    r"nhập|chọn|nhấn|nhấp|bấm|điền|đợi|chờ|thử|tải|gửi|xem|đọc|lưu|thêm|xóa|tạo|mở|đóng"
)
_CUA_BAN_VERBS = (
    r"tải\s+lên|tải\s+xuống|đặt\s+lại|khôi\s+phục|"
    r"nhập|chọn|nhấn|nhấp|bấm|điền|xem|đổi|sửa|xóa|thêm|lưu|gửi|mở|tạo"
)
# Words that may legitimately follow “của bạn” (clause continuation, compounds
# such as “bạn bè”, “bạn đọc”) and therefore never mark an inverted possessive.
_CUA_BAN_NOT_NOUN = (
    r"bè|đọc|hàng|đã|sẽ|đang|được|bị|là|và|hoặc|có|không|để|cho|với|tại|trong|ở|"
    r"thì|rất|đều|cũng|nhé|nha|ạ"
)
# “verb + của bạn + noun” is only a calque when the verb is an imperative: at the start
# of a line or clause, right after vui lòng / hãy / xin / làm ơn, or after a modal
# (cần, nên, phải, có thể) that is itself clause-initial or directly follows “bạn”.
# A modal after a noun opens a relative clause (“thông tin cần nhập của bạn …”) and is
# not an anchor. Everywhere else the verb is the tail of a noun (thu nhập, lựa chọn, tiền
# gửi, lượt xem, thay đổi, tệp tải lên, mã khôi phục, dữ liệu nhập) and
# “noun + của bạn” is correct.
_CLAUSE_START = r"(?:^[\s\-–—•*#>\d.)\"“‘'(\[]*|[.:;!?…,]\s+)"
_MODAL = r"(?:cần|nên|phải|có\s+thể)\s+"
IMPERATIVE_POSITION_PREFIX_RE = re.compile(
    rf"(?:{_CLAUSE_START}"
    rf"|(?<!\w)(?:vui\s+lòng|hãy|xin|làm\s+ơn)\s+"
    rf"|{_CLAUSE_START}{_MODAL}"
    rf"|(?<!\w)bạn\s+{_MODAL})$",
    re.IGNORECASE,
)
# (pattern, message, hint, required prefix or None). The optional ``core`` group marks the
# part of a match that a table hit may also cover (same defect, reported once).
REGEX_CALQUES: Tuple[Tuple[re.Pattern, str, str, Optional[re.Pattern]], ...] = (
    (
        re.compile(rf"(?<!\w)làm\s+ơn\s+(?:{_LAM_ON_VERBS})(?!\w)", re.IGNORECASE),
        "calque “Làm ơn + verb” (machine translation of “Please …”)",
        "write “Vui lòng …” or a direct imperative",
        None,
    ),
    (
        re.compile(
            rf"(?<!\w)(?P<v>{_CUA_BAN_VERBS})\s+(?P<core>của\s+bạn\s+"
            rf"(?!(?:{_CUA_BAN_NOT_NOUN})(?!\w))\w+)",
            re.IGNORECASE,
        ),
        "calque “verb + của bạn + noun” (English possessive order “your …”)",
        r"put “của bạn” after the whole noun phrase: “\g<v> <noun phrase> của bạn”",
        IMPERATIVE_POSITION_PREFIX_RE,
    ),
)

# Context-restricted calques (WARN). The bare words here are ordinary Vietnamese on their own
# (“có mặt” at a meeting, “giữ vững tinh thần”, “giá không thương lượng”, “dòng chảy của sông”,
# “7 trên 11” as a rank), so a literal table row would flag good copy. Each pattern fires only in
# the abstract sense where English “is present / hold / stand above / live in” was carried over.
CONTEXT_CALQUES: Tuple[Tuple[re.Pattern, str, str], ...] = (
    (
        re.compile(r"(?<!\w)chạy\s+trên\s+(?:1|một)\s+hệ\s+thống(?!\w)", re.IGNORECASE),
        "calque “chạy trên 1 hệ thống” (English “run on a system”) for a way of working",
        "write “chạy theo 1 quy trình” or “vận hành theo luật”",
    ),
    (
        re.compile(
            r"(?<!\w)(?:check|rule|luật|quy\s+tắc|file|script|test|lint|log|tài\s+liệu|quy\s+trình|phần\s+mềm)"
            r"\s+(?:\w+\s+)?có\s+mặt\s+(?:trong|ở|tại)(?!\w)",
            re.IGNORECASE,
        ),
        "calque “có mặt” (English “be present”) for a thing, not a person",
        "write “có” or “xuất hiện”",
    ),
    (
        re.compile(
            r"(?<!\w)giữ\s+vững\s+(?:chất\s+lượng|tiêu\s+chuẩn|chuẩn|quality|bar|luật|quy\s+trình|kỷ\s+luật)(?!\w)",
            re.IGNORECASE,
        ),
        "calque “giữ vững” (English “hold steady”) for quality, rules or a standard",
        "write “giữ ổn định”, “không để tụt” or “giữ chuẩn”",
    ),
    (
        re.compile(
            r"(?<!\w)(?:chất\s+lượng|an\s+toàn|tốc\s+độ|deadline|ưu\s+tiên|quality|safety|speed)"
            r"\s+đứng\s+trên(?!\w)",
            re.IGNORECASE,
        ),
        "calque “đứng trên” (English “stand above”) for priority",
        "write “quan trọng hơn” or “ưu tiên hơn”",
    ),
    (
        re.compile(
            r"(?<!\w)(?:trạng\s+thái|state|logic|luật|quy\s+tắc|rule)\s+nằm\s+trong"
            r"\s+(?:file|chat|prompt|code|ổ\s+đĩa)(?!\w)",
            re.IGNORECASE,
        ),
        "calque “nằm trong” (English “live in”) for state, logic or rules",
        "write “lưu trong”, “nằm ở” or “được gắn vào”",
    ),
    (
        re.compile(
            r"(?<!\w)(?:chất\s+lượng|tiêu\s+chuẩn|chuẩn|quality|standard|bar|craft)"
            r"\s+(?:\w+\s+)?không\s+thương\s+lượng(?!\w)",
            re.IGNORECASE,
        ),
        "calque “không thương lượng” (English “non-negotiable”) for a standard",
        "write “không thoả hiệp”",
    ),
    (
        re.compile(
            r"(?<!\w)(?:sống\s+cùng\s+(?:bài\s+toán|vấn\s+đề)"
            r"|bài\s+toán\s+(?:\w+\s+){0,3}đang\s+sống\s+cùng)(?!\w)",
            re.IGNORECASE,
        ),
        "calque “sống cùng bài toán” (English “live with the problem”)",
        "write “gặp hằng ngày” or “xử lý hằng ngày”",
    ),
    (
        # Only when it opens a sentence (“Đổi lại vậy mình đỡ tốn thời gian”, English “in return, so …”).
        # Mid-sentence after a lead-in (“Với mình, đổi lại vậy vẫn đáng.”) is natural Vietnamese.
        re.compile(r"(?:^\s*|(?<=[.!?;:…]\s))đổi\s+lại\s+vậy(?!\w)", re.IGNORECASE),
        "calque “đổi lại vậy” opening a sentence (English “in return, so …”)",
        "write “đánh đổi này” and say what is gained and what is lost",
    ),
    (
        re.compile(
            r"(?<!\w)(?:(?:1|một)\s+dòng\s+chảy|dòng\s+chảy\s+(?:công\s+việc|làm\s+việc|quy\s+trình|này))(?!\w)",
            re.IGNORECASE,
        ),
        "calque “dòng chảy” (English “flow”) for a process",
        "write “quy trình”; keep “dòng chảy” for water, traffic or data streams",
    ),
    (
        re.compile(
            r"(?<!\w)(?<![\d/])(?<!\d[.,])\d{1,3}\s+trên\s+\d{1,3}(?![\d/%]|[.,]\d)"
            r"(?=\s*(?:[.,;:!?)]|$)|\s+(?:lần|case|bài|task|bước|check|test|lỗi|mục|điểm|trường\s+hợp|người|file|rule|luật)(?!\w))",
            re.IGNORECASE,
        ),
        "calque “N trên M” (English “N out of M” read as a ratio)",
        "write “N/M” or “N trong M”",
    ),
)

# Case-aware Open-Syllable Tone Placement (oa / oe / uy)
VN_CHAR = (
    r"a-zA-ZăâđêôơưĂÂĐÊÔƠƯ"
    r"áàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩị"
    r"óòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ"
    r"ÁÀẢÃẠẤẦẨẪẬẮẰẲẴẶÉÈẺẼẸẾỀỂỄỆÍÌỈĨỊ"
    r"ÓÒỎÕỌỐỒỔỖỘỚỜỞỠỢÚÙỦŨỤỨỪỬỮỰÝỲỶỸỴ"
)
TONE_OLD_RE = re.compile(rf"(?<![{VN_CHAR}])[{VN_CHAR}]*[òóỏõọÒÓỎÕỌ][aeAE](?![{VN_CHAR}])")
TONE_OLD_UY_RE = re.compile(rf"(?<![{VN_CHAR}])[{VN_CHAR}]*(?<![qQ])[ùúủũụÙÚỦŨỤ][yY](?![{VN_CHAR}])")
TONE_NEW_RE = re.compile(rf"(?<![{VN_CHAR}])[{VN_CHAR}]*[oO][àáảãạèéẻẽẹÀÁẢÃẠÈÉẺẼẸ](?![{VN_CHAR}])")
TONE_NEW_UY_RE = re.compile(rf"(?<![{VN_CHAR}])[{VN_CHAR}]*(?<![qQ])[uU][ỳýỷỹỵỲÝỶỸỴ](?![{VN_CHAR}])")

# Mapping tables for --fix-tone=new and --fix-tone=old
_OLD_TO_NEW_PAIRS = {
    # oa
    "òa": "oà", "óa": "oá", "ỏa": "oả", "õa": "oã", "ọa": "oạ",
    "Òa": "Oà", "Óa": "Oá", "Ỏa": "Oả", "Õa": "Oã", "Ọa": "Oạ",
    "ÒA": "OÀ", "ÓA": "OÁ", "ỎA": "OẢ", "ÕA": "OÃ", "ỌA": "OẠ",
    # oe
    "òe": "oè", "óe": "oé", "ỏe": "oẻ", "õe": "oẽ", "ọe": "oẹ",
    "Òe": "Oè", "Óe": "Oé", "Ỏe": "Oẻ", "Õe": "Oẽ", "Ọe": "Oẹ",
    "ÒE": "OÈ", "ÓE": "OÉ", "ỎE": "OẺ", "ÕE": "OẼ", "ỌE": "OẸ",
    # uy
    "ùy": "uỳ", "úy": "uý", "ủy": "uỷ", "ũy": "uỹ", "ụy": "uỵ",
    "Ùy": "Uỳ", "Úy": "Uý", "Ủy": "Uỷ", "Ũy": "Uỹ", "Ụy": "Uỵ",
    "ÙY": "UỲ", "ÚY": "UÝ", "ỦY": "UỶ", "ŨY": "UỸ", "ỤY": "UỴ",
}
_NEW_TO_OLD_PAIRS = {v: k for k, v in _OLD_TO_NEW_PAIRS.items()}

# Locale & Number Patterns
NUM_COMMA_GROUP_RE = re.compile(r"(?<![\d.,])[1-9]\d{0,2}(?:,\d{3})+(?![\d,])")
NUM_UNGROUPED_RE = re.compile(r"(?<![\d.,])(\d{4,})(?![\d.,])\s*(VND|vnd|₫|đồng|đ(?![\w]))")
# Only flag period as decimal separator when followed by 1-2 digits (e.g. 4.5%, 12.75 m²) or 0.xxx (never 5.000 tỷ thousands separator)
NUM_DOT_DECIMAL_RE = re.compile(
    r"(?<![\d.,vV])(?:0\.\d{1,3}|[1-9]\d*\.\d{1,2})(?![\d.])\s*(?:tỷ|tỉ|triệu|nghìn|ngàn|%|m²|m³|cm²|km²|kg|km|lít|điểm|g/dL|mmol/L)"
)
# Area/Volume ASCII superscript check with Hardware Chip Guard (matches both '50 m2' and '50m2', never flags Apple M2/M3, SSD M2, BMW M2/M3)
SQM_RE = re.compile(r"(?<![a-zA-Z_])(cm2|km2|m2|m3)(?![\w])", re.IGNORECASE)
HARDWARE_M2_CONTEXT_RE = re.compile(
    r"(?:"
    r"(?:apple|chip|macbook(?:\s+(?:air|pro))?|mac\s+mini|mac\s+studio|ipad(?:\s+(?:air|pro))?|imac|vi\s+xử\s+lý|bộ\s+xử\s+lý|ổ\s+cứng|ssd|nvme|pcie|khe|chuẩn|bmw)\s+$|"
    r"^\s*(?:pro|max|ultra|air|ssd|nvme|pcie|sata|\d+gb|\d+tb)"
    r")",
    re.IGNORECASE,
)

DATE_RE = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4})(?![\d/])")
PHONE_RE = re.compile(r"\+84[\s.-]*\(?0\)?")

# Multi-line & Single-line ICU MessageFormat Checks
ICU_PLURAL_BLOCK_RE = re.compile(r"\{\s*[\w.]+\s*,\s*plural\s*,", re.IGNORECASE)
ICU_NON_OTHER_RE = re.compile(r"(?<!\w)(zero|one|two|few|many)\s*\{")
# Placeholder variable containing Vietnamese diacritics (e.g. {tên}, {{số_lượng}})
TRANSLATED_PLACEHOLDER_RE = re.compile(
    r"\{\{?\s*([a-zA-Z0-9_]*[ăâđêôơưĂÂĐÊÔƠƯáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ][a-zA-Z0-9_\s]*)\s*\}?\}"
)

# CAL002 (warn only, heuristic): a sentence that hangs two or more abstract nouns on physical verbs
# (“nằm trên đường đi”, “giữ danh tính”) reads as translated metaphor even when no single phrase is
# in the calque table. A sentence with a digit, a path or a file name has a concrete object and is skipped.
_CAL002_RE = re.compile(
    r"(?<!\w)(?:nằm|đứng|đặt|giữ|mang|đi)\s+(?:(?!(?:nằm|đứng|đặt|giữ|mang|đi)(?!\w))\w+\s+){0,2}"
    r"(?P<noun>đường\s+đi|dòng\s+chảy|danh\s+tính|vị\s+trí|tầng)(?!\w)",
    re.IGNORECASE,
)
_CAL002_CONCRETE_RE = re.compile(r"\d|https?://|[\w-]+\.\w{2,4}(?!\w)|[\w.-]+/[\w.-]+")


def _split_sentences(line: str) -> List[Tuple[int, str]]:
    out: List[Tuple[int, str]] = []
    pos = 0
    for m in re.finditer(r"[.!?;…]+(?:\s+|$)|\s[—–-]\s", line):
        out.append((pos, line[pos:m.start()]))
        pos = m.end()
    if pos < len(line):
        out.append((pos, line[pos:]))
    return out


def _stacked_abstract_metaphors(sentence: str) -> List[Tuple[int, str]]:
    if _CAL002_CONCRETE_RE.search(sentence):
        return []
    hits: List[Tuple[int, str]] = []
    seen: set = set()
    for m in _CAL002_RE.finditer(sentence):
        noun = re.sub(r"\s+", " ", m.group("noun").lower())
        if noun not in seen:
            seen.add(noun)
            hits.append((m.start(), m.group(0)))
    return hits if len(hits) >= 2 else []


RULE_DOCS: Dict[str, str] = {
    "NFC001": "Unicode is decomposed (NFD); emit precomposed NFC",
    "ENC001": "corrupted UTF-8 mojibake or legacy Vietnamese encoding detected",
    "CAL001": "English calque — use the conventional Vietnamese wording",
    "SYN001": "English syntactic translationese — recast with natural Vietnamese clause order",
    "CAL002": "stacked physical-verb metaphors on abstract nouns (warn-only heuristic) — say the plain thing once",
    "LAW001": "regulated superlative — needs documented proof (Luật Quảng cáo Đ8 K11 & Luật 75/2025)",
    "DIA001": "Vietnamese text written without diacritics",
    "TONE001": "both tone-mark conventions (kiểu mới & kiểu cũ) mixed in one document",
    "NUM001": "comma used as a thousands separator; Vietnamese uses a period",
    "NUM002": "ungrouped currency amount; use periods every three digits",
    "NUM003": "period used as a decimal separator; Vietnamese uses a comma",
    "NUM004": "ASCII unit exponent (m2/m3/cm2/km2); use superscript m²/m³/cm²/km²",
    "DATE001": "date appears to be MM/dd/yyyy; Vietnamese uses dd/MM/yyyy",
    "PHONE001": "trunk zero kept after the +84 country code",
    "ICU001": "ICU non-'other' plural branch (one/zero/two/few/many); Vietnamese uses 'other' only",
    "ICU002": "translated/accented placeholder variable name; keep placeholder identifiers ASCII",
    "PRO001": "formal and casual pronouns mixed in one document",
    "PRO002": "pronoun does not match the declared register",
}



def _load_sibling_module(stem: str):
    """Load ``<stem>.py`` next to this script by file path (never via sys.path).

    Returns None when the file is absent or broken so a partial install degrades to
    "no --context support" instead of breaking every other rule.
    """
    import importlib.util

    path = SCRIPT_DIR / f"{stem}.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location(stem, path)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as exc:
        print(f"warning: cannot load {path.name}: {exc}", file=sys.stderr)
        return None
    return module


# Writing-context support: CTX rules + suggestion, and the context-matrix.md parser.
WRITING_CONTEXT = _load_sibling_module("writing_context")
CONTEXT_MATRIX = _load_sibling_module("context_matrix")
CONTEXT_SUGGESTION = _load_sibling_module("context_suggestion")
if WRITING_CONTEXT is not None:
    RULE_DOCS.update(WRITING_CONTEXT.RULE_DOCS)

# Plain-tone support: PLAIN001-PLAIN007 and the plain-vietnamese.md phrase table.
PLAIN_TONE = _load_sibling_module("plain_tone")
if PLAIN_TONE is not None:
    RULE_DOCS.update(PLAIN_TONE.RULE_DOCS)

BASE_RULE_DOCS: Dict[str, str] = dict(RULE_DOCS)
DOMAIN_MODULES: List = []
DOCTYPES: Dict[str, str] = {}


class Context:
    __slots__ = ("path", "lines", "masked", "text", "register", "doctype", "is_markdown", "_mentions")

    def __init__(self, path, lines, masked, text, register, doctype, is_markdown):
        self.path = path
        self.lines = lines
        self.masked = masked
        self.text = text
        self.register = register
        self.doctype = doctype
        self.is_markdown = is_markdown
        self._mentions: Dict[object, bool] = {}

    def mentions(self, regex) -> bool:
        """True when the document matches ``regex`` anywhere; searched once per document, not per line."""
        if regex not in self._mentions:
            self._mentions[regex] = bool(regex.search(self.text or ""))
        return self._mentions[regex]


def _resolve_domain_skill_dir(domain: str) -> Optional[pathlib.Path]:
    skill_slug = DOMAIN_SKILL_MAP.get(domain, domain)
    candidates = (
        SKILL_DIR if SKILL_DIR.name == skill_slug else None,
        SKILL_DIR.parent / "skills" / skill_slug,
        SKILL_DIR.parent / skill_slug,
        SKILL_DIR.parent.parent / "skills" / skill_slug,
    )
    for cand in candidates:
        if cand is not None and cand.is_dir():
            return cand
    return None


def load_domain_rules_multi(directories: Sequence[pathlib.Path]) -> List:
    import importlib.util

    RULE_DOCS.clear()
    RULE_DOCS.update(BASE_RULE_DOCS)
    DOCTYPES.clear()
    modules = []
    seen_paths: set = set()
    for directory in directories:
        for path in sorted(directory.glob("rules_*.py")):
            resolved = path.resolve()
            if resolved in seen_paths:
                continue
            seen_paths.add(resolved)
            spec = importlib.util.spec_from_file_location(path.stem, path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            try:
                spec.loader.exec_module(module)
            except Exception as exc:
                print(f"warning: cannot load {path.name}: {exc}", file=sys.stderr)
                continue
            RULE_DOCS.update(getattr(module, "RULE_DOCS", {}))
            DOCTYPES.update(getattr(module, "DOCTYPES", {}))
            modules.append(module)
    DOMAIN_MODULES[:] = modules
    return modules


def load_domain_rules(directory: Optional[pathlib.Path] = None) -> List:
    return load_domain_rules_multi([directory or SCRIPT_DIR])


load_domain_rules()


def load_context_matrix(ref_dirs: Sequence[pathlib.Path] = ()):
    """Parse ``context-matrix.md`` from the first reference dir that has it (then REF_DIR).

    Returns None when the writing-context modules or the matrix file are unavailable.
    """
    if WRITING_CONTEXT is None or CONTEXT_MATRIX is None:
        return None
    for directory in [*ref_dirs, REF_DIR]:
        try:
            text = (directory / "context-matrix.md").read_text(encoding="utf-8")
        except OSError:
            continue
        return CONTEXT_MATRIX.parse_matrix(text, _table_with_header, _unwrap)
    return None


NO_PLAIN_PHRASES = PLAIN_TONE.PlainPhrases() if PLAIN_TONE is not None else None


def load_plain_phrases(ref_dirs: Sequence[pathlib.Path] = (), fallback: bool = True):
    """Parse ``plain-vietnamese.md`` from the first reference dir that has it (then REF_DIR).

    Returns None when the plain-tone module or the phrase file is unavailable; the
    structural rules (PLAIN001, PLAIN005-PLAIN007) still run without a phrase table.
    """
    if PLAIN_TONE is None:
        return None
    for directory in [*ref_dirs, *([REF_DIR] if fallback else [])]:
        try:
            text = (directory / "plain-vietnamese.md").read_text(encoding="utf-8")
        except OSError:
            continue
        return PLAIN_TONE.parse_phrases(text, _table_with_header, _unwrap)
    return None


class Validator:
    def __init__(self, blocklists: Blocklists, register: Optional[str] = None,
                 doctype: Optional[str] = None, context: Optional[str] = None,
                 context_matrix=None, plain_phrases=None,
                 max_sentence_words: Optional[int] = None):
        self.bl = blocklists
        self.plain_phrases = plain_phrases if plain_phrases is not None else load_plain_phrases()
        self.max_sentence_words = (
            max_sentence_words if max_sentence_words is not None
            else (PLAIN_TONE.DEFAULT_MAX_SENTENCE_WORDS if PLAIN_TONE is not None else 25)
        )
        self.calques = list(blocklists.compiled_calques())
        self.register = register
        self.doctype = doctype
        self.context_matrix = None
        self.context_profile = None
        # (path, preset id) hints for files checked without --context; printed to stderr only.
        self.suggestions: List[Tuple[pathlib.Path, str]] = []
        if context:
            matrix = context_matrix or load_context_matrix()
            profile = matrix.profiles.get(context) if matrix is not None else None
            if profile is None:
                known = ", ".join(sorted(matrix.profiles)) if matrix is not None else "none"
                raise ValueError(f"unknown context {context!r}; available contexts: {known}")
            self.context_matrix, self.context_profile = matrix, profile

    def check_file(self, path: pathlib.Path) -> List[Finding]:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            return [unreadable(path, exc)]
        return self.check_text(text, path)

    def check_text(self, text: str, path: pathlib.Path = pathlib.Path("<stdin>")) -> List[Finding]:
        disabled = file_disabled_rules(text)
        if "ALL" in disabled:
            return []
        if self.context_profile is not None:
            # Context relaxations apply after domain rules are collected: every emit passes this gate.
            disabled |= self.context_profile.disables

        raw_lines = text.splitlines()
        # Normalize to NFC in memory so decomposed NFD input cannot bypass linguistic & domain rules
        text_nfc = unicodedata.normalize("NFC", text)
        lines = text_nfc.splitlines()
        suffix = path.suffix.lower()
        is_markdown = suffix in (".md", ".mdx", ".markdown") or str(path) == "<stdin>"
        is_json = suffix in (".json", ".xcstrings")
        masked = mask_code(lines, is_markdown, is_json=is_json)
        findings: List[Finding] = []

        def emit(rule: str, severity: str, lineno: int, col: int,
                 snippet: str, message: str, hint: str = "") -> None:
            if rule in disabled:
                return
            if 1 <= lineno <= len(lines):
                line_disabled = line_disabled_rules(lines[lineno - 1])
                if "ALL" in line_disabled or rule in line_disabled:
                    return
            findings.append(Finding(rule, severity, path, lineno, col, snippet, message, hint))

        self._check_nfc_and_encoding(raw_lines, path, emit)
        self._check_text_rules(lines, masked, path, emit)
        self._check_multiline_icu(lines, "\n".join(masked), emit)
        self._check_tone_consistency(masked, path, emit)
        self._check_pronouns(masked, path, emit)
        self._check_domain_rules(lines, masked, text_nfc, path, is_markdown, emit)
        self._check_writing_context(masked, emit)
        if is_markdown or suffix == ".txt":
            self._check_plain_tone(masked, emit)
        self._suggest_writing_context(text_nfc, path, disabled)

        findings.sort(key=lambda f: (f.line, f.col, f.rule))
        return findings

    def _check_nfc_and_encoding(self, lines: Sequence[str], path: pathlib.Path, emit) -> None:
        for i, line in enumerate(lines, 1):
            if unicodedata.normalize("NFC", line) != line:
                col = 1
                for j, ch in enumerate(line):
                    if unicodedata.combining(ch):
                        col = max(1, j)
                        break
                emit(
                    "NFC001", ERROR, i, col, line.strip()[:60],
                    "text is not NFC-normalized (decomposed NFD diacritics)",
                    "run with --fix, or call unicodedata.normalize('NFC', text)",
                )
            m_moji = MOJIBAKE_RE.search(line)
            if m_moji:
                emit(
                    "ENC001", ERROR, i, m_moji.start() + 1, m_moji.group(0),
                    f"UTF-8 mojibake / legacy encoding artifact “{m_moji.group(0)}”",
                    "file was decoded as Latin-1/CP1252 before saving as UTF-8; re-decode from raw bytes",
                )

    def _check_text_rules(self, lines: Sequence[str], masked: Sequence[str],
                          path: pathlib.Path, emit) -> None:
        number_lines = mask_machine_numbers(lines, masked, path.suffix.lower())
        for i, line in enumerate(masked, 1):
            # 1. Calque blocklist (longest span wins, one finding per winning span)
            hits = [
                (m.start(), m.end(), phrase, suggestion, source, declared)
                for regex, phrase, suggestion, source, declared in self.calques
                for m in regex.finditer(line)
            ]
            winning_spans: Dict[Tuple[int, int], List[Tuple[str, str, str, Optional[str]]]] = {}
            for start, end, phrase, suggestion, source, declared in hits:
                if any(
                    other_start <= start and end <= other_end
                    and (other_end - other_start) > (end - start)
                    for other_start, other_end, *_ in hits
                ):
                    continue
                winning_spans.setdefault((start, end), []).append(
                    (phrase, suggestion, source, declared)
                )
            for (start, end), group in sorted(winning_spans.items()):
                matched = line[start:end]
                severities = [
                    d or (WARN if " " not in p else ERROR)
                    for p, _s, _src, d in group
                ]
                severity = ERROR if ERROR in severities else WARN
                merged_suggestions: List[str] = []
                seen_lower: set = set()
                has_glossary = False
                for _p, sugg, src, _d in group:
                    if src == "glossary.md":
                        has_glossary = True
                    for part in (x.strip() for x in sugg.split("/") if x.strip()):
                        key = part.lower()
                        if key not in seen_lower:
                            seen_lower.add(key)
                            merged_suggestions.append(part)
                merged_str = " / ".join(merged_suggestions)
                hint = f"use “{merged_str}”" if merged_str else ""
                if has_glossary:
                    hint += " (glossary.md)" if hint else "see glossary.md"
                emit("CAL001", severity, i, start + 1, matched, f"calque “{matched}”", hint)

            # 1b. Pattern calques (“Làm ơn + verb”, “verb + của bạn + noun”). A match nested
            # with a reported span, or a table hit that starts inside the match's ``core``
            # (the pattern keeps one noun word, the table hit holds the full noun), is the
            # same defect and is reported once. An unrelated table hit that merely starts
            # inside the match (“Làm ơn nhấn” + “nhấn vào đây để xem chi tiết”) is a second one.
            reported_spans = [(s, e) for s, e, *_ in hits]
            for cal_re, cal_msg, cal_hint, cal_prefix in REGEX_CALQUES:
                for m in cal_re.finditer(line):
                    if cal_prefix is not None and not cal_prefix.search(line[:m.start()]):
                        continue
                    core = (m.start("core"), m.end("core")) if "core" in cal_re.groupindex else None
                    if any(
                        (s <= m.start() and m.end() <= e)
                        or (m.start() <= s and e <= m.end())
                        or (core is not None and core[0] <= s < core[1])
                        for s, e in reported_spans
                    ):
                        continue
                    reported_spans.append((m.start(), m.end()))
                    emit("CAL001", ERROR, i, m.start() + 1, m.group(0),
                         f"{cal_msg}: “{m.group(0)}”", m.expand(cal_hint))
            for ctx_re, ctx_msg, ctx_hint in CONTEXT_CALQUES:
                for m in ctx_re.finditer(line):
                    if any(
                        (s <= m.start() and m.end() <= e) or (m.start() <= s and e <= m.end())
                        for s, e in reported_spans
                    ):
                        continue
                    reported_spans.append((m.start(), m.end()))
                    emit("CAL001", WARN, i, m.start() + 1, m.group(0).strip(),
                         f"{ctx_msg}: “{m.group(0).strip()}”", ctx_hint)

            # 2. Syntactic translationese
            for syn_re, msg, hint in SYNTACTIC_CALQUES:
                for m in syn_re.finditer(line):
                    if syn_re is ADVERSITY_PASSIVE_RE and ADVERSITY_PASSIVE_BLOCKED_PREFIX_RE.search(
                        line[max(0, m.start() - 30):m.start()]
                    ):
                        continue
                    emit("SYN001", WARN, i, m.start() + 1, m.group(0), msg, hint)

            # 2b. CAL002: stacked physical verbs on abstract nouns, one sentence at a time.
            for sent_start, sentence in _split_sentences(line):
                found = _stacked_abstract_metaphors(sentence)
                if found:
                    emit("CAL002", WARN, i, sent_start + found[0][0] + 1,
                         " … ".join(f[1] for f in found),
                         "stacked physical-verb metaphors on abstract nouns (" + ", ".join(f[1] for f in found) + ")",
                         "say the plain thing once: “gắn vào quy trình”, “quan trọng hơn”, “giữ ổn định”")

            # 3. Advertising superlatives with multi-line proof window, negation & ordinal guard
            proof_window = any(
                bool(PROOF_RE.search(lines[idx]))
                for idx in range(max(0, i - 3), i)
            )
            if not proof_window:
                sup_hits: List[Tuple[int, int, str]] = []
                for regex, _note in self.bl.superlatives:
                    for m in regex.finditer(line):
                        prefix = line[max(0, m.start() - 40):m.start()]
                        if NEGATION_PREFIX_RE.search(prefix):
                            continue
                        if _is_benign_superlative(line, m.start(), m.group(0)):
                            continue
                        sup_hits.append((m.start(), m.end(), m.group(0)))
                seen_sup_spans: set = set()
                for s_start, s_end, s_text in sorted(sup_hits, key=lambda x: (x[0], -(x[1] - x[0]))):
                    if any(os <= s_start and s_end <= oe for os, oe in seen_sup_spans):
                        continue
                    seen_sup_spans.add((s_start, s_end))
                    emit(
                        "LAW001", WARN, i, s_start + 1, s_text,
                        f"regulated superlative “{s_text}”",
                        "needs a licensed market survey or award certificate; annotate "
                        "with <!-- proof: ... --> or rewrite as a countable fact",
                    )

            # 4. Unaccented Vietnamese phrases
            for m in DIACRITIC_RE.finditer(line):
                emit(
                    "DIA001", WARN, i, m.start() + 1, m.group(0),
                    f"Vietnamese written without diacritics: “{m.group(0)}”",
                    "restore the tone marks; unaccented forms belong in slugs and search indexes only",
                )

            # 5. Numbers & Currency
            number_line = number_lines[i - 1]
            for m in NUM_COMMA_GROUP_RE.finditer(number_line):
                fixed = m.group(0).replace(",", ".")
                emit("NUM001", ERROR, i, m.start() + 1, m.group(0),
                     f"comma-grouped number “{m.group(0)}”", f"write “{fixed}”")

            for m in NUM_UNGROUPED_RE.finditer(number_line):
                emit("NUM002", WARN, i, m.start() + 1, m.group(0),
                     f"ungrouped currency amount “{m.group(0)}”",
                     "group thousands with periods (e.g. 50.000 ₫), or use tỷ/triệu scale in prose")

            for m in NUM_DOT_DECIMAL_RE.finditer(number_line):
                fixed = m.group(0).replace(".", ",", 1)
                emit("NUM003", ERROR, i, m.start() + 1, m.group(0),
                     f"period used as a decimal separator in “{m.group(0)}”", f"write “{fixed}”")

            for m in SQM_RE.finditer(number_line):
                unit_raw = m.group(1)
                before = number_line[max(0, m.start() - 25):m.start()]
                after = number_line[m.end():m.end() + 20]
                # Guard Apple M2/M3, SSD M2, BMW M2/M3 when capitalized M2/M3 or in hardware context
                if unit_raw in ("M2", "M3") and (
                    HARDWARE_M2_CONTEXT_RE.search(before) or HARDWARE_M2_CONTEXT_RE.search(after)
                ):
                    continue
                if unit_raw.lower() in ("m2", "m3") and (
                    HARDWARE_M2_CONTEXT_RE.search(before) or HARDWARE_M2_CONTEXT_RE.search(after)
                ):
                    continue
                sup_map = {"m2": "m²", "m3": "m³", "cm2": "cm²", "km2": "km²"}
                target = sup_map.get(unit_raw.lower(), "m²")
                emit("NUM004", WARN, i, m.start() + 1, m.group(0),
                     f"ASCII “{m.group(0)}”", f"use the superscript “{target}”")

            # 6. Dates & Phones
            for m in DATE_RE.finditer(line):
                first, second = int(m.group(1)), int(m.group(2))
                if second > 12 and first <= 12:
                    emit("DATE001", ERROR, i, m.start() + 1, m.group(0),
                         f"date “{m.group(0)}” looks like MM/dd/yyyy",
                         f"write “{m.group(2)}/{m.group(1)}/{m.group(3)}” (dd/MM/yyyy)")

            for m in PHONE_RE.finditer(line):
                emit("PHONE001", ERROR, i, m.start() + 1, m.group(0),
                     "trunk zero kept after +84", "drop the leading 0: +84 912 345 678")

            # 7. Translated Placeholder Variables (evaluated on masked line so code blocks are ignored)
            for m in TRANSLATED_PLACEHOLDER_RE.finditer(line):
                var_name = m.group(1).strip()
                emit("ICU002", ERROR, i, m.start() + 1, m.group(0),
                     f"placeholder variable “{var_name}” contains Vietnamese diacritics",
                     "keep interpolation variable identifiers ASCII (e.g. {name}, {{count}})")

    def _check_multiline_icu(self, lines: Sequence[str], text: str, emit) -> None:
        """Scan both single-line and multi-line ICU plural blocks for forbidden branches."""
        for m_block in ICU_PLURAL_BLOCK_RE.finditer(text):
            # Find the closing brace of this ICU plural block using balanced brace counting
            start_idx = m_block.start()
            depth = 0
            end_idx = len(text)
            for pos in range(start_idx, len(text)):
                ch = text[pos]
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        end_idx = pos + 1
                        break
            block_str = text[start_idx:end_idx]
            for m_branch in ICU_NON_OTHER_RE.finditer(block_str):
                abs_pos = start_idx + m_branch.start()
                lineno = text[:abs_pos].count("\n") + 1
                line_start = text.rfind("\n", 0, abs_pos) + 1
                col = abs_pos - line_start + 1
                category = m_branch.group(1)
                emit(
                    "ICU001", ERROR, lineno, col, m_branch.group(0),
                    f"ICU plural has a “{category}” branch",
                    f"Vietnamese has only the 'other' plural category (plus optional '=0') — delete '{category}'",
                )

    def _check_tone_consistency(self, masked: Sequence[str], path: pathlib.Path, emit) -> None:
        old_hits: List[Tuple[int, int, str]] = []
        new_hits: List[Tuple[int, int, str]] = []
        for i, line in enumerate(masked, 1):
            for regex in (TONE_OLD_RE, TONE_OLD_UY_RE):
                for m in regex.finditer(line):
                    old_hits.append((i, m.start() + 1, m.group(0)))
            for regex in (TONE_NEW_RE, TONE_NEW_UY_RE):
                for m in regex.finditer(line):
                    new_hits.append((i, m.start() + 1, m.group(0)))
        if old_hits and new_hits:
            # Dominant convention is whichever has more occurrences; if tied, the earlier one wins
            if len(new_hits) > len(old_hits) or (len(new_hits) == len(old_hits) and new_hits[0] < old_hits[0]):
                minority_hits = old_hits
                dominant_sample = new_hits[0][2]
            else:
                minority_hits = new_hits
                dominant_sample = old_hits[0][2]
            for lineno, col, word in minority_hits:
                emit(
                    "TONE001", WARN, lineno, col, word,
                    f"mixed tone-mark conventions: “{dominant_sample}” and “{word}”",
                    "pick kiểu mới (hoà, thuỷ) or kiểu cũ (hòa, thủy) consistently, or run --fix-tone new|old",
                )

    def _check_pronouns(self, masked: Sequence[str], path: pathlib.Path, emit) -> None:
        # Strip compound words containing bạn/quý so they never trigger pronoun rules
        cleaned_lines = [
            PRONOUN_COMPOUND_EXEMPT_RE.sub(lambda m: " " * len(m.group(0)), line)
            for line in masked
        ]

        def find_first(term: str) -> Optional[Tuple[int, int, str]]:
            body = r"\s+".join(re.escape(w) for w in term.split())
            regex = re.compile(rf"(?<!\w){body}(?!\w)", re.IGNORECASE)
            for i, line in enumerate(cleaned_lines, 1):
                m = regex.search(line)
                if m:
                    return (i, m.start() + 1, m.group(0))
            return None

        formal = next((h for h in (find_first(p) for p in FORMAL_PRONOUNS) if h), None)
        casual = next((h for h in (find_first(p) for p in CASUAL_PRONOUNS) if h), None)

        if formal and casual:
            later = max(formal, casual, key=lambda h: (h[0], h[1]))
            other = formal if later is casual else casual
            emit(
                "PRO001", WARN, later[0], later[1], later[2],
                f"mixed register: “{other[2]}” and “{later[2]}” in one document",
                "maintain one consistent register per document — see references/register-matrix.md",
            )

        if self.register:
            profile = self.bl.registers.get(self.register)
            if profile is None:
                return
            for forbidden in profile["forbids"]:
                hit = find_first(forbidden)
                if hit:
                    emit(
                        "PRO002", WARN, hit[0], hit[1], hit[2],
                        f"“{hit[2]}” does not fit the {self.register} register",
                        (
                            f"this register addresses the reader as “{profile['expects']}”"
                            if profile["expects"]
                            else "this register is impersonal and uses no direct second-person address"
                        ),
                    )

    def _check_writing_context(self, masked: Sequence[str], emit) -> None:
        if self.context_profile is None or WRITING_CONTEXT is None:
            return
        cleaned = [
            PRONOUN_COMPOUND_EXEMPT_RE.sub(lambda m: " " * len(m.group(0)), line)
            for line in masked
        ]
        WRITING_CONTEXT.check(self.context_profile, self.context_matrix, masked, cleaned, emit)

    def _check_plain_tone(self, masked: Sequence[str], emit) -> None:
        """PLAIN001-PLAIN007: warnings, or errors when the declared reader is an executive."""
        if PLAIN_TONE is None:
            return
        profile = self.context_profile
        if profile is not None and profile.channel in ("chat", "email") and WRITING_CONTEXT is not None:
            # A quoted reply thread is somebody else's text: judge only what the writer wrote.
            masked = masked[:WRITING_CONTEXT.quote_start(masked)]
        executive = profile is not None and profile.reader == "executive"
        PLAIN_TONE.check(masked, emit, ERROR if executive else WARN,
                         self.plain_phrases, self.max_sentence_words)

    def _suggest_writing_context(self, text: str, path: pathlib.Path, disabled: set) -> None:
        """Record a context hint when none is declared. Never a finding; the caller prints it to stderr.

        Silent when a context or a register is declared, or when the file switches CTX rules off.
        """
        if self.context_profile is not None or self.register or CONTEXT_SUGGESTION is None:
            return
        if any(rule.startswith("CTX") for rule in disabled):
            return
        suggestion = CONTEXT_SUGGESTION.suggest_context(text)
        if suggestion:
            self.suggestions.append((path, suggestion))

    def _check_domain_rules(self, lines, masked, text, path, is_markdown, emit) -> None:
        if not DOMAIN_MODULES:
            return
        ctx = Context(path, lines, masked, text, self.register, self.doctype, is_markdown)
        for module in DOMAIN_MODULES:
            per_line = getattr(module, "check_line", None)
            if per_line is not None:
                for i, line in enumerate(masked, 1):
                    for found in per_line(ctx, i, lines[i - 1], line) or ():
                        rule, severity, col, snippet, message, hint = found
                        emit(rule, severity, i, col, snippet, message, hint)
            whole = getattr(module, "check_document", None)
            if whole is not None:
                for found in whole(ctx) or ():
                    rule, severity, lineno, col, snippet, message, hint = found
                    emit(rule, severity, lineno, col, snippet, message, hint)


# --------------------------------------------------------------------------- #
# Deterministic Auto-Fixers (NFC & Tone Placement)
# --------------------------------------------------------------------------- #
def collect(paths: Iterable[str], extensions: Sequence[str],
            missing: Optional[List[str]] = None) -> List[pathlib.Path]:
    """Files to check. Paths that do not exist are printed and appended to ``missing``."""
    out: List[pathlib.Path] = []
    for raw in paths:
        p = pathlib.Path(raw)
        if p.is_dir():
            found: List[pathlib.Path] = []
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS]
                for name in filenames:
                    if pathlib.Path(name).suffix.lower() not in extensions:
                        continue
                    candidate = pathlib.Path(dirpath) / name
                    if candidate.is_file():
                        found.append(candidate)
            out.extend(sorted(found))
        elif p.exists():
            out.append(p)
        else:
            print(f"error: no such path: {p}", file=sys.stderr)
            if missing is not None:
                missing.append(raw)
    return out


def fix_nfc(path: pathlib.Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    normalized = unicodedata.normalize("NFC", text)
    if normalized == text:
        return False
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(normalized)
    return True


def convert_tone_style(text: str, style: str) -> str:
    """Convert open-syllable oa/oe/uy tone placement to 'new' (hoà) or 'old' (hòa)."""
    mapping = _OLD_TO_NEW_PAIRS if style == "new" else _NEW_TO_OLD_PAIRS

    def _replace_word(match: re.Match) -> str:
        word = match.group(0)
        for src, dst in mapping.items():
            if word.endswith(src):
                return word[:-len(src)] + dst
        return word

    if style == "new":
        text = TONE_OLD_RE.sub(_replace_word, text)
        text = TONE_OLD_UY_RE.sub(_replace_word, text)
    elif style == "old":
        text = TONE_NEW_RE.sub(_replace_word, text)
        text = TONE_NEW_UY_RE.sub(_replace_word, text)
    return text


def fix_tone(path: pathlib.Path, style: str) -> bool:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    updated = convert_tone_style(unicodedata.normalize("NFC", text), style)
    if updated == text:
        return False
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(updated)
    return True


def _read_stdin() -> str:
    """Read stdin as strict UTF-8 whatever the locale says."""
    try:
        sys.stdin.reconfigure(encoding="utf-8", errors="strict")
    except (AttributeError, ValueError, OSError):
        pass
    return sys.stdin.read()


def _force_utf8_output() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def main(argv: Optional[Sequence[str]] = None) -> int:
    _force_utf8_output()
    ap = argparse.ArgumentParser(
        prog="validate_copy.py",
        description="DESIGN:OS Vietnamese (vi-VN) copy, typography, and compliance linter.",
        epilog="Rules: " + ", ".join(f"{k} ({v})" for k, v in sorted(RULE_DOCS.items())),
    )
    ap.add_argument("paths", nargs="*", help="files or directories to check (or '-' for stdin)")
    ap.add_argument(
        "--domain",
        default=None,
        help="select domain ruleset(s) and reference tables (single domain, comma-separated list like finance,legal, or 'all')",
    )
    ap.add_argument(
        "--register",
        help="enable register-consistency check (PRO002); values defined in references/register-matrix.md",
    )
    ap.add_argument(
        "--context",
        default=None,
        help="declare who is writing to whom (chat with friends, email to the boss, job application, ...); "
        "applies CTX001-CTX005 and relaxes unsuitable rules; presets defined in references/context-matrix.md",
    )
    ap.add_argument(
        "--doctype",
        default=None,
        help="declare artifact type to activate structural domain rules"
        + ("; one of: " + ", ".join(sorted(DOCTYPES)) if DOCTYPES else ""),
    )
    ap.add_argument(
        "--max-sentence-words",
        type=int,
        default=None,
        metavar="N",
        help="PLAIN001 limit: flag prose sentences longer than N space-separated words (default 25)",
    )
    ap.add_argument("--json", action="store_true", dest="as_json", help="emit findings as JSON")
    ap.add_argument("--strict", action="store_true", help="exit non-zero on warnings as well as errors")
    ap.add_argument("--fix", action="store_true", help="rewrite NFC violations in place, then re-check")
    ap.add_argument(
        "--fix-tone",
        choices=("new", "old"),
        default=None,
        help="normalize open-syllable oa/oe/uy tone placement in place to 'new' (hoà) or 'old' (hòa)",
    )
    ap.add_argument(
        "--output",
        default=None,
        help="write normalized/fixed output for the target file to this path instead of modifying in place",
    )
    ap.add_argument("--ext", default=",".join(DEFAULT_EXTENSIONS), help="comma-separated file extensions")
    ap.add_argument("--refs", default=None, help="directory holding reference markdown tables")
    ap.add_argument("--list-rules", action="store_true", help="print every rule this skill emits, then exit")
    args = ap.parse_args(argv)

    if args.max_sentence_words is not None and args.max_sentence_words < 1:
        print("validate_copy.py: error: argument --max-sentence-words: must be at least 1", file=sys.stderr)
        return 2

    refs_dirs: List[pathlib.Path] = [pathlib.Path(args.refs)] if args.refs else [REF_DIR]
    if args.domain:
        raw_domains = [d.strip() for d in args.domain.split(",") if d.strip()]
        valid_choices = set(DOMAIN_SKILL_MAP) | {"all"}
        for d in raw_domains:
            if d not in valid_choices:
                print(
                    f"validate_copy.py: error: argument --domain: invalid choice: {d!r} "
                    f"(choose from {', '.join(repr(c) for c in sorted(valid_choices))})",
                    file=sys.stderr,
                )
                return 2
        if "all" in raw_domains:
            domain_tokens = sorted(set(DOMAIN_SKILL_MAP.values()))
        else:
            domain_tokens = []
            for d in raw_domains:
                slug = DOMAIN_SKILL_MAP[d]
                if slug not in domain_tokens:
                    domain_tokens.append(slug)
        script_dirs: List[pathlib.Path] = []
        domain_ref_dirs: List[pathlib.Path] = []
        for slug in domain_tokens:
            candidate_skill_dir = _resolve_domain_skill_dir(slug)
            if candidate_skill_dir is not None:
                if (candidate_skill_dir / "scripts").is_dir():
                    script_dirs.append(candidate_skill_dir / "scripts")
                if not args.refs and (candidate_skill_dir / "references").is_dir():
                    domain_ref_dirs.append(candidate_skill_dir / "references")
        if script_dirs:
            load_domain_rules_multi(script_dirs)
        if domain_ref_dirs and not args.refs:
            refs_dirs = domain_ref_dirs

    if args.doctype and DOCTYPES and args.doctype not in DOCTYPES:
        print(
            f"unknown doctype {args.doctype!r}; available doctypes: "
            + ", ".join(sorted(DOCTYPES)),
            file=sys.stderr,
        )
        return 2

    if args.list_rules:
        for rule, doc in sorted(RULE_DOCS.items()):
            print(f"{rule}  {doc}")
        return 0

    if not args.paths:
        ap.print_usage(sys.stderr)
        print("validate_copy.py: error: no paths given", file=sys.stderr)
        return 2

    blocklists = Blocklists(refs_dirs if len(refs_dirs) > 1 else refs_dirs[0])
    for missing in blocklists.missing:
        print(f"warning: reference file not found, some rules disabled: {missing}", file=sys.stderr)

    if args.register and args.register not in blocklists.registers:
        print(
            f"unknown register {args.register!r}; available registers: "
            + ", ".join(sorted(blocklists.registers)),
            file=sys.stderr,
        )
        return 2

    context_matrix = None
    if args.context is not None:
        if WRITING_CONTEXT is None or CONTEXT_MATRIX is None:
            print(
                "validate_copy.py: --context is unavailable: writing_context.py or context_matrix.py "
                f"is missing or broken next to {pathlib.Path(__file__).name}",
                file=sys.stderr,
            )
            return 2
        context_matrix = load_context_matrix(refs_dirs)
        if context_matrix is None or args.context not in context_matrix.profiles:
            available = ", ".join(sorted(context_matrix.profiles)) if context_matrix else "none (context-matrix.md not found)"
            print(f"unknown context {args.context!r}; available contexts: {available}", file=sys.stderr)
            return 2

    validator = Validator(blocklists, args.register, args.doctype,
                          context=args.context, context_matrix=context_matrix,
                          plain_phrases=load_plain_phrases(refs_dirs),
                          max_sentence_words=args.max_sentence_words)
    findings: List[Finding] = []
    missing_paths: List[str] = []

    if args.paths == ["-"]:
        stdin_text: Optional[str] = None
        try:
            stdin_text = _read_stdin()
        except UnicodeDecodeError as exc:
            findings.append(unreadable(pathlib.Path("<stdin>"), exc))
        if args.output and stdin_text is not None:
            out_path = pathlib.Path(args.output)
            if out_path.parent and not out_path.parent.exists():
                out_path.parent.mkdir(parents=True, exist_ok=True)
            out_text = unicodedata.normalize("NFC", stdin_text)
            if args.fix_tone:
                out_text = convert_tone_style(out_text, args.fix_tone)
            out_path.write_text(out_text, encoding="utf-8")
            if args.fix or args.fix_tone:
                stdin_text = out_text
        if stdin_text is not None:
            findings.extend(validator.check_text(stdin_text, pathlib.Path("<stdin>")))
        files_checked_count = 1
    else:
        extensions = tuple(
            e if e.startswith(".") else "." + e
            for e in (x.strip() for x in args.ext.split(","))
            if e
        )
        files = collect(args.paths, extensions, missing_paths)
        if not files:
            print("no files to check", file=sys.stderr)
            return 2

        target_files = files
        if args.output:
            if len(files) > 1:
                print("validate_copy.py: error: --output requires a single input file", file=sys.stderr)
                return 2
            try:
                src_text: Optional[str] = files[0].read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                src_text = None  # check_file below reports why
            if src_text is not None:
                out_path = pathlib.Path(args.output)
                if out_path.parent and not out_path.parent.exists():
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                out_text = unicodedata.normalize("NFC", src_text)
                if args.fix_tone:
                    out_text = convert_tone_style(out_text, args.fix_tone)
                out_path.write_text(out_text, encoding="utf-8")
                if (args.fix or args.fix_tone) and out_path.is_file():
                    target_files = [out_path]
        else:
            if args.fix:
                for path in files:
                    if fix_nfc(path):
                        print(f"fixed NFC: {path}", file=sys.stderr)

            if args.fix_tone:
                for path in files:
                    if fix_tone(path, args.fix_tone):
                        print(f"fixed tone ({args.fix_tone}): {path}", file=sys.stderr)

        for path in target_files:
            findings.extend(validator.check_file(path))
        files_checked_count = len(files)

    errors = sum(1 for f in findings if f.severity == ERROR)
    warnings = len(findings) - errors

    if args.as_json:
        print(json.dumps({
            "files_checked": files_checked_count,
            "errors": errors,
            "warnings": warnings,
            "findings": [f.as_dict() for f in findings],
        }, ensure_ascii=False, indent=2))
    else:
        for f in findings:
            print(f.render())
        if findings:
            print()
        print(f"{files_checked_count} file(s) checked · {errors} error(s) · {warnings} warning(s)")
        if not findings and not missing_paths:
            print("clean")

    if validator.suggestions:
        first_path, preset = validator.suggestions[0]
        more = len(validator.suggestions) - 1
        print(
            f"hint: {first_path} reads like context '{preset}'"
            + (f" (+{more} more file(s) with a likely context)" if more else "")
            + f"; re-run with --context {preset} to apply it (nothing is applied on a guess)",
            file=sys.stderr,
        )

    if missing_paths:
        print(f"{len(missing_paths)} path(s) not found and not checked", file=sys.stderr)
        return 2
    if errors:
        return 1
    if warnings and args.strict:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import date, datetime
from html.parser import HTMLParser
from typing import NamedTuple

from app.sec.client import SecError
from app.sec.discovery import Annual

PARSER = "sec-html-1"
CHUNKER = "section-2000-1"
CHUNK_LIMIT = 2000
ITEM = re.compile(r"^item\s+([1-9][0-9]?[a-c]?)\b[.\s:|–—-]*(.*)$", re.I)
TITLES = {
    "1": "business",
    "1A": "risk factors",
    "1B": "unresolved staff",
    "1C": "cybersecurity",
    "2": "properties",
    "3": "legal proceedings",
    "4": "mine safety",
    "5": "market for",
    "6": ("reserved", "selected financial"),
    "7": "management",
    "7A": "quantitative",
    "8": "financial statements",
    "9": "changes in",
    "9A": "controls",
    "9B": "other information",
    "9C": "disclosure",
    "10": "directors",
    "11": "executive compensation",
    "12": "security ownership",
    "13": "certain relationships",
    "14": "principal account",
    "15": "exhibits",
    "16": "form 10-k summary",
}
BLOCK = {"div", "p", "li", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6", "tr"}
VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}
DEI = {
    "documenttype",
    "documentfiscalyearfocus",
    "documentperiodenddate",
    "entitycentralindexkey",
    "amendmentflag",
}
OMIT_TAGS = {
    "head",
    "script",
    "style",
    "nav",
    "noscript",
    "ix:header",
    "ix:hidden",
    "ix:resources",
    "ix:references",
}


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def stable_id(*parts) -> str:
    return digest(json.dumps(parts, ensure_ascii=False, separators=(",", ":")))


def clean(value: str) -> str:
    return " ".join(value.replace("\u200b", "").replace("\u00ad", "").split())


class Element(NamedTuple):
    tag: str
    hidden: bool
    cover_fact: str | None
    values: list[str]
    internal_link: bool


class VisibleHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.buf = []
        self.blocks = []
        self.linked = False
        self.in_row = 0
        self.cover = defaultdict(set)
        self.omitted = Counter()

    def flush(self):
        line = clean("".join(self.buf)).strip(" |")
        if line:
            self.blocks.append((line, self.linked))
        self.buf.clear()
        self.linked = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        parent_hidden = bool(self.stack and self.stack[-1].hidden)
        style = re.sub(r"\s+", "", (attrs.get("style") or "").lower())
        omit = tag if tag in OMIT_TAGS else None
        if (
            "hidden" in attrs
            or (attrs.get("aria-hidden") or "").lower() == "true"
            or "display:none" in style
            or "visibility:hidden" in style
        ):
            omit = "hidden"
        hidden = parent_hidden or bool(omit)
        if omit and not parent_hidden:
            self.omitted[omit] += 1
        if not hidden:
            if tag in BLOCK:
                if self.in_row and tag != "tr":
                    self.buf.append(" ")
                else:
                    self.flush()
            if tag == "tr":
                self.in_row += 1
            if tag in {"td", "th"} and self.buf:
                self.buf.append(" | ")
            if tag == "br":
                if self.in_row:
                    self.buf.append(" ")
                else:
                    self.flush()
        if tag not in VOID:
            name = (attrs.get("name") or "").lower()
            capture = (
                name[4:]
                if tag.startswith("ix:") and name.startswith("dei:") and name[4:] in DEI
                else None
            )
            link = tag == "a" and (attrs.get("href") or "").startswith("#")
            if len(self.stack) >= 1024:
                raise SecError("malformed_html")
            self.stack.append(Element(tag, hidden, capture, [], link))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index].tag == tag:
                while len(self.stack) > index:
                    end, hidden, capture, values, _ = self.stack.pop()
                    if capture and (value := clean("".join(values))):
                        self.cover[capture].add(value)
                    if not hidden and end == "tr":
                        self.in_row -= 1
                    if not hidden and end in BLOCK and not self.in_row:
                        self.flush()
                return

    def handle_data(self, value):
        for _, _, capture, values, _ in reversed(self.stack):
            if capture:
                values.append(value)
                break
        if self.stack and self.stack[-1].hidden:
            return
        self.buf.append(value)
        if value.strip() and any(frame.internal_link for frame in self.stack):
            self.linked = True


def sec_date(value: str) -> date:
    for pattern in ("%Y-%m-%d", "%B %d, %Y", "%b %d, %Y", "%m/%d/%Y", "%B %d %Y"):
        try:
            return datetime.strptime(clean(value), pattern).date()
        except ValueError:
            continue
    raise SecError("report_period_mismatch")


def verify_cover(doc: VisibleHTML, annual: Annual) -> None:
    cover = doc.cover
    if any(len(values) > 1 for values in cover.values()):
        raise SecError("ambiguous_cover")
    fields = {key: next(iter(values)) for key, values in cover.items()}
    front = " ".join(line for line, _ in doc.blocks)[:16000]
    form = fields.get("documenttype", "").strip().upper()
    if not form:
        match = re.search(r"\bFORM\s+(10-K(?:/A)?)\b", front, re.I)
        form = match[1].upper() if match else ""
    if form == "10-K" and fields.get("amendmentflag", "").lower() == "true":
        form = "10-K/A"
    if form != annual.form:
        raise SecError("form_mismatch")
    if (
        "entitycentralindexkey" in fields
        and fields["entitycentralindexkey"].zfill(10) != annual.cik
    ):
        raise SecError("cik_mismatch")
    visible = re.search(
        r"fiscal year ended\s+([A-Za-z]+\s+[0-9]{1,2},?\s+[0-9]{4}|"
        r"[0-9]{4}-[0-9]{2}-[0-9]{2})",
        front,
        re.I,
    )
    dates = [
        sec_date(s)
        for s in (fields.get("documentperiodenddate"), visible[1] if visible else None)
        if s
    ]
    if not dates or any(day != annual.period for day in dates):
        raise SecError("report_period_mismatch")
    year = fields.get("documentfiscalyearfocus")
    if year is None and visible:
        year = str(annual.period.year)
    if year != str(annual.year):
        raise SecError("fiscal_year_unverified")


def parse_filing(body: bytes, annual: Annual) -> tuple[list[tuple[str, str, str]], dict]:
    doc = VisibleHTML()
    encoding = "utf-8-sig"
    # EDGAR also contains legacy Windows-encoded HTML. Respect an explicit declaration.
    declared = re.search(rb"charset\s*=\s*[\"']?(windows-1252|iso-8859-1)\b", body[:4096], re.I)
    if declared:
        encoding = declared[1].decode("ascii")
    try:
        doc.feed(body.decode(encoding))
        doc.close()
        doc.flush()
    except (UnicodeError, AssertionError, ValueError) as exc:
        raise SecError("malformed_html") from exc
    verify_cover(doc, annual)
    sections = {}
    omitted = doc.omitted
    unknown = []
    key = None
    for line, linked in doc.blocks:
        match = ITEM.match(line)
        if (
            line.casefold() == "table of contents"
            or match
            and (linked or re.search(r"(?:\.{3,}|\|\s*)\s*[0-9]+\s*$", line))
        ):
            omitted["navigation"] += 1
            continue
        if match and len(line) <= 220:
            item = match[1].upper()
            title = match[2].strip(" []|.")
            if item in TITLES and (not title or title.casefold().startswith(TITLES[item])):
                key = item
                sections.setdefault(key, [f"Item {item}." + (f" {title}" if title else ""), []])
                continue
            if not title.casefold().startswith(("of ", "in ", "and ", "above", "below")):
                unknown.append(line[:120])
                key = None
                continue
        if key is None:
            omitted["outside_recognized_item"] += 1
        elif (
            not sections[key][1]
            and sections[key][0].endswith(".")
            and line.casefold().startswith(TITLES[key])
        ):
            sections[key][0] += " " + line
        else:
            sections[key][1].append(line)
    retained = [(k, label, "\n".join(lines)) for k, (label, lines) in sections.items() if lines]
    keys = {key for key, _, _ in retained}
    diagnostics = {
        "sections": len(retained),
        "words": sum(len(s.split()) for _, _, s in retained),
        "omitted": dict(omitted),
        "unrecognized_headings": unknown,
        "empty_items": [k for k, (_, lines) in sections.items() if not lines],
        "missing_items": sorted(TITLES.keys() - keys),
        "warnings": ["unrecognized_item_heading"] if unknown else [],
    }
    if not retained:
        error = SecError("no_source_sections")
        error.parse_diagnostics = diagnostics
        raise error
    return retained, diagnostics


def spans(content: str) -> Iterator[tuple[int, int]]:
    start = 0
    while start < len(content):
        end = min(start + CHUNK_LIMIT, len(content))
        if end < len(content):
            split = content.rfind("\n", start + 1, end + 1)
            if split < 0:
                split = content.rfind(" ", start + 1, end + 1)
            if split > start:
                end = split
        yield start, end
        start = end
        while start < len(content) and content[start].isspace():
            start += 1

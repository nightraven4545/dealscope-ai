"""Read visible cells and inline contexts from the reviewed consolidated statements."""

import re
from collections import deque
from datetime import date, datetime
from decimal import Decimal
from xml.etree import ElementTree as ET

from app.finance.mapping import INSTANTS, ROWS, TAGS, YEARS, FinanceError

IX = "{http://www.xbrl.org/2013/inlineXBRL}"
XBRL = "{http://www.xbrl.org/2003/instance}"
HTML = "{http://www.w3.org/1999/xhtml}"
TITLE_WORDS = {
    "income": ("income", "earnings"),
    "balance": ("balance sheet",),
    "cash": ("cash flows",),
}


def visible(node):
    return " ".join("".join(node.itertext()).split())


def full_year(start, end):
    return start is not None and (end - start).days + 1 in (364, 365, 366, 371)


def amount(value):
    token = value.replace(",", "").replace("$", "").replace(" ", "").replace("\u2212", "-")
    if token in ("—", "–", "-"):
        return Decimal(0)
    if token.startswith("(") and token.endswith(")"):
        token = "-" + token[1:-1]
    return Decimal(token) if re.fullmatch(r"-?\d+(?:\.\d+)?", token) else None


def header(value):
    if re.fullmatch(r"20\d\d", value):
        return int(value), None
    if re.fullmatch(r"[A-Za-z]+ \d{1,2},\s*20\d\d", value):
        day = datetime.strptime(re.sub(r",\s*", ", ", value), "%B %d, %Y").date()
        return day.year, day
    return None


def base_usd(value, scale):
    # Shifting a power-of-ten scale preserves every printed digit, independent of Decimal context.
    sign, digits, exponent = value.as_tuple()
    return format(Decimal((sign, digits, exponent + len(str(scale)) - 1)), "f")


def statement_lines(body, entity_id, layout):
    """Index table columns by their printed headers, including cells spanning dollar signs."""
    try:
        doc = ET.fromstring(body)
    except ET.ParseError as exc:
        raise FinanceError("invalid_statement_document") from exc
    contexts = {}
    for node in doc.iter(XBRL + "context"):
        if (
            node.findtext(".//" + XBRL + "identifier") != entity_id
            or node.find(".//" + XBRL + "segment") is not None
            or node.find(".//" + XBRL + "scenario") is not None
        ):
            continue
        p = node.find(XBRL + "period")
        if p is None:
            continue
        start = p.findtext(XBRL + "startDate")
        end = p.findtext(XBRL + "endDate") or p.findtext(XBRL + "instant")
        if end:
            contexts[node.get("id")] = (
                date.fromisoformat(start) if start else None,
                date.fromisoformat(end),
            )
    usd = {
        n.get("id")
        for n in doc.iter(XBRL + "unit")
        if len(n) == 1 and n.findtext(XBRL + "measure") == "iso4217:USD"
    }
    positions = dict(zip(layout, ROWS, strict=True))
    previous = deque(maxlen=6)
    lines = []
    table_number = -1
    for node in doc.iter():
        if node.tag == HTML + "table":
            table_number += 1
            kind = positions.get(table_number)
            if kind:
                title = next(
                    (
                        s
                        for s in reversed(previous)
                        if "consolidated" in s.lower()
                        and any(w in s.lower() for w in TITLE_WORDS[kind])
                    ),
                    None,
                )
                scale_label = next(
                    (
                        s
                        for s in reversed(previous)
                        if re.search(r"\bin (millions|thousands|dollars)\b", s, re.I)
                    ),
                    None,
                )
                if not title or not scale_label:
                    raise FinanceError("unverified_statement_heading")
                scale = (
                    10**6
                    if "million" in scale_label.lower()
                    else 1000
                    if "thousand" in scale_label.lower()
                    else 1
                )
                section = list(
                    table_lines(node, kind, contexts, usd, table_number, title, scale, scale_label)
                )
                for line in section:
                    if line["evidence_kind"] == "printed":
                        periods = {
                            (r["start"], r["end"])
                            for r in section
                            if r["year"] == line["year"]
                            and r["evidence_kind"] == "inline"
                            and r["valid"]
                        }
                        if len(periods) == 1:
                            line["start"], line["end"] = periods.pop()
                        else:
                            line["valid"] = False
                lines.extend(section)
        elif len(node) == 0 and node.text and node.text.strip():
            previous.append(" ".join(node.text.split()))
    return lines


def table_lines(table, kind, contexts, usd, table_number, title, scale, scale_label):
    headers = {}
    for row_number, row in enumerate(table.iter(HTML + "tr")):
        cells = [c for c in row if c.tag in {HTML + "td", HTML + "th"}]
        if not cells:
            continue
        label = visible(cells[0])
        metric = next(
            (m for m, pattern in ROWS[kind].items() if re.fullmatch(pattern, label, re.I)), None
        )
        col = 0
        for cell in cells:
            span = int(cell.get("colspan", "1"))
            printed = visible(cell)
            if metric is None:
                heading = header(printed)
                if heading:
                    for pos in range(col, col + span):
                        headers[pos] = (*heading, printed)
            elif col in headers and headers[col][0] in YEARS:
                year, heading_end, column = headers[col]
                face = amount(printed)
                location = dict(
                    year=year,
                    metric=metric,
                    statement=title,
                    line_label=label,
                    period_column=column,
                    printed_value=printed,
                    printed_scale=str(scale),
                    scale_label=scale_label,
                    row_locator=f"table[{table_number}]/tr[{row_number}]/column[{col}]",
                )
                inline_facts = list(cell.iter(IX + "nonFraction"))
                if not inline_facts and face is not None:
                    outflow = metric == "capex"
                    yield dict(
                        **location,
                        evidence_kind="printed",
                        start=None,
                        end=None,
                        concept=None,
                        normalized_usd=base_usd(face.copy_negate() if outflow else face, scale),
                        sign="outflow" if outflow else "negative" if face < 0 else "positive",
                        rounding_tolerance_usd=format(
                            Decimal(1).scaleb(face.as_tuple().exponent) * scale / 2, "f"
                        ),
                        valid=(not outflow or face <= 0)
                        and (metric != "net_income" or "attributable" in label.lower()),
                    )
                found_period = False
                for fact in inline_facts:
                    context_ref = fact.get("contextRef")
                    period = contexts.get(context_ref)
                    if period is None:
                        continue
                    start, end = period
                    if end.year != year or (heading_end and end != heading_end):
                        continue
                    if (start is None) != (metric in INSTANTS) or (
                        start and not full_year(start, end)
                    ):
                        continue
                    concept = fact.get("name", "")
                    found_period = True
                    inline = amount(visible(fact))
                    if inline is not None and fact.get("sign") == "-":
                        inline = inline.copy_negate()
                    if face is None or inline is None:
                        valid = False
                    elif metric == "capex":
                        valid = face <= 0 and face.copy_negate() == inline
                    else:
                        valid = face == inline
                    valid = (
                        valid
                        and fact.get("unitRef") in usd
                        and int(fact.get("scale", "0")) == len(str(scale)) - 1
                        and concept in {"us-gaap:" + t for t in TAGS[metric]}
                    )
                    yield {
                        **location,
                        "evidence_kind": "inline",
                        "start": start.isoformat() if start else None,
                        "end": end.isoformat(),
                        "concept": concept,
                        "sign": "outflow"
                        if metric == "capex" and face is not None and face < 0
                        else "negative"
                        if face is not None and face < 0
                        else "positive",
                        "normalized_usd": base_usd(inline, scale) if inline is not None else None,
                        "rounding_tolerance_usd": "0",
                        "context_id": context_ref,
                        "inline_id": fact.get("id"),
                        "valid": valid,
                    }
                if inline_facts and not found_period and face is not None:
                    yield dict(
                        **location,
                        evidence_kind="unverified_inline",
                        start=None,
                        end=None,
                        concept=inline_facts[0].get("name"),
                        normalized_usd=None,
                        valid=False,
                    )
            col += span

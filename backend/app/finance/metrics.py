from datetime import timedelta
from decimal import ROUND_HALF_EVEN, Decimal, localcontext

# (role, as-filed metric, issuer FY offset) in formula order.
FORMULAS = {
    "gross_margin": (("gross_profit", "gross_profit", 0), ("revenue", "revenue", 0)),
    "operating_margin": (("operating_income", "operating_income", 0), ("revenue", "revenue", 0)),
    "revenue_yoy": (("revenue_current", "revenue", 0), ("revenue_prior", "revenue", -1)),
    "fcf_proxy": (("operating_cash_flow", "operating_cash_flow", 0), ("capex", "capex", 0)),
}


def dollars(value):
    if value == 0:
        return "0"
    s = format(value, "f")
    return s.rstrip("0").rstrip(".") if "." in s else s


def working_precision(a, b):
    return max(
        34, max(a.adjusted(), b.adjusted()) - min(a.as_tuple().exponent, b.as_tuple().exponent) + 38
    )


def exact_difference(a, b):
    with localcontext() as ctx:
        ctx.prec = working_precision(a, b)
        return a - b


def derived(metric, year, cells, facts):
    operands, inputs, notes = [], [], []
    for role, name, offset in FORMULAS[metric]:
        cell = cells.get((year + offset, name))
        fact_id = cell["operands"][0]["fact_id"] if cell else None
        op = {"role": role, "fact_id": fact_id}
        if fact_id:
            inputs.append(facts[fact_id])
        else:
            op["missing_reason"] = cell["missing_reason"] if cell else "missing_period"
        operands.append(op)
        if cell:
            notes.extend(cell["selection_notes"])
    result = dict(
        metric=metric,
        kind="derived",
        formula_id=metric,
        value=None,
        unit="USD" if metric == "fcf_proxy" else "percent",
        operands=operands,
        missing_reason=None,
        selection_notes=notes,
    )
    if len(inputs) != 2:
        return dict(result, missing_reason="missing_operand")
    a, b = inputs
    compatible = (
        a["ticker"] == b["ticker"]
        and a["unit"] == b["unit"] == "USD"
        and a["start_date"]
        and b["start_date"]
    )
    if metric == "revenue_yoy":
        compatible = (
            compatible
            and b["end_date"] + timedelta(days=1) == a["start_date"]
            and not (
                a["accession"] != b["accession"]
                and any(n["reason"] == "changed_comparative" for n in notes)
            )
        )
    else:
        compatible = compatible and (a["start_date"], a["end_date"]) == (
            b["start_date"],
            b["end_date"],
        )
    if not compatible:
        return dict(result, missing_reason="incompatible_period")
    x, y = Decimal(a["value"]), Decimal(b["value"])
    with localcontext() as ctx:
        # Include sufficient integer and fractional digits for exact subtraction before division.
        ctx.prec = working_precision(x, y)
        if metric == "fcf_proxy":
            result["value"] = dollars(x - y)
        elif y == 0:
            result["missing_reason"] = "zero_denominator"
        else:
            value = (x - y if metric == "revenue_yoy" else x) * 100 / y
            result["value"] = format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN), "f")
    return result

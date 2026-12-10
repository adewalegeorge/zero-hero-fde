"""Invoice endpoints for the Atlas Freight billing service (fixture code)."""

from decimal import Decimal


def invoice_total(line_items):
    return sum((Decimal(str(item["amount"])) for item in line_items), Decimal("0"))

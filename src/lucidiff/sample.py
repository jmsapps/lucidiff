"""A synthetic multi-file change used by ``--demo``.

The sample is built through the same generator the CLI uses, so what you see in
demo output is genuinely produced by the diff engine rather than hard-coded.
It deliberately covers every rendering path: multi-hunk edits with word-level
changes, a new file, a deleted file, a rename, and a binary file.
"""

from __future__ import annotations

from .generate import diff_texts
from .model import FilePatch, Patch, Status

_PRICING_OLD = '''"""Order pricing helpers."""

from decimal import Decimal

TAX_RATE = Decimal("0.07")


def subtotal(items):
    total = Decimal("0")
    for item in items:
        total += item.price * item.quantity
    return total


def apply_discount(total, code):
    if code == "SAVE10":
        return total * Decimal("0.9")
    return total


def compute_total(items, code=None):
    """Return the grand total for an order."""
    total = subtotal(items)
    total = apply_discount(total, code)
    return total + total * TAX_RATE
'''

_PRICING_NEW = '''"""Order pricing helpers."""

from decimal import ROUND_HALF_UP, Decimal

DEFAULT_TAX_RATE = Decimal("0.0825")
DISCOUNTS = {
    "SAVE10": Decimal("0.90"),
    "SAVE25": Decimal("0.75"),
}

CENTS = Decimal("0.01")


def subtotal(items):
    total = Decimal("0")
    for item in items:
        total += item.unit_price * item.quantity
    return total.quantize(CENTS, rounding=ROUND_HALF_UP)


def apply_discount(total, code):
    if code is None:
        return total
    try:
        return total * DISCOUNTS[code]
    except KeyError:
        raise ValueError("unknown discount code: {!r}".format(code))


def compute_total(items, code=None, tax_rate=DEFAULT_TAX_RATE):
    """Return the grand total for an order, rounded to cents."""
    total = apply_discount(subtotal(items), code)
    taxed = total + total * tax_rate
    return taxed.quantize(CENTS, rounding=ROUND_HALF_UP)
'''

_MODELS_OLD = """from dataclasses import dataclass


@dataclass
class LineItem:
    sku: str
    price: float
    quantity: int
"""

_MODELS_NEW = """from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class LineItem:
    sku: str
    unit_price: Decimal
    quantity: int = 1
"""

_TESTS_NEW = """from decimal import Decimal

import pytest

from orders.models import LineItem
from orders.pricing import compute_total


def test_total_is_rounded_to_cents():
    items = [LineItem("ABC", Decimal("19.99"), 3)]
    assert compute_total(items) == Decimal("64.92")


def test_unknown_discount_code_is_rejected():
    with pytest.raises(ValueError):
        compute_total([], code="NOPE")
"""

_LEGACY_OLD = """# Superseded by pricing.DEFAULT_TAX_RATE.

STATE_RATES = {"CA": 0.0725, "NY": 0.04, "TX": 0.0625}


def lookup_rate(state):
    return STATE_RATES.get(state, 0.05)
"""

_DOCS_OLD = """# Pricing

Totals are computed with a flat 7% tax rate.
Discount codes are hard-coded in `pricing.py`.
"""

_DOCS_NEW = """# Pricing

Totals are computed with a configurable tax rate (default 8.25%).
Discount codes live in the `DISCOUNTS` table in `pricing.py`.
All money is `Decimal` and rounded half-up to cents.
"""


def sample_patch() -> Patch:
    """Build the demo :class:`Patch`."""
    files = [
        diff_texts(
            _PRICING_OLD,
            _PRICING_NEW,
            "src/orders/pricing.py",
            "src/orders/pricing.py",
            context=3,
        ),
        diff_texts(
            _MODELS_OLD,
            _MODELS_NEW,
            "src/orders/models.py",
            "src/orders/models.py",
            context=3,
        ),
        diff_texts("", _TESTS_NEW, None, "tests/test_pricing.py", context=3),
        diff_texts(_LEGACY_OLD, "", "src/orders/legacy_tax.py", None, context=3),
        diff_texts(
            _DOCS_OLD,
            _DOCS_NEW,
            "docs/PRICING.md",
            "docs/pricing.md",
            context=3,
            status=Status.RENAMED,
        ),
        FilePatch(
            old_path="assets/logo.png",
            new_path="assets/logo.png",
            status=Status.BINARY,
            is_binary=True,
            note="binary file (4.1 KiB → 3.8 KiB)",
        ),
    ]
    files[4].similarity = 62
    return Patch(files=files)

"""Pure saga decision rules.

These are deliberately framework-free and side-effect-free so the business logic
can be unit-tested with zero I/O. The services (adapters) call them and translate
the decision into emitted events.
"""

# Toy thresholds standing in for a real inventory/risk check.
INVENTORY_LIMIT_CENTS = 1_000_000  # orders above this are "out of stock"
PAYMENT_LIMIT_CENTS = 500_000  # charges above this are "declined"


def inventory_can_reserve(amount_cents: int) -> bool:
    """True when stock can cover the order."""
    return 0 < amount_cents < INVENTORY_LIMIT_CENTS


def payment_can_charge(amount_cents: int) -> bool:
    """True when the payment is approved."""
    return 0 < amount_cents < PAYMENT_LIMIT_CENTS

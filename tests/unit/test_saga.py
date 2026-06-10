"""The saga decision rules are pure, so they test with zero I/O."""

from flux.domain.saga import (
    INVENTORY_LIMIT_CENTS,
    PAYMENT_LIMIT_CENTS,
    inventory_can_reserve,
    payment_can_charge,
)


def test_small_order_reserves_and_charges() -> None:
    assert inventory_can_reserve(4_200)
    assert payment_can_charge(4_200)


def test_huge_order_fails_inventory() -> None:
    assert not inventory_can_reserve(INVENTORY_LIMIT_CENTS + 1)


def test_large_order_reserves_but_payment_declines() -> None:
    amount = PAYMENT_LIMIT_CENTS + 1  # below inventory limit, above payment limit
    assert inventory_can_reserve(amount)
    assert not payment_can_charge(amount)


def test_nonpositive_amount_is_rejected() -> None:
    assert not inventory_can_reserve(0)
    assert not payment_can_charge(-1)

import pytest

from nour_transfers.rules import can_transfer, days_of_cover, priority


# ---- days_of_cover
def test_cover_is_true_division():
    assert days_of_cover(stock=10, avg_daily_sales=4) == 2.5
    assert days_of_cover(stock=0, avg_daily_sales=2) == 0.0


def test_no_sales_is_none_whatever_the_stock():
    assert days_of_cover(stock=0, avg_daily_sales=0) is None
    assert days_of_cover(stock=500, avg_daily_sales=0) is None


@pytest.mark.parametrize("stock, sales", [(-1, 2), (5, -0.5)])
def test_negative_inputs_raise(stock, sales):
    with pytest.raises(ValueError):
        days_of_cover(stock=stock, avg_daily_sales=sales)


# ---- priority
def test_none_cover_is_normal_even_for_chronic():
    assert priority(is_chronic=True, cover_days=None) == "normal"
    assert priority(is_chronic=False, cover_days=None) == "normal"


def test_chronic_under_three_days_is_urgent():
    assert priority(is_chronic=True, cover_days=0.0) == "urgent"
    assert priority(is_chronic=True, cover_days=2.99) == "urgent"


def test_exactly_three_days_is_not_urgent():
    assert priority(is_chronic=True, cover_days=3) == "high"
    assert priority(is_chronic=True, cover_days=3.0) == "high"


def test_non_chronic_low_cover_is_high_not_urgent():
    assert priority(is_chronic=False, cover_days=0.0) == "high"
    assert priority(is_chronic=False, cover_days=2.0) == "high"


def test_high_boundary_at_seven_days():
    assert priority(is_chronic=False, cover_days=6.99) == "high"
    assert priority(is_chronic=True, cover_days=6.99) == "high"
    assert priority(is_chronic=False, cover_days=7) == "normal"
    assert priority(is_chronic=True, cover_days=7.0) == "normal"


# ---- can_transfer
def test_keeping_exactly_the_reserve_is_allowed():
    assert can_transfer(from_stock=40, quantity=30, reserve=10) is True
    assert can_transfer(from_stock=11, quantity=1, reserve=10) is True


def test_one_unit_below_reserve_is_refused():
    assert can_transfer(from_stock=40, quantity=31, reserve=10) is False
    assert can_transfer(from_stock=10, quantity=1, reserve=10) is False


@pytest.mark.parametrize("quantity", [0, -1])
def test_quantity_must_be_at_least_one(quantity):
    assert can_transfer(from_stock=100, quantity=quantity, reserve=0) is False


def test_returns_a_real_bool():
    assert type(can_transfer(from_stock=5, quantity=1, reserve=0)) is bool
    assert type(can_transfer(from_stock=5, quantity=9, reserve=0)) is bool

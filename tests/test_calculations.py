import pytest

from cuadre.models import ReconciliationAmounts
from cuadre.calculations import calculate_expected_cash, format_cop


def test_normal_reconciliation():
    amounts = ReconciliationAmounts(
        net_sales=1_000_000,
        cards=300_000,
        qr=100_000,
        sistecredito=100_000,
        addi=50_000,
        coupons_redeemed=10_000,
        coupons_sold_cash=5_000,
        coupons_sold_other_method=8_000,
        coupons_sold_other_method_details="Tarjeta y QR",
        expenses=20_000,
        sistecredito_collections=30_000,
    )
    assert calculate_expected_cash(amounts) == 455_000


def test_all_zero_values():
    assert calculate_expected_cash(ReconciliationAmounts()) == 0


def test_negative_expected_cash_is_preserved():
    amounts = ReconciliationAmounts(net_sales=100_000, cards=150_000)
    assert calculate_expected_cash(amounts) == -50_000


def test_informational_fields_do_not_affect_cash():
    amounts = ReconciliationAmounts(
        net_sales=100_000,
        bags=20,
        bags_value=700,
        garments=15,
        garments_exchange=3,
        field_notes={
            "garments_exchange": "Tres prendas entregadas por cambio."},
    )
    assert calculate_expected_cash(amounts) == 100_000


def test_field_notes_do_not_affect_cash():
    amounts = ReconciliationAmounts(
        net_sales=100_000,
        field_notes={"net_sales": "Net sales from POS"},
    )
    assert calculate_expected_cash(amounts) == 100_000


def test_other_method_coupon_sales_require_payment_details():
    with pytest.raises(ValueError):
        ReconciliationAmounts(coupons_sold_other_method=5_000)


def test_other_method_coupon_details_are_trimmed():
    amounts = ReconciliationAmounts(
        coupons_sold_other_method=5_000,
        coupons_sold_other_method_details="  Tarjeta y QR  ",
    )
    assert amounts.coupons_sold_other_method_details == "Tarjeta y QR"


def test_other_method_coupon_details_must_be_text():
    with pytest.raises(TypeError):
        ReconciliationAmounts(
            coupons_sold_other_method_details=123
        )


def test_negative_input_is_rejected():
    with pytest.raises(ValueError):
        ReconciliationAmounts(net_sales=-1)


def test_float_input_is_rejected():
    with pytest.raises(TypeError):
        ReconciliationAmounts(net_sales=100.5)


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        (0, "$0"),
        (1250000, "$1.250.000"),
        (-500, "-$500"),
    ],
)
def test_format_cop(amount, expected):
    assert format_cop(amount) == expected


def test_field_notes_are_immutable():
    amounts = ReconciliationAmounts(
        net_sales=100000,
        field_notes={"net_sales": "POS"},
    )

    with pytest.raises(TypeError):
        amounts.field_notes["net_sales"] = "Changed"


def test_other_method_coupon_sales_do_not_change_expected_cash():
    common_values = {
        "net_sales": 1_640_000,
        "cards": 290_000,
        "qr": 510_000,
        "addi": 50_000,
    }

    without_other_method = ReconciliationAmounts(
        **common_values,
        coupons_sold_other_method=0,
    )

    with_other_method = ReconciliationAmounts(
        **common_values,
        coupons_sold_other_method=100_000,
        coupons_sold_other_method_details="QR",
    )

    assert calculate_expected_cash(without_other_method) == 790_000
    assert calculate_expected_cash(with_other_method) == 790_000


def test_bold_reduces_expected_cash_like_qr():
    qr_amount = 100_000

    qr_reconciliation = ReconciliationAmounts(
        net_sales=500_000,
        qr=qr_amount,
    )

    bold_reconciliation = ReconciliationAmounts(
        net_sales=500_000,
        bold=qr_amount,
    )

    assert calculate_expected_cash(qr_reconciliation) == 400_000
    assert calculate_expected_cash(bold_reconciliation) == 400_000

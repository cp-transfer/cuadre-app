
import re
from datetime import date, datetime, timezone

import pytest

from cuadre.models import (
    CashVerification,
    Reconciliation,
    ReconciliationAmounts,
)
from cuadre.reporting.pdf_report import (
    PAGE_WIDTH,
    PRINT_HORIZONTAL_OFFSET,
    SIDE_MARGIN,
    generate_reconciliation_pdf,
)


@pytest.fixture
def reconciliation():
    amounts = ReconciliationAmounts(
        net_sales=500000,
        coupons_sold_cash=100000,
        coupons_sold_other_method=50000,
        coupons_sold_other_method_details="Transferencia",
        coupons_redeemed=20000,
        qr=100000,
        bold=25000,
        cards=100000,
        sistecredito=80000,
        addi=50000,
        expenses=30000,
        sistecredito_collections=10000,
        bags=5,
        bags_value=3500,
        garments=20,
        garments_exchange=2,
        field_notes={
            "net_sales": "Venta del día",
            "qr": "Pago confirmado",
            "bold": "Pago confirmado",
            "garments_exchange": (
                "Juan recibe dos prendas por dotación."
            ),
        },
    )

    return Reconciliation(
        date=date(2026, 11, 18),
        store_code="05",
        store_name="LLUVIA",
        amounts=amounts,
        cash_verification=CashVerification(matches_expected=True),
        employee_name="Empleado de prueba",
    )


def _pdf_dimensions(path):
    content = path.read_bytes()

    match = re.search(
        rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]",
        content,
    )

    assert match is not None

    return float(match.group(1)), float(match.group(2))


def test_pdf_is_generated(reconciliation, tmp_path):
    output = tmp_path / "conciliacion.pdf"

    result = generate_reconciliation_pdf(reconciliation, output)

    assert result == output
    assert output.exists()
    assert output.read_bytes().startswith(b"%PDF")


def test_pdf_has_80mm_width(reconciliation, tmp_path):
    output = tmp_path / "conciliacion.pdf"

    generate_reconciliation_pdf(reconciliation, output)

    width, height = _pdf_dimensions(output)

    assert width == pytest.approx(80 * 72 / 25.4, abs=0.02)
    assert height > width


def test_pdf_body_width_is_72mm():
    assert SIDE_MARGIN == pytest.approx(4 * 72 / 25.4)
    assert PAGE_WIDTH - 2 * SIDE_MARGIN == pytest.approx(
        72 * 72 / 25.4
    )


def test_pdf_compensates_for_printer_horizontal_offset():
    assert PRINT_HORIZONTAL_OFFSET == pytest.approx(3 * 72 / 25.4)


def test_pdf_height_increases_with_long_comments(
    reconciliation,
    tmp_path,
):
    short_output = tmp_path / "short.pdf"
    long_output = tmp_path / "long.pdf"

    generate_reconciliation_pdf(reconciliation, short_output)

    long_note = "Comentario extenso. " * 300

    amounts = ReconciliationAmounts(
        **{
            field: getattr(reconciliation.amounts, field)
            for field in (
                "net_sales",
                "cards",
                "qr",
                "bold",
                "sistecredito",
                "addi",
                "coupons_redeemed",
                "coupons_sold_cash",
                "coupons_sold_other_method",
                "expenses",
                "sistecredito_collections",
                "bags",
                "bags_value",
                "garments",
                "garments_exchange",
            )
        },
        coupons_sold_other_method_details=(
            reconciliation.amounts.coupons_sold_other_method_details
        ),
        field_notes={
            **dict(reconciliation.amounts.field_notes),
            "net_sales": long_note,
        },
    )

    long_reconciliation = Reconciliation(
        date=reconciliation.date,
        store_code=reconciliation.store_code,
        store_name=reconciliation.store_name,
        amounts=amounts,
        cash_verification=reconciliation.cash_verification,
        employee_name=reconciliation.employee_name,
    )

    generate_reconciliation_pdf(long_reconciliation, long_output)

    _, short_height = _pdf_dimensions(short_output)
    _, long_height = _pdf_dimensions(long_output)

    assert long_height > short_height


def test_report_requires_cash_verification():
    incomplete = Reconciliation(
        date=date(2026, 11, 18),
        store_code="05",
        store_name="LLUVIA",
        amounts=ReconciliationAmounts(),
    )

    with pytest.raises(ValueError, match="Cash verification"):
        generate_reconciliation_pdf(
            incomplete,
            "unused.pdf",
        )


def test_pdf_rejects_naive_submission_timestamp(
    reconciliation,
    tmp_path,
):
    submitted_at = datetime(2026, 11, 18, 16, 30)

    with pytest.raises(ValueError, match="timezone-aware"):
        generate_reconciliation_pdf(
            reconciliation,
            tmp_path / "report.pdf",
            submitted_at=submitted_at,
        )


def test_pdf_accepts_timezone_aware_timestamp(
    reconciliation,
    tmp_path,
):
    output = tmp_path / "report.pdf"

    submitted_at = datetime(
        2026, 11, 18, 16, 30,
        tzinfo=timezone.utc,
    )

    generate_reconciliation_pdf(
        reconciliation,
        output,
        submitted_at=submitted_at,
    )

    assert output.is_file()

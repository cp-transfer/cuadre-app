from collections.abc import Mapping
import re

from cuadre.models import (
    ALL_FIELDS,
    INFORMATIONAL_FIELDS,
    CashVerification,
    ReconciliationAmounts,
)

_INTEGER_PATTERN = re.compile(r"^[0-9]+$")
_GROUPED_INTEGER_PATTERN = re.compile(
    r"^[0-9]{1,3}([.,])[0-9]{3}(?:\1[0-9]{3})*$"
)


def _parse_nonnegative_integer(value: object, field_name: str) -> int:
    if value is None:
        return 0

    if isinstance(value, bool):
        raise ValueError(
            f"{field_name} must be a valid nonnegative integer."
        )

    if isinstance(value, int):
        if value < 0:
            raise ValueError(f"{field_name} cannot be negative.")
        return value

    if not isinstance(value, str):
        raise ValueError(
            f"{field_name} must be a valid nonnegative integer."
        )

    normalized = value.strip()

    if not normalized:
        return 0

    if _INTEGER_PATTERN.fullmatch(normalized):
        return int(normalized)

    grouped_match = _GROUPED_INTEGER_PATTERN.fullmatch(normalized)
    if grouped_match:
        return int(normalized.replace(grouped_match.group(1), ''))

    raise ValueError(f"{field_name} must be a valid nonnegative integer.")


def parse_money_input(value: object) -> tuple[int, str | None]:
    """
    Parse a monetary amount expressed in whole COP.

    Addition expressions are supported and returned separately so the
    original expression can be preserved as an explanatory note.
    """
    if not isinstance(value, str) or "+" not in value:
        return _parse_nonnegative_integer(value, "Monetary amount"), None

    expression = value.strip()
    terms = expression.split("+")

    if not expression or any(not term.strip() for term in terms):
        raise ValueError(
            "Monetary amount must be a valid nonnegative integer."
        )

    total = sum(
        _parse_nonnegative_integer(term, "Monetary amount")
        for term in terms
    )

    return total, expression


def parse_money(value: object) -> int:
    """Parse a monetary amount expressed in whole COP."""
    amount, _expression = parse_money_input(value)
    return amount


def parse_quantity(value: object, field_name: str = "Quantity") -> int:
    """Parse a nonnegative whole-number quantity."""
    return _parse_nonnegative_integer(value, field_name)

def build_reconciliation_amounts(
    raw_values: Mapping[str, object],
    field_notes: Mapping[str, str] | None = None,
    coupons_sold_other_method_details: str = "",
) -> ReconciliationAmounts:
    """
    Build validated reconciliation amounts from raw input values.

    Every expected field must be present.
    Blank values are normalized to zero by the existing parsers.
    """

    if not isinstance(raw_values, Mapping):
        raise TypeError("Raw values must be a mapping.")

    missing_fields = set(ALL_FIELDS) - set(raw_values)
    if missing_fields:
        names = ", ".join(sorted(missing_fields))
        raise ValueError(f"Missing reconciliation fields: {names}")

    unknown_fields = set(raw_values) - set(ALL_FIELDS)
    if unknown_fields:
        names = ", ".join(sorted(map(str, unknown_fields)))
        raise ValueError(f"Unknown reconciliation fields: {names}")

    parsed_values = {}
    parsed_notes = {} if field_notes is None else dict(field_notes)

    for name in ALL_FIELDS:
        if name in INFORMATIONAL_FIELDS:
            parsed_values[name] = parse_quantity(
                raw_values[name],
                field_name=name,
            )
        else:
            amount, expression = parse_money_input(raw_values[name])
            parsed_values[name] = amount

            if expression is not None:
                expression_note = f"Suma ingresada: {expression}"
                existing_note = parsed_notes.get(name, "")

                parsed_notes[name] = "\n".join(
                    note
                    for note in (existing_note, expression_note)
                    if note
                )

    return ReconciliationAmounts(
        **parsed_values,
        coupons_sold_other_method_details=coupons_sold_other_method_details,
        field_notes=parsed_notes,
    )

def validate_cash_verification(
    expected_cash: int,
    matches_expected: bool,
    discrepancy_note: str = "",
) -> CashVerification:
    """
    Validate employee cash confirmation against calculated expected cash.

    A mismatch always requires a note.
    Negative expected cash cannot be confirmed as a match.
    """

    if isinstance(expected_cash, bool) or not isinstance(expected_cash, int):
        raise TypeError("Expected cash must be an integer.")

    if not isinstance(matches_expected, bool):
        raise TypeError("Cash confirmation must be True or False.")

    if not isinstance(discrepancy_note, str):
        raise TypeError("Discrepancy note must be text.")

    note = discrepancy_note.strip()

    if expected_cash < 0 and matches_expected:
        raise ValueError(
            "Negative expected cash cannot be confirmed as a match."
        )

    if not matches_expected and not note:
        raise ValueError(
            "A discrepancy note is required when cash does not match."
        )

    if expected_cash < 0 and not note:
        raise ValueError(
            "A note is required when expected cash is negative."
        )

    return CashVerification(
        matches_expected=matches_expected,
        discrepancy_note=note,
    )

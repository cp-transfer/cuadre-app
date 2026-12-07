
import pytest
from PySide6.QtWidgets import QApplication

from cuadre.gui.question_flow import QuestionFlow
from cuadre.gui.questions import QUESTION_DEFINITIONS
import cuadre.gui.question_flow as question_flow_module


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def advance_to_question(flow, field_name):
    target_index = next(
        index
        for index, question in enumerate(QUESTION_DEFINITIONS)
        if question.field_name == field_name
    )

    while flow._question_index < target_index:
        flow.answer_input.setText("")
        flow._accept_answer()


def test_invalid_answer_does_not_advance(qapp):
    flow = QuestionFlow()

    flow.answer_input.setText("abc")
    flow._accept_answer()

    assert flow._question_index == 0
    assert "número entero válido" in flow.feedback_label.text()


def test_valid_answer_advances_to_next_question(qapp):
    flow = QuestionFlow()

    flow.answer_input.setText("125000")
    flow._accept_answer()

    assert flow.values["net_sales"] == 125000
    assert flow._question_index == 1
    assert flow.question_label.text() == "Bonos vendidos en efectivo"


def test_other_method_details_are_mandatory(qapp):
    flow = QuestionFlow()

    flow.answer_input.setText("100000")
    flow._accept_answer()
    flow.answer_input.setText("0")
    flow._accept_answer()

    flow.answer_input.setText("25000")
    flow._accept_answer()

    assert flow._showing_other_method_details
    assert flow.question_label.text() == "¿Qué medios de pago se utilizaron?"

    flow.answer_input.setText("")
    flow._accept_answer()

    assert flow._showing_other_method_details

    flow.answer_input.setText("Transferencia")
    flow._accept_answer()

    assert flow.other_method_details == "Transferencia"
    assert not flow._showing_other_method_details
    assert flow.question_label.text() == "Bonos redimidos"


def test_completion_emits_all_collected_data(qapp):
    flow = QuestionFlow()
    received = []

    flow.completed.connect(
        lambda values, notes, details: received.append(
            (values, notes, details)
        )
    )

    while not flow._completed:
        flow.answer_input.setText("")
        flow._accept_answer()

    assert len(received) == 1

    values, notes, details = received[0]

    assert len(values) == len(QUESTION_DEFINITIONS)
    assert all(
        int(value) == 0
        for value in values.values()
    )
    assert int(values["bags"]) == 0
    assert int(values["bags_value"]) == 0
    assert notes == {}
    assert details == ""


def test_addition_expression_is_parsed_and_preserved_as_note(qapp):
    flow = QuestionFlow()

    flow.answer_input.setText("100+200+300")
    flow._accept_answer()

    assert flow.values["net_sales"] == 600
    assert flow.field_notes["net_sales"] == (
        "Suma ingresada: 100+200+300"
    )


def test_addition_expression_preserves_existing_note(qapp):
    flow = QuestionFlow()
    flow.field_notes["net_sales"] = "Venta revisada"

    flow.answer_input.setText("100+200")
    flow._accept_answer()

    assert flow.values["net_sales"] == 300
    assert flow.field_notes["net_sales"] == (
        "Venta revisada\nSuma ingresada: 100+200"
    )


def test_invalid_addition_expression_does_not_advance(qapp):
    flow = QuestionFlow()

    flow.answer_input.setText("100++200")
    flow._accept_answer()

    assert "net_sales" not in flow.values
    assert flow._question_index == 0
    assert "número entero válido" in flow.feedback_label.text()


def test_bags_value_question_is_skipped_when_quantity_is_zero(qapp):
    flow = QuestionFlow()
    advance_to_question(flow, "bags")

    flow.answer_input.setText("0")
    flow._accept_answer()

    assert int(flow.values["bags"]) == 0
    assert int(flow.values["bags_value"]) == 0

    garments_index = next(
        index
        for index, question in enumerate(QUESTION_DEFINITIONS)
        if question.field_name == "garments"
    )

    assert flow._question_index == garments_index
    assert flow.question_label.text() == "Prendas"


def test_bags_value_is_requested_when_quantity_is_positive(qapp):
    flow = QuestionFlow()
    advance_to_question(flow, "bags")

    flow.answer_input.setText("1")
    flow._accept_answer()

    bags_value_index = next(
        index
        for index, question in enumerate(QUESTION_DEFINITIONS)
        if question.field_name == "bags_value"
    )

    assert flow._question_index == bags_value_index
    assert flow.question_label.text() == "Valor total de bolsas"

    flow.answer_input.setText("500+200")
    flow._accept_answer()

    assert flow.values["bags"] == 1
    assert flow.values["bags_value"] == 700
    assert flow.field_notes["bags_value"] == (
        "Suma ingresada: 500+200"
    )

    expected_next = QUESTION_DEFINITIONS[flow._question_index].label
    assert flow.question_label.text() == expected_next

def test_question_description_is_displayed(qapp):
    flow = QuestionFlow()

    assert flow.description_label.text() == (
        flow.field_descriptions["net_sales"]
    )

    assert not flow.description_label.isHidden()


def test_description_changes_with_question(qapp):
    flow = QuestionFlow()

    flow.answer_input.setText("100000")
    flow._accept_answer()

    assert flow.question_label.text() == (
        "Bonos vendidos en efectivo"
    )

    assert flow.description_label.text() == (
        flow.field_descriptions["coupons_sold_cash"]
    )


def test_missing_descriptions_do_not_break_question_flow(
    qapp,
    monkeypatch,
):
    monkeypatch.setattr(
        question_flow_module,
        "load_field_descriptions",
        lambda: {},
    )

    flow = QuestionFlow()

    assert flow.question_label.text() == "Ventas netas"
    assert flow.description_label.text() == ""
    assert flow.description_label.isHidden()

    flow.answer_input.setText("100000")
    flow._accept_answer()

    assert flow.question_label.text() == (
        "Bonos vendidos en efectivo"
    )

def test_back_restores_previous_answer_and_current_draft(qapp):
    flow = QuestionFlow()

    flow.answer_input.setText("100+200")
    flow._accept_answer()

    assert flow._question_index == 1

    flow.answer_input.setText("450")

    assert flow.go_back() is True

    assert flow._question_index == 0
    assert flow.answer_input.text() == "100+200"

    flow._accept_answer()

    assert flow._question_index == 1
    assert flow.answer_input.text() == "450"


def test_back_is_unavailable_on_first_question(qapp):
    flow = QuestionFlow()

    assert flow.can_go_back is False
    assert flow.go_back() is False


def test_reopen_last_question_preserves_collected_values(qapp):
    flow = QuestionFlow()

    while not flow._completed:
        flow.answer_input.setText("")
        flow._accept_answer()

    original_values = flow.values.copy()

    flow.reopen_last_question()

    assert flow._completed is False
    assert flow.values == original_values
    assert flow._question_index == len(QUESTION_DEFINITIONS) - 1
    assert flow.question_label.text() == (
        QUESTION_DEFINITIONS[-1].label
    )

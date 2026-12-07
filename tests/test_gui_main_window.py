
import pytest

from PySide6.QtWidgets import QApplication, QMessageBox

from cuadre.gui.main_window import MainWindow
from cuadre.gui.questions import QUESTION_DEFINITIONS
from cuadre.models import CashVerification


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    return app


def make_values():
    return {
        question.field_name: 0
        for question in QUESTION_DEFINITIONS
    }


def test_back_from_cash_verification_preserves_question_data(
    qapp,
    monkeypatch,
):
    window = MainWindow("05", "LLUVIA")
    values = make_values()

    window.question_flow.values = values.copy()
    window.question_flow._completed = True
    window.question_flow._question_index = len(QUESTION_DEFINITIONS)

    window._on_questions_completed(values, {}, "")

    assert window.current_screen == "cash_verification"

    window._go_back()

    assert window.current_screen == "questions"
    assert window.question_flow._completed is False
    assert window.question_flow.values == values
    assert (
        window.question_flow._question_index
        == len(QUESTION_DEFINITIONS) - 1
    )

    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args: QMessageBox.StandardButton.Yes,
    )

    window.close()


def test_back_from_preview_returns_to_cash_verification(
    qapp,
    monkeypatch,
):
    window = MainWindow("05", "LLUVIA")

    window._on_questions_completed(make_values(), {}, "")

    window._on_cash_verification_completed(
        CashVerification(matches_expected=True)
    )

    assert window.current_screen == "preview"

    window._go_back()

    assert window.current_screen == "cash_verification"
    assert window.cash_verification_widget is not None

    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args: QMessageBox.StandardButton.Yes,
    )

    window.close()


def test_close_is_cancelled_when_work_is_unsaved(qapp, monkeypatch):
    window = MainWindow("05", "LLUVIA")
    window.question_flow.values["net_sales"] = 100000

    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args: QMessageBox.StandardButton.No,
    )

    assert window.close() is False


def test_close_is_confirmed_when_user_accepts(qapp, monkeypatch):
    window = MainWindow("05", "LLUVIA")
    window.question_flow.values["net_sales"] = 100000

    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args: QMessageBox.StandardButton.Yes,
    )

    assert window.close() is True


def test_close_without_work_does_not_request_confirmation(
    qapp,
    monkeypatch,
):
    window = MainWindow("05", "LLUVIA")

    def unexpected_dialog(*args):
        pytest.fail("No confirmation should be requested.")

    monkeypatch.setattr(
        QMessageBox,
        "question",
        unexpected_dialog,
    )

    assert window.close() is True

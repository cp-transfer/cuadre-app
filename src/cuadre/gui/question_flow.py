
"""Single-question reconciliation data entry widget."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from cuadre.gui.questions import QUESTION_DEFINITIONS
from cuadre.gui.descriptions import load_field_descriptions
from cuadre.validation import parse_money_input, parse_quantity


class QuestionFlow(QWidget):
    """Collect reconciliation values one question at a time."""

    completed = Signal(object, object, str)
    navigation_state_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.values: dict[str, int] = {}
        self.field_notes: dict[str, str] = {}
        self.other_method_details = ""
        self._draft_answers: dict[str, str] = {}

        self.field_descriptions = load_field_descriptions()

        self._question_index = 0
        self._showing_other_method_details = False
        self._completed = False

        self._build_ui()
        self._show_current_step()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(18)

        self.instruction_label = QLabel(
            "Ingrese el valor. Deje vacío cuando no haya movimiento."
        )
        self.instruction_label.setObjectName("questionInstruction")
        self.instruction_label.setWordWrap(True)
        layout.addWidget(self.instruction_label)

        self.question_label = QLabel()
        self.question_label.setObjectName("questionLabel")
        self.question_label.setWordWrap(True)
        layout.addWidget(self.question_label)

        self.description_label = QLabel()
        self.description_label.setObjectName("questionDescription")
        self.description_label.setWordWrap(True)
        self.description_label.hide()
        layout.addWidget(self.description_label)

        self.answer_input = QLineEdit()
        self.answer_input.setObjectName("answerInput")
        self.answer_input.setPlaceholderText("Ingrese el valor")
        self.answer_input.returnPressed.connect(self._accept_answer)
        layout.addWidget(self.answer_input)

        self.note_button = QPushButton("Agregar nota")
        self.note_button.setObjectName("noteButton")
        self.note_button.clicked.connect(self._edit_note)
        layout.addWidget(self.note_button, 0)

        self.feedback_label = QLabel()
        self.feedback_label.setObjectName("questionFeedback")
        self.feedback_label.setWordWrap(True)
        layout.addWidget(self.feedback_label)

        layout.addStretch(1)

    def _set_description(self, field_name: str) -> None:
        """Display the description associated with a field."""
        description = self.field_descriptions.get(
            field_name,
            "",
        )

        self.description_label.setText(description)
        self.description_label.setVisible(bool(description))

    def _show_current_step(self) -> None:
        self.feedback_label.clear()
        self.answer_input.clear()
        self.description_label.clear()
        self.description_label.hide()

        if self._showing_other_method_details:
            self.instruction_label.setText(
                "Indique los medios de pago utilizados. Este dato es obligatorio."
            )
            self.question_label.setText(
                "¿Qué medios de pago se utilizaron?"
            )
            self._set_description(
                "coupons_sold_other_method_details"
            )
            self.answer_input.setPlaceholderText("Describa los medios de pago")
            self.note_button.hide()

        elif self._question_index < len(QUESTION_DEFINITIONS):
            question = QUESTION_DEFINITIONS[self._question_index]

            self.instruction_label.setText(
                "Ingrese el valor. Deje vacío cuando no haya movimiento."
            )
            self.question_label.setText(question.label)
            self._set_description(question.field_name)

            if question.value_type == "quantity":
                self.answer_input.setPlaceholderText(
                    "Ingrese un valor entero"
                )
            else:
                self.answer_input.setPlaceholderText(
                    "Ingrese un valor"
                )

            self.note_button.show()
            self._update_note_button(question.field_name)

        else:
            self._finish()

        if self._showing_other_method_details:
            self.answer_input.setText(
                self._draft_answers.get(
                    "coupons_sold_other_method_details",
                    self.other_method_details,
                )
            )

        elif self._question_index < len(QUESTION_DEFINITIONS):
            question = QUESTION_DEFINITIONS[self._question_index]

            default_value = (
                str(self.values[question.field_name])
                if question.field_name in self.values
                else ""
            )

            self.answer_input.setText(
                self._draft_answers.get(
                    question.field_name,
                    default_value,
                )
            )
        self.navigation_state_changed.emit()
        self.answer_input.setFocus()

    def _accept_answer(self) -> None:
        if self._completed:
            return

        if self._showing_other_method_details:
            details = self.answer_input.text().strip()

            if not details:
                self.feedback_label.setText(
                    "Debe indicar los medios de pago utilizados."
                )
                self.answer_input.setFocus()
                return

            self.other_method_details = details
            self._draft_answers[
                "coupons_sold_other_method_details"
            ] = details
            self._showing_other_method_details = False
            self._question_index += 1
            self._show_current_step()
            return

        if self._question_index >= len(QUESTION_DEFINITIONS):
            return

        question = QUESTION_DEFINITIONS[self._question_index]
        raw_value = self.answer_input.text()

        try:
            expression = None

            if question.value_type == "quantity":
                value = parse_quantity(
                    raw_value,
                    field_name=question.label,
                )
            else:
                value, expression = parse_money_input(raw_value)

        except (TypeError, ValueError):
            self.feedback_label.setText(
                "Ingrese un número entero válido y no negativo."
            )
            self.answer_input.setFocus()
            self.answer_input.selectAll()
            return

        self.values[question.field_name] = value
        self._draft_answers[question.field_name] = raw_value.strip()

        existing_note = self.field_notes.get(
            question.field_name,
            "",
        )

        preserved_lines = [
            line
            for line in existing_note.splitlines()
            if not line.startswith("Suma ingresada:")
        ]

        if expression is not None:
            preserved_lines.append(
                f"Suma ingresada: {expression}"
            )

        if preserved_lines:
            self.field_notes[question.field_name] = "\n".join(
                preserved_lines
            )
        else:
            self.field_notes.pop(question.field_name, None)

        self._update_note_button(question.field_name)

        # A positive garments-exchange quantity requires a saved note.
        if (
            question.field_name == "garments_exchange"
            and value > 0
            and not self.field_notes.get(
                "garments_exchange",
                "",
            ).strip()
        ):
            if not self._edit_note():
                return

        if (
            question.field_name == "coupons_sold_other_method"
            and value > 0
        ):
            self._showing_other_method_details = True

        elif question.field_name == "bags" and value == 0:
            # Skip the bags-value question when no bags were sold.
            self.values["bags_value"] = "0"
            self._question_index += 2

        else:
            self._question_index += 1

        self._show_current_step()

    def _edit_note(self) -> bool:
        if (
            self._completed
            or self._showing_other_method_details
            or self._question_index >= len(QUESTION_DEFINITIONS)
        ):
            return False

        question = QUESTION_DEFINITIONS[self._question_index]

        dialog = QDialog(self)
        dialog.setWindowTitle(f"Nota: {question.label}")
        dialog.setModal(True)

        layout = QVBoxLayout(dialog)

        if question.field_name == "garments_exchange":
            instruction = QLabel(
                "Explique quién recibe las prendas y el motivo del canje."
            )
        else:
            instruction = QLabel(
                "Agregue una explicación si lo considera necesario."
            )

        instruction.setWordWrap(True)
        layout.addWidget(instruction)

        editor = QTextEdit()
        editor.setPlainText(
            self.field_notes.get(question.field_name, "")
        )
        editor.setMinimumHeight(120)

        if question.field_name == "garments_exchange":
            editor.setPlaceholderText(
                "¿Quién recibe? ¿Cuántas recibe? ¿Motivo?"
            )

        layout.addWidget(editor)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            self.answer_input.setFocus()
            return False

        note = editor.toPlainText().strip()

        if (
            question.field_name == "garments_exchange"
            and not note
        ):
            self.feedback_label.setText(
                "La nota de prendas por canje es obligatoria."
            )
            self.answer_input.setFocus()
            return False

        if note:
            self.field_notes[question.field_name] = note
        else:
            self.field_notes.pop(question.field_name, None)

        self._update_note_button(question.field_name)
        self.answer_input.setFocus()
        return True

    def _update_note_button(self, field_name: str) -> None:
        if self.field_notes.get(field_name):
            self.note_button.setText("Editar nota")
        else:
            self.note_button.setText("Agregar nota")

    @property
    def can_go_back(self) -> bool:
        """Whether the user can return to an earlier question."""
        return (
            self._showing_other_method_details
            or self._question_index > 0
        )


    def go_back(self) -> bool:
        """Return to the previous question without losing entered data."""
        if self._completed:
            return False

        if self._showing_other_method_details:
            self._draft_answers[
                "coupons_sold_other_method_details"
            ] = self.answer_input.text()

            self._showing_other_method_details = False
            self._show_current_step()
            return True

        if self._question_index <= 0:
            return False

        current_question = QUESTION_DEFINITIONS[
            self._question_index
        ]

        self._draft_answers[current_question.field_name] = (
            self.answer_input.text()
        )

        self._question_index -= 1
        self._show_current_step()

        return True


    def reopen_last_question(self) -> None:
        """Reopen the last question after returning from cash verification."""
        if not self._completed:
            return

        self._completed = False
        self._question_index = len(QUESTION_DEFINITIONS) - 1

        self.answer_input.show()
        self.note_button.show()

        self._show_current_step()

    def _finish(self) -> None:
        if self._completed:
            return

        self._completed = True
        self.instruction_label.setText("Captura de datos completada.")
        self.question_label.setText("Datos registrados correctamente.")
        self.answer_input.hide()
        self.note_button.hide()
        self.feedback_label.clear()
        self.description_label.clear()
        self.description_label.hide()

        self.completed.emit(
            self.values.copy(),
            self.field_notes.copy(),
            self.other_method_details,
        )

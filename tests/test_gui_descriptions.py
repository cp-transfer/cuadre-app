
import pytest

import cuadre.gui.descriptions as descriptions
from cuadre.gui.descriptions import load_field_descriptions
from cuadre.gui.questions import QUESTION_DEFINITIONS


def test_all_question_fields_have_descriptions():
    loaded = load_field_descriptions()

    expected_fields = {
        question.field_name
        for question in QUESTION_DEFINITIONS
    }

    assert expected_fields.issubset(loaded.keys())

    assert "coupons_sold_other_method_details" in loaded


def test_descriptions_are_not_empty():
    loaded = load_field_descriptions()

    assert loaded

    assert all(
        isinstance(value, str) and value.strip()
        for value in loaded.values()
    )


def test_missing_description_file_is_handled(monkeypatch):
    class MissingResource:
        def joinpath(self, *parts):
            return self

        def read_text(self, encoding="utf-8"):
            raise FileNotFoundError("Missing descriptions.ini")

    monkeypatch.setattr(
        descriptions,
        "files",
        lambda package: MissingResource(),
    )

    assert load_field_descriptions() == {}


def test_missing_fields_section_is_handled(monkeypatch):
    class InvalidSectionResource:
        def joinpath(self, *parts):
            return self

        def read_text(self, encoding="utf-8"):
            return "[other]\nexample = text\n"

    monkeypatch.setattr(
        descriptions,
        "files",
        lambda package: InvalidSectionResource(),
    )

    assert load_field_descriptions() == {}


def test_missing_individual_description_is_allowed():
    loaded = load_field_descriptions()

    assert loaded.get("nonexistent_field", "") == ""

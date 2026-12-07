
"""Load GUI field descriptions from packaged resources."""

from configparser import ConfigParser, Error as ConfigError
from importlib.resources import files


def load_field_descriptions() -> dict[str, str]:
    """Load field descriptions from the packaged INI resource."""
    try:
        resource = (
            files("cuadre")
            .joinpath("assets")
            .joinpath("descriptions.ini")
        )

        content = resource.read_text(encoding="utf-8")

    except (OSError, ModuleNotFoundError, UnicodeError):
        return {}

    parser = ConfigParser(interpolation=None)

    try:
        parser.read_string(content)
    except ConfigError:
        return {}

    if not parser.has_section("fields"):
        return {}

    return {
        key: value.strip()
        for key, value in parser.items("fields")
        if value.strip()
    }

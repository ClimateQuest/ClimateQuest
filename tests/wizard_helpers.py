"""Building POST data for the multi-language content wizard (core/content_wizard.py) in tests."""


def wizard_data(translations: dict[str, dict[str, str]], **details) -> dict:
    """POST data: the chosen languages with their ``{field: value}`` texts plus the details fields."""
    data = {"languages": list(translations)}
    for code, fields in translations.items():
        data.update({f"{code}-{name}": value for name, value in fields.items()})
    data.update({name: value for name, value in details.items() if value is not None})
    return data


def wizard_messages(response) -> list[str]:
    """The error messages (without step and field prefix) of a re-rendered wizard."""
    return [error.message.split(": ", 1)[-1] for error in response.context["wizard"].errors]

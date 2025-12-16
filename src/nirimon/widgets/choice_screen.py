"""Reusable modal for choosing from a list of options."""

# stdlib
from dataclasses import dataclass
from typing import Generic, TypeVar

# third-party
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Label, OptionList

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Choice(Generic[T]):
    label: str
    value: T


class ChoiceScreen(ModalScreen[T | None]):
    BINDINGS = [
        ("escape", "cancel", "Cancel"),
        ("q", "cancel", "Cancel"),
    ]

    def __init__(self, *, title: str, choices: list[Choice[T]]) -> None:
        super().__init__()
        self._title = title
        self._choices = choices

    def compose(self) -> ComposeResult:
        with Vertical(id="choice-screen"):
            yield Label(self._title, id="choice-title")
            yield OptionList(*[c.label for c in self._choices], id="choice-options")

    def action_cancel(self) -> None:
        self.dismiss(None)

    def on_option_list_option_selected(self, message: OptionList.OptionSelected) -> None:
        if 0 <= message.option_index < len(self._choices):
            self.dismiss(self._choices[message.option_index].value)
        else:
            self.dismiss(None)


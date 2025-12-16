"""Help screen for NiriMon."""

# third-party
from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Markdown

_HELP = """\
# NiriMon Help

## Keyboard

- `↑↓←→` move selected output
- `Shift+↑↓←→` move ×10 step
- `Tab` / `Shift+Tab` select next/prev output
- `Enter` / `Space` toggle output on/off
- `G` cycle grid size
- `L` cycle snap mode
- `R` scale picker
- `F` mode picker
- `V` toggle VRR
- `A` apply to niri via IPC (temporary)
- `S` save to niri config and reload
- `Z` revert pending changes
- `?` show this help
- `Q` quit

## Mouse

- Left click: select
- Drag: move
- Right click: toggle output on/off
- Scroll wheel: adjust scale
"""


class HelpScreen(ModalScreen[None]):
    BINDINGS = [
        ("escape", "close", "Close"),
        ("q", "close", "Close"),
    ]

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            yield Markdown(_HELP)

    def action_close(self) -> None:
        self.dismiss(None)


"""Textual application for configuring niri outputs."""

# stdlib
import logging
from pathlib import Path

# third-party
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.widgets import Footer, Header, Static

# local
from . import config as nirimon_config
from . import ipc
from . import models
from . import state as layout_state
from .widgets import choice_screen, help_screen, monitor_map

logger = logging.getLogger(__name__)


def load_initial_state(*, client: ipc.NiriIpcClient | None, demo: bool) -> layout_state.LayoutState:
    if demo:
        outputs = _demo_outputs()
    else:
        if client is None:
            raise RuntimeError("client is required when demo=False")
        outputs = list(client.get_outputs().values())

    outputs.sort(key=lambda o: o.name)
    state = layout_state.LayoutState(
        outputs=[layout_state.OutputState.from_output(o) for o in outputs]
    )
    _place_disabled_outputs(state)
    state.clamp_selection()
    return state


def export_niri_kdl(state: layout_state.LayoutState) -> str:
    return layout_state.export_niri_kdl(state)


def _place_disabled_outputs(state: layout_state.LayoutState) -> None:
    enabled = [o for o in state.outputs if o.enabled and o.logical_width > 0 and o.logical_height > 0]
    disabled = [
        o for o in state.outputs if not o.enabled and o.logical_width > 0 and o.logical_height > 0
    ]
    if not disabled:
        return

    gap = 100
    if enabled:
        base_x = max(o.x + o.logical_width for o in enabled) + gap
        base_y = min(o.y for o in enabled)
    else:
        base_x = 0
        base_y = 0

    cursor_x = base_x
    for output in disabled:
        output.x = cursor_x
        output.y = base_y
        cursor_x += output.logical_width + gap


def _demo_outputs() -> list[models.Output]:
    modes_1080p = (
        models.Mode(width=1920, height=1080, refresh_rate_mhz=60000, is_preferred=True),
        models.Mode(width=1920, height=1080, refresh_rate_mhz=120030, is_preferred=False),
    )
    modes_1440p = (
        models.Mode(width=2560, height=1440, refresh_rate_mhz=60000, is_preferred=True),
        models.Mode(width=2560, height=1440, refresh_rate_mhz=144000, is_preferred=False),
    )

    return [
        models.Output(
            name="eDP-1",
            make="Demo",
            model="Laptop",
            serial=None,
            physical_size_mm=(310, 170),
            modes=modes_1080p,
            current_mode_index=0,
            is_custom_mode=False,
            vrr_supported=False,
            vrr_enabled=False,
            logical=models.LogicalOutput(
                x=0,
                y=0,
                width=1920,
                height=1080,
                scale=1.0,
                transform="Normal",
            ),
        ),
        models.Output(
            name="HDMI-A-1",
            make="Demo",
            model="External",
            serial=None,
            physical_size_mm=(600, 340),
            modes=modes_1440p,
            current_mode_index=1,
            is_custom_mode=False,
            vrr_supported=True,
            vrr_enabled=True,
            logical=models.LogicalOutput(
                x=1920,
                y=0,
                width=int(round(2560 / 1.25)),
                height=int(round(1440 / 1.25)),
                scale=1.25,
                transform="Normal",
            ),
        ),
    ]


class DetailsPanel(Static):
    def __init__(self, state: layout_state.LayoutState, *, id: str | None = None) -> None:
        super().__init__("", id=id)
        self._state = state

    def refresh_content(self) -> None:
        self.update(_render_details(self._state))


def _render_details(state: layout_state.LayoutState) -> str:
    selected = state.selected_output()
    if selected is None:
        return "No outputs."

    lines: list[str] = []
    lines.append(f"[b]{selected.name}[/b]")
    if selected.make or selected.model:
        lines.append(f"{selected.make} {selected.model}".strip())
    if selected.serial:
        lines.append(f"Serial: {selected.serial}")

    lines.append(f"Enabled: {'yes' if selected.enabled else 'no'}")

    mode = selected.preview_mode()
    if mode is not None:
        lines.append(f"Mode: {mode.width}x{mode.height} @ {mode.refresh_hz:.3f} Hz")
    lines.append(f"Scale: {selected.scale:g}")
    lines.append(f"Transform: {selected.transform}")
    lines.append(f"Pos: x={selected.x} y={selected.y}")
    lines.append(f"Size: {selected.logical_width}x{selected.logical_height} (logical)")
    lines.append(f"VRR: {'on' if selected.vrr_enabled else 'off'}")
    lines.append("")
    lines.append(f"[dim]Grid {state.grid_size}px | Snap {state.snap_mode.value} | Dirty {'yes' if selected.is_dirty else 'no'}[/dim]")
    return "\n".join(lines)


class NiriMonApp(App[None]):
    CSS = """
    #body {
        height: 1fr;
    }
    #map {
        width: 2fr;
        height: 1fr;
    }
    #details {
        width: 40;
        padding: 1 2;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("tab", "next_output", "Next"),
        Binding("shift+tab", "prev_output", "Prev"),
        Binding("enter", "toggle_output", "On/Off"),
        Binding("space", "toggle_output", "On/Off"),
        Binding("g", "cycle_grid", "Grid"),
        Binding("l", "cycle_snap", "Snap"),
        Binding("up", "move_up", "Up"),
        Binding("down", "move_down", "Down"),
        Binding("left", "move_left", "Left"),
        Binding("right", "move_right", "Right"),
        Binding("shift+up", "move_up_fast", "Up+"),
        Binding("shift+down", "move_down_fast", "Down+"),
        Binding("shift+left", "move_left_fast", "Left+"),
        Binding("shift+right", "move_right_fast", "Right+"),
        Binding("r", "set_scale", "Scale"),
        Binding("f", "set_mode", "Mode"),
        Binding("v", "toggle_vrr", "VRR"),
        Binding("a", "apply", "Apply"),
        Binding("s", "save", "Save"),
        Binding("z", "revert", "Undo"),
        Binding("?", "help", "Help"),
    ]

    def __init__(
        self,
        *,
        state: layout_state.LayoutState,
        client: ipc.NiriIpcClient | None,
        config_path: Path | None,
        live_apply: bool,
    ) -> None:
        super().__init__()
        self._state = state
        self._client = client
        self._config_path = config_path
        self._live_apply = live_apply

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="body"):
            yield monitor_map.MonitorMap(self._state, id="map")
            yield DetailsPanel(self._state, id="details")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one(DetailsPanel).refresh_content()

    def on_monitor_map_state_changed(self, message: monitor_map.MonitorMap.StateChanged) -> None:
        if message.kind == "toggle":
            self.action_toggle_output()
            return

        self._refresh_views()
        if not self._live_apply:
            return
        if message.kind == "drop":
            self._apply_selected_position()
        elif message.kind == "scale":
            self._apply_selected_scale()

    def action_next_output(self) -> None:
        self._state.select_next()
        self._refresh_views()

    def action_prev_output(self) -> None:
        self._state.select_prev()
        self._refresh_views()

    def action_cycle_grid(self) -> None:
        self._state.cycle_grid()
        self.notify(f"Grid size: {self._state.grid_size}px")
        self._refresh_views()

    def action_cycle_snap(self) -> None:
        self._state.cycle_snap_mode()
        self.notify(f"Snap: {self._state.snap_mode.value}")
        self._refresh_views()

    def action_move_up(self) -> None:
        self._move(dx=0, dy=-self._state.grid_size)

    def action_move_down(self) -> None:
        self._move(dx=0, dy=self._state.grid_size)

    def action_move_left(self) -> None:
        self._move(dx=-self._state.grid_size, dy=0)

    def action_move_right(self) -> None:
        self._move(dx=self._state.grid_size, dy=0)

    def action_move_up_fast(self) -> None:
        self._move(dx=0, dy=-self._state.grid_size * 10)

    def action_move_down_fast(self) -> None:
        self._move(dx=0, dy=self._state.grid_size * 10)

    def action_move_left_fast(self) -> None:
        self._move(dx=-self._state.grid_size * 10, dy=0)

    def action_move_right_fast(self) -> None:
        self._move(dx=self._state.grid_size * 10, dy=0)

    def _move(self, *, dx: int, dy: int) -> None:
        before = self._state.selected_output()
        if before is None:
            return
        x0, y0 = before.x, before.y

        self._state.move_selected(dx=dx, dy=dy)
        self._refresh_views()

        after = self._state.selected_output()
        if after is None:
            return
        if self._live_apply and self._client is not None and (after.x != x0 or after.y != y0):
            self._apply_selected_position()

    def action_set_scale(self) -> None:
        selected = self._state.selected_output()
        if selected is None or not selected.enabled:
            return
        scales = [1.0, 1.25, 1.5, 1.75, 2.0]
        choices = [choice_screen.Choice(label=f"{s:g}", value=s) for s in scales]
        self.push_screen(
            choice_screen.ChoiceScreen(title=f"Scale: {selected.name}", choices=choices),
            callback=self._on_scale_chosen,
        )

    def _on_scale_chosen(self, scale: float | None) -> None:
        if scale is None:
            return
        selected = self._state.selected_output()
        if selected is None or not selected.enabled:
            return
        selected.set_scale(scale)
        self._refresh_views()
        if self._live_apply:
            self._apply_selected_scale()

    def action_set_mode(self) -> None:
        selected = self._state.selected_output()
        if selected is None or not selected.enabled:
            return
        choices: list[choice_screen.Choice[int]] = []
        for i, mode in enumerate(selected.modes):
            preferred = " *" if mode.is_preferred else ""
            label = f"{mode.width}x{mode.height} @ {mode.refresh_hz:.3f} Hz{preferred}"
            choices.append(choice_screen.Choice(label=label, value=i))

        self.push_screen(
            choice_screen.ChoiceScreen(title=f"Mode: {selected.name}", choices=choices),
            callback=self._on_mode_chosen,
        )

    def _on_mode_chosen(self, index: int | None) -> None:
        if index is None:
            return
        selected = self._state.selected_output()
        if selected is None or not selected.enabled:
            return
        selected.set_mode_index(index)
        self._refresh_views()
        if self._live_apply:
            self._apply_selected_mode()

    def action_toggle_vrr(self) -> None:
        selected = self._state.selected_output()
        if selected is None or not selected.enabled:
            return
        if not selected.vrr_supported:
            self.notify("VRR not supported on this output.", severity="warning")
            return
        selected.toggle_vrr()
        self._refresh_views()
        if self._live_apply:
            self._apply_selected_vrr()

    def action_apply(self) -> None:
        if self._client is None:
            self.notify("No IPC client available (demo mode).", severity="warning")
            return

        dirty = [o for o in self._state.outputs if o.is_dirty]
        if not dirty:
            self.notify("No changes to apply.")
            return

        for output in dirty:
            try:
                self._apply_output(output)
            except ipc.NiriIpcError as exc:
                logger.warning("Failed to apply output %s: %s", output.name, exc)
                self.notify(f"Apply failed: {output.name}: {exc}", severity="error")
                return

        self.notify("Applied.")
        self._refresh_views()

    def action_save(self) -> None:
        config_path = nirimon_config.resolve_niri_config_path(self._config_path)
        try:
            backup_path = nirimon_config.write_managed_outputs(
                config_path, export_niri_kdl(self._state)
            )
        except nirimon_config.ConfigError as exc:
            self.notify(str(exc), severity="error")
            return

        if self._client is not None:
            try:
                self._client.load_config_file()
            except ipc.NiriIpcError as exc:
                self.notify(f"Config reload failed: {exc}", severity="error")
                return

        self._mark_clean()
        self.notify(f"Saved to {config_path} (backup: {backup_path})")
        self._refresh_views()

    def action_toggle_output(self) -> None:
        selected = self._state.selected_output()
        if selected is None:
            return
        if selected.enabled and sum(1 for o in self._state.outputs if o.enabled) <= 1:
            self.notify("Cannot disable the last active output.", severity="warning")
            return
        selected.toggle_enabled()
        self._refresh_views()
        if self._live_apply:
            self._apply_selected_enabled_state()

    def action_revert(self) -> None:
        for output in self._state.outputs:
            output.revert()
        self._state.clamp_selection()
        self._refresh_views()

    def action_help(self) -> None:
        self.push_screen(help_screen.HelpScreen())

    def _apply_output(self, output: layout_state.OutputState) -> None:
        if self._client is None:
            return
        if output.enabled != output.original_enabled:
            self._client.set_output_enabled(output=output.name, enabled=output.enabled)
            output.original_enabled = output.enabled
            if not output.enabled:
                output.original_x = output.x
                output.original_y = output.y
                output.original_scale = output.scale
                output.original_mode_index = output.current_mode_index
                output.original_vrr_enabled = output.vrr_enabled
                return
        if not output.enabled:
            return

        if output.current_mode_index != output.original_mode_index and output.current_mode is not None:
            mode = output.current_mode
            self._client.set_output_mode(
                output=output.name,
                width=mode.width,
                height=mode.height,
                refresh_hz=mode.refresh_hz,
            )
            output.original_mode_index = output.current_mode_index

        if output.scale != output.original_scale:
            self._client.set_output_scale(output=output.name, scale=output.scale)
            output.original_scale = output.scale

        if output.vrr_enabled != output.original_vrr_enabled:
            self._client.set_output_vrr(output=output.name, enabled=output.vrr_enabled)
            output.original_vrr_enabled = output.vrr_enabled

        if output.x != output.original_x or output.y != output.original_y:
            self._client.set_output_position(output=output.name, x=output.x, y=output.y)
            output.original_x = output.x
            output.original_y = output.y

    def _mark_clean(self) -> None:
        for output in self._state.outputs:
            output.original_enabled = output.enabled
            output.original_x = output.x
            output.original_y = output.y
            output.original_scale = output.scale
            output.original_mode_index = output.current_mode_index
            output.original_vrr_enabled = output.vrr_enabled

    def _apply_selected_enabled_state(self) -> None:
        selected = self._state.selected_output()
        if selected is None or self._client is None:
            return
        try:
            self._apply_output(selected)
            self.notify("Output state applied.")
            self._refresh_views()
        except ipc.NiriIpcError as exc:
            self.notify(f"Output apply failed: {exc}", severity="error")

    def _apply_selected_position(self) -> None:
        selected = self._state.selected_output()
        if selected is None or self._client is None or not selected.enabled:
            return
        try:
            self._client.set_output_position(output=selected.name, x=selected.x, y=selected.y)
            selected.original_x = selected.x
            selected.original_y = selected.y
            self.notify("Position applied.")
            self._refresh_views()
        except ipc.NiriIpcError as exc:
            self.notify(f"Position apply failed: {exc}", severity="error")

    def _apply_selected_scale(self) -> None:
        selected = self._state.selected_output()
        if selected is None or self._client is None or not selected.enabled:
            return
        try:
            self._client.set_output_scale(output=selected.name, scale=selected.scale)
            selected.original_scale = selected.scale
            self.notify("Scale applied.")
            self._refresh_views()
        except ipc.NiriIpcError as exc:
            self.notify(f"Scale apply failed: {exc}", severity="error")

    def _apply_selected_mode(self) -> None:
        selected = self._state.selected_output()
        if (
            selected is None
            or self._client is None
            or not selected.enabled
            or selected.current_mode is None
        ):
            return
        mode = selected.current_mode
        try:
            self._client.set_output_mode(
                output=selected.name,
                width=mode.width,
                height=mode.height,
                refresh_hz=mode.refresh_hz,
            )
            selected.original_mode_index = selected.current_mode_index
            self.notify("Mode applied.")
            self._refresh_views()
        except ipc.NiriIpcError as exc:
            self.notify(f"Mode apply failed: {exc}", severity="error")

    def _apply_selected_vrr(self) -> None:
        selected = self._state.selected_output()
        if selected is None or self._client is None or not selected.enabled:
            return
        try:
            self._client.set_output_vrr(output=selected.name, enabled=selected.vrr_enabled)
            selected.original_vrr_enabled = selected.vrr_enabled
            self.notify("VRR applied.")
            self._refresh_views()
        except ipc.NiriIpcError as exc:
            self.notify(f"VRR apply failed: {exc}", severity="error")

    def _refresh_views(self) -> None:
        self.query_one(monitor_map.MonitorMap).refresh()
        self.query_one(DetailsPanel).refresh_content()

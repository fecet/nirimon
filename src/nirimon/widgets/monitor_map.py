"""Monitor layout visualization widget."""

# stdlib
from dataclasses import dataclass

# third-party
from rich.console import Group
from rich.text import Text
from textual.events import MouseDown, MouseMove, MouseScrollDown, MouseScrollUp, MouseUp
from textual.message import Message
from textual.widget import Widget

# local
from .. import state as layout_state


@dataclass(frozen=True, slots=True)
class _HitBox:
    index: int
    x1: int
    y1: int
    x2: int
    y2: int

    def contains(self, x: int, y: int) -> bool:
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2


@dataclass(slots=True)
class _RenderInfo:
    hitboxes: list[_HitBox]
    min_x: int
    min_y: int
    scale: float
    pad: int

    def logical_from_cell_delta(self, dx: int, dy: int) -> tuple[int, int]:
        if self.scale <= 0:
            return 0, 0
        return int(round(dx / self.scale)), int(round(dy / self.scale))


class MonitorMap(Widget):
    """Draws enabled outputs as proportional boxes."""

    class StateChanged(Message):
        """Posted when selection or layout changes."""

        def __init__(self, sender: "MonitorMap", *, kind: str) -> None:
            super().__init__()
            self.sender = sender
            self.kind = kind

    def __init__(self, state: layout_state.LayoutState, *, id: str | None = None) -> None:
        super().__init__(id=id)
        self._state = state
        self._render_info: _RenderInfo | None = None
        self._dragging: dict[str, object] | None = None

    def render(self) -> Group | Text:
        width = self.size.width
        height = self.size.height
        if width <= 0 or height <= 0:
            return Text("")

        visible: list[tuple[int, layout_state.OutputState]] = [
            (i, o)
            for i, o in enumerate(self._state.outputs)
            if o.logical_width > 0 and o.logical_height > 0
        ]
        if not visible:
            self._render_info = None
            return Text("No outputs.", style="dim")

        min_x = min(o.x for _, o in visible)
        min_y = min(o.y for _, o in visible)
        max_x = max(o.x + o.logical_width for _, o in visible)
        max_y = max(o.y + o.logical_height for _, o in visible)

        total_w = max(1, max_x - min_x)
        total_h = max(1, max_y - min_y)

        pad = 1
        avail_w = max(1, width - pad * 2)
        avail_h = max(1, height - pad * 2)
        scale = min(avail_w / total_w, avail_h / total_h)
        if scale <= 0:
            scale = 1.0

        grid: list[list[str]] = [[" "] * width for _ in range(height)]
        hitboxes: list[_HitBox] = []

        for idx, output in visible:
            x1 = pad + int(round((output.x - min_x) * scale))
            y1 = pad + int(round((output.y - min_y) * scale))
            w = max(6, int(round(output.logical_width * scale)))
            h = max(4, int(round(output.logical_height * scale)))
            x2 = min(width - 1 - pad, x1 + w - 1)
            y2 = min(height - 1 - pad, y1 + h - 1)

            hitboxes.append(_HitBox(index=idx, x1=x1, y1=y1, x2=x2, y2=y2))
            is_selected = idx == self._state.selected
            _draw_box(grid, x1, y1, x2, y2, selected=is_selected, active=output.enabled)

            label = output.name
            if output.enabled:
                label = f"{label}  {output.scale:g}x"
            else:
                label = f"{label}  (off)"
            _draw_label(grid, x1, y1, x2, y2, label)

        self._render_info = _RenderInfo(
            hitboxes=hitboxes, min_x=min_x, min_y=min_y, scale=scale, pad=pad
        )

        lines = [Text("".join(row)) for row in grid]
        return Group(*lines)

    def on_mouse_down(self, event: MouseDown) -> None:
        info = self._render_info
        if info is None:
            return
        hit = next((h for h in info.hitboxes if h.contains(event.x, event.y)), None)
        if hit is None:
            return

        self._state.selected = hit.index
        output = self._state.outputs[hit.index]

        if event.button == 3:
            self.post_message(self.StateChanged(self, kind="toggle"))
            event.stop()
            return

        if event.button != 1:
            return

        self._dragging = {
            "index": hit.index,
            "start_x": event.x,
            "start_y": event.y,
            "orig_x": output.x,
            "orig_y": output.y,
        }
        self.post_message(self.StateChanged(self, kind="select"))
        event.stop()

    def on_mouse_move(self, event: MouseMove) -> None:
        if self._dragging is None:
            return
        info = self._render_info
        if info is None:
            return

        index = int(self._dragging["index"])
        start_x = int(self._dragging["start_x"])
        start_y = int(self._dragging["start_y"])
        orig_x = int(self._dragging["orig_x"])
        orig_y = int(self._dragging["orig_y"])

        dx_cells = event.x - start_x
        dy_cells = event.y - start_y
        dx, dy = info.logical_from_cell_delta(dx_cells, dy_cells)

        snapped_x = _snap_to_grid(orig_x + dx, self._state.grid_size)
        snapped_y = _snap_to_grid(orig_y + dy, self._state.grid_size)

        moving = self._state.outputs[index]
        if self._state.snap_mode is not layout_state.SnapMode.OFF:
            snapped_x, snapped_y = layout_state.snap_position(
                outputs=self._state.outputs,
                moving=moving,
                x=snapped_x,
                y=snapped_y,
                threshold=max(1, self._state.grid_size),
                mode=self._state.snap_mode,
            )
        moving.set_position(x=snapped_x, y=snapped_y)
        self.post_message(self.StateChanged(self, kind="drag"))
        self.refresh()
        event.stop()

    def on_mouse_up(self, event: MouseUp) -> None:
        if self._dragging is None:
            return
        if event.button == 1:
            self._dragging = None
            self.post_message(self.StateChanged(self, kind="drop"))
            event.stop()

    def on_mouse_scroll_up(self, event: MouseScrollUp) -> None:
        self._adjust_scale(delta=0.05, x=int(event.x), y=int(event.y))
        event.stop()

    def on_mouse_scroll_down(self, event: MouseScrollDown) -> None:
        self._adjust_scale(delta=-0.05, x=int(event.x), y=int(event.y))
        event.stop()

    def _adjust_scale(self, *, delta: float, x: int, y: int) -> None:
        info = self._render_info
        if info is not None:
            hit = next((h for h in info.hitboxes if h.contains(x, y)), None)
            if hit is not None:
                self._state.selected = hit.index

        selected = self._state.selected_output()
        if selected is None or not selected.enabled:
            return

        new_scale = max(0.5, min(3.0, selected.scale + delta))
        if new_scale == selected.scale:
            return
        selected.set_scale(new_scale)
        self.post_message(self.StateChanged(self, kind="scale"))
        self.refresh()


def _snap_to_grid(value: int, grid: int) -> int:
    if grid <= 1:
        return value
    return int(round(value / grid) * grid)


def _draw_box(
    grid: list[list[str]],
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    *,
    selected: bool,
    active: bool,
) -> None:
    if x2 <= x1 or y2 <= y1:
        return

    if selected:
        tl, tr, bl, br, h, v = "╔", "╗", "╚", "╝", "═", "║"
    elif not active:
        tl, tr, bl, br, h, v = "┌", "┐", "└", "┘", "┄", "┆"
    else:
        tl, tr, bl, br, h, v = "┌", "┐", "└", "┘", "─", "│"

    for x in range(x1 + 1, x2):
        _set_cell(grid, x, y1, h)
        _set_cell(grid, x, y2, h)
    for y in range(y1 + 1, y2):
        _set_cell(grid, x1, y, v)
        _set_cell(grid, x2, y, v)

    _set_cell(grid, x1, y1, tl)
    _set_cell(grid, x2, y1, tr)
    _set_cell(grid, x1, y2, bl)
    _set_cell(grid, x2, y2, br)


def _draw_label(grid: list[list[str]], x1: int, y1: int, x2: int, y2: int, label: str) -> None:
    inner_w = max(0, x2 - x1 - 1)
    if inner_w <= 0:
        return
    text = label[:inner_w]
    y = y1 + max(1, (y2 - y1) // 2)
    x = x1 + 1 + max(0, (inner_w - len(text)) // 2)
    for i, ch in enumerate(text):
        _set_cell(grid, x + i, y, ch)


def _set_cell(grid: list[list[str]], x: int, y: int, ch: str) -> None:
    if y < 0 or y >= len(grid):
        return
    row = grid[y]
    if x < 0 or x >= len(row):
        return
    row[x] = ch

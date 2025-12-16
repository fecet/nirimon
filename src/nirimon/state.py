"""UI state and pure layout logic for NiriMon."""

# stdlib
from dataclasses import dataclass
from enum import Enum
from typing import Iterable

# local
from . import models


class SnapMode(Enum):
    OFF = "off"
    EDGES = "edges"
    CENTERS = "centers"
    BOTH = "both"

    def next(self) -> "SnapMode":
        order = [SnapMode.OFF, SnapMode.EDGES, SnapMode.CENTERS, SnapMode.BOTH]
        return order[(order.index(self) + 1) % len(order)]


GRID_SIZES: tuple[int, ...] = (1, 8, 16, 32, 64)


@dataclass(slots=True)
class OutputState:
    name: str
    make: str
    model: str
    serial: str | None
    physical_size_mm: tuple[int, int] | None
    modes: tuple[models.Mode, ...]
    current_mode_index: int | None
    is_custom_mode: bool
    vrr_supported: bool
    vrr_enabled: bool
    enabled: bool
    x: int
    y: int
    logical_width: int
    logical_height: int
    scale: float
    transform: str

    original_enabled: bool
    original_x: int
    original_y: int
    original_scale: float
    original_mode_index: int | None
    original_vrr_enabled: bool

    @classmethod
    def from_output(cls, output: models.Output) -> "OutputState":
        if output.logical is None or output.current_mode_index is None:
            preview_mode = _pick_preview_mode(output.modes)
            scale = 1.0
            logical_width = 0
            logical_height = 0
            if preview_mode is not None:
                logical_width = max(1, int(round(preview_mode.width / scale)))
                logical_height = max(1, int(round(preview_mode.height / scale)))
            return cls(
                name=output.name,
                make=output.make,
                model=output.model,
                serial=output.serial,
                physical_size_mm=output.physical_size_mm,
                modes=output.modes,
                current_mode_index=output.current_mode_index,
                is_custom_mode=output.is_custom_mode,
                vrr_supported=output.vrr_supported,
                vrr_enabled=output.vrr_enabled,
                enabled=False,
                x=0,
                y=0,
                logical_width=logical_width,
                logical_height=logical_height,
                scale=scale,
                transform="Normal",
                original_enabled=False,
                original_x=0,
                original_y=0,
                original_scale=scale,
                original_mode_index=output.current_mode_index,
                original_vrr_enabled=output.vrr_enabled,
            )

        logical = output.logical
        return cls(
            name=output.name,
            make=output.make,
            model=output.model,
            serial=output.serial,
            physical_size_mm=output.physical_size_mm,
            modes=output.modes,
            current_mode_index=output.current_mode_index,
            is_custom_mode=output.is_custom_mode,
            vrr_supported=output.vrr_supported,
            vrr_enabled=output.vrr_enabled,
            enabled=True,
            x=logical.x,
            y=logical.y,
            logical_width=logical.width,
            logical_height=logical.height,
            scale=logical.scale,
            transform=logical.transform,
            original_enabled=True,
            original_x=logical.x,
            original_y=logical.y,
            original_scale=logical.scale,
            original_mode_index=output.current_mode_index,
            original_vrr_enabled=output.vrr_enabled,
        )

    @property
    def current_mode(self) -> models.Mode | None:
        if self.current_mode_index is None:
            return None
        if self.current_mode_index < 0 or self.current_mode_index >= len(self.modes):
            return None
        return self.modes[self.current_mode_index]

    def preview_mode(self) -> models.Mode | None:
        return self.current_mode or _pick_preview_mode(self.modes)

    def set_position(self, *, x: int, y: int) -> None:
        self.x = x
        self.y = y

    def set_scale(self, scale: float) -> None:
        self.scale = scale
        mode = self.preview_mode()
        if mode is None:
            return
        self.logical_width = max(1, int(round(mode.width / scale)))
        self.logical_height = max(1, int(round(mode.height / scale)))

    def set_mode_index(self, index: int) -> None:
        if index < 0 or index >= len(self.modes):
            return
        self.current_mode_index = index
        mode = self.preview_mode()
        if mode is None:
            return
        self.logical_width = max(1, int(round(mode.width / self.scale)))
        self.logical_height = max(1, int(round(mode.height / self.scale)))

    def toggle_vrr(self) -> None:
        if not self.vrr_supported:
            return
        self.vrr_enabled = not self.vrr_enabled

    def toggle_enabled(self) -> None:
        self.enabled = not self.enabled

    def revert(self) -> None:
        self.enabled = self.original_enabled
        self.x = self.original_x
        self.y = self.original_y
        self.scale = self.original_scale
        self.current_mode_index = self.original_mode_index
        self.vrr_enabled = self.original_vrr_enabled
        mode = self.preview_mode()
        if mode is None:
            return
        self.logical_width = max(1, int(round(mode.width / self.scale)))
        self.logical_height = max(1, int(round(mode.height / self.scale)))

    @property
    def is_dirty(self) -> bool:
        return (
            self.enabled != self.original_enabled
            or (self.enabled and (self.x != self.original_x or self.y != self.original_y))
            or (self.enabled and self.scale != self.original_scale)
            or (self.current_mode_index != self.original_mode_index)
            or (self.vrr_enabled != self.original_vrr_enabled)
        )


@dataclass(slots=True)
class LayoutState:
    outputs: list[OutputState]
    selected: int = 0
    grid_size: int = 16
    snap_mode: SnapMode = SnapMode.BOTH

    def clamp_selection(self) -> None:
        if not self.outputs:
            self.selected = 0
            return
        self.selected = max(0, min(self.selected, len(self.outputs) - 1))

    def selected_output(self) -> OutputState | None:
        if not self.outputs:
            return None
        if self.selected < 0 or self.selected >= len(self.outputs):
            return None
        return self.outputs[self.selected]

    def select_next(self) -> None:
        if not self.outputs:
            return
        self.selected = (self.selected + 1) % len(self.outputs)

    def select_prev(self) -> None:
        if not self.outputs:
            return
        self.selected = (self.selected - 1 + len(self.outputs)) % len(self.outputs)

    def cycle_grid(self) -> None:
        current = self.grid_size
        try:
            idx = GRID_SIZES.index(current)
            self.grid_size = GRID_SIZES[(idx + 1) % len(GRID_SIZES)]
        except ValueError:
            self.grid_size = GRID_SIZES[0]

    def cycle_snap_mode(self) -> None:
        self.snap_mode = self.snap_mode.next()

    def move_selected(self, *, dx: int, dy: int) -> None:
        selected = self.selected_output()
        if selected is None:
            return

        x = selected.x + dx
        y = selected.y + dy
        if self.snap_mode is not SnapMode.OFF:
            x, y = snap_position(
                outputs=self.outputs,
                moving=selected,
                x=x,
                y=y,
                threshold=max(1, self.grid_size),
                mode=self.snap_mode,
            )
        selected.set_position(x=x, y=y)


def snap_position(
    *,
    outputs: Iterable[OutputState],
    moving: OutputState,
    x: int,
    y: int,
    threshold: int,
    mode: SnapMode,
) -> tuple[int, int]:
    others = [o for o in outputs if o.name != moving.name]
    if not others:
        return x, y

    x = _snap_axis(
        pos=x,
        size=moving.logical_width,
        others=((o.x, o.logical_width) for o in others),
        threshold=threshold,
        mode=mode,
    )
    y = _snap_axis(
        pos=y,
        size=moving.logical_height,
        others=((o.y, o.logical_height) for o in others),
        threshold=threshold,
        mode=mode,
    )
    return x, y


def _snap_axis(
    *,
    pos: int,
    size: int,
    others: Iterable[tuple[int, int]],
    threshold: int,
    mode: SnapMode,
) -> int:
    best: tuple[int, int] | None = None  # (delta, new_pos)

    def consider(new_pos: int) -> None:
        nonlocal best
        delta = abs(new_pos - pos)
        if delta > threshold:
            return
        if best is None or delta < best[0]:
            best = (delta, new_pos)

    if mode in (SnapMode.EDGES, SnapMode.BOTH):
        left = pos
        right = pos + size
        for other_pos, other_size in others:
            other_left = other_pos
            other_right = other_pos + other_size
            for edge in (other_left, other_right):
                consider(edge)  # align left
                consider(edge - size)  # align right
            consider(other_left - size)  # adjacent right-to-left
            consider(other_right)  # adjacent left-to-right

        consider(0)
        consider(-size)

    if mode in (SnapMode.CENTERS, SnapMode.BOTH):
        center = pos + size / 2
        for other_pos, other_size in others:
            other_center = other_pos + other_size / 2
            consider(int(round(other_center - size / 2)))
        consider(int(round(0 - size / 2)))

    return pos if best is None else best[1]


def _pick_preview_mode(modes: tuple[models.Mode, ...]) -> models.Mode | None:
    if not modes:
        return None
    for mode in modes:
        if mode.is_preferred:
            return mode
    return modes[0]


def export_niri_kdl(state: LayoutState) -> str:
    lines: list[str] = []
    for output in state.outputs:
        header = f'output "{output.name}" {{'
        lines.append(header)

        if not output.enabled or output.current_mode is None:
            lines.append("    off")
            lines.append("}")
            lines.append("")
            continue

        mode_str = output.current_mode.to_niri_mode_str()
        lines.append(f'    mode "{mode_str}"')
        lines.append(f"    scale {output.scale:g}")
        transform_str = models.LogicalOutput(
            x=0,
            y=0,
            width=0,
            height=0,
            scale=output.scale,
            transform=output.transform,
        ).to_niri_transform_str()
        lines.append(f'    transform "{transform_str}"')
        lines.append(f"    position x={output.x} y={output.y}")
        if output.vrr_enabled:
            lines.append("    variable-refresh-rate")
        lines.append("}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"

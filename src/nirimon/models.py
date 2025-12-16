"""Data models for the niri IPC protocol (subset used by NiriMon)."""

# stdlib
from dataclasses import dataclass
from typing import Any, Mapping


def _as_int(value: Any, *, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"Expected int for {field}, got {type(value).__name__}")
    return value


def _as_float(value: Any, *, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"Expected float for {field}, got {type(value).__name__}")
    return float(value)


def _as_str(value: Any, *, field: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"Expected str for {field}, got {type(value).__name__}")
    return value


@dataclass(frozen=True, slots=True)
class Mode:
    width: int
    height: int
    refresh_rate_mhz: int
    is_preferred: bool

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> "Mode":
        return cls(
            width=_as_int(data["width"], field="Mode.width"),
            height=_as_int(data["height"], field="Mode.height"),
            refresh_rate_mhz=_as_int(data["refresh_rate"], field="Mode.refresh_rate"),
            is_preferred=bool(data.get("is_preferred", False)),
        )

    @property
    def refresh_hz(self) -> float:
        return self.refresh_rate_mhz / 1000.0

    def to_niri_mode_str(self) -> str:
        refresh = f"{self.refresh_hz:.3f}".rstrip("0").rstrip(".")
        return f"{self.width}x{self.height}@{refresh}"


@dataclass(frozen=True, slots=True)
class LogicalOutput:
    x: int
    y: int
    width: int
    height: int
    scale: float
    transform: str

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> "LogicalOutput":
        return cls(
            x=_as_int(data["x"], field="LogicalOutput.x"),
            y=_as_int(data["y"], field="LogicalOutput.y"),
            width=_as_int(data["width"], field="LogicalOutput.width"),
            height=_as_int(data["height"], field="LogicalOutput.height"),
            scale=_as_float(data["scale"], field="LogicalOutput.scale"),
            transform=_as_str(data["transform"], field="LogicalOutput.transform"),
        )

    def to_niri_transform_str(self) -> str:
        mapping = {
            "Normal": "normal",
            "90": "90",
            "180": "180",
            "270": "270",
            "Flipped": "flipped",
            "Flipped90": "flipped-90",
            "Flipped180": "flipped-180",
            "Flipped270": "flipped-270",
        }
        return mapping.get(self.transform, self.transform)


@dataclass(frozen=True, slots=True)
class Output:
    name: str
    make: str
    model: str
    serial: str | None
    physical_size_mm: tuple[int, int] | None
    modes: tuple[Mode, ...]
    current_mode_index: int | None
    is_custom_mode: bool
    vrr_supported: bool
    vrr_enabled: bool
    logical: LogicalOutput | None

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> "Output":
        physical_size_mm: tuple[int, int] | None
        raw_size = data.get("physical_size")
        if raw_size is None:
            physical_size_mm = None
        else:
            if (
                not isinstance(raw_size, (list, tuple))
                or len(raw_size) != 2
                or not isinstance(raw_size[0], int)
                or not isinstance(raw_size[1], int)
            ):
                raise TypeError("Expected [w, h] for Output.physical_size")
            physical_size_mm = (raw_size[0], raw_size[1])

        raw_logical = data.get("logical")
        logical = None if raw_logical is None else LogicalOutput.from_json(raw_logical)

        return cls(
            name=_as_str(data["name"], field="Output.name"),
            make=_as_str(data.get("make", ""), field="Output.make"),
            model=_as_str(data.get("model", ""), field="Output.model"),
            serial=(None if data.get("serial") is None else _as_str(data["serial"], field="Output.serial")),
            physical_size_mm=physical_size_mm,
            modes=tuple(Mode.from_json(m) for m in data.get("modes", [])),
            current_mode_index=(None if data.get("current_mode") is None else _as_int(data["current_mode"], field="Output.current_mode")),
            is_custom_mode=bool(data.get("is_custom_mode", False)),
            vrr_supported=bool(data.get("vrr_supported", False)),
            vrr_enabled=bool(data.get("vrr_enabled", False)),
            logical=logical,
        )

    @property
    def enabled(self) -> bool:
        return self.logical is not None and self.current_mode_index is not None

    @property
    def current_mode(self) -> Mode | None:
        if self.current_mode_index is None:
            return None
        if self.current_mode_index < 0 or self.current_mode_index >= len(self.modes):
            return None
        return self.modes[self.current_mode_index]


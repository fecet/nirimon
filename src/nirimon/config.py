"""Read/write helpers for persisting output configuration to niri config."""

# stdlib
import os
from pathlib import Path
import time

BEGIN_MARKER = "// BEGIN nirimon outputs (managed by nirimon)"
END_MARKER = "// END nirimon outputs"

NIRI_CONFIG_ENV = "NIRI_CONFIG"
XDG_CONFIG_HOME_ENV = "XDG_CONFIG_HOME"


class ConfigError(RuntimeError):
    """Raised when reading or writing the niri config fails."""


def resolve_niri_config_path(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit

    env_path = os.environ.get(NIRI_CONFIG_ENV)
    if env_path:
        return Path(env_path)

    xdg = os.environ.get(XDG_CONFIG_HOME_ENV)
    base = Path(xdg) if xdg else (Path.home() / ".config")
    return base / "niri" / "config.kdl"


def write_managed_outputs(config_path: Path, outputs_kdl: str) -> Path:
    if not config_path.exists():
        raise ConfigError(f"Config file not found: {config_path}")

    original = config_path.read_text(encoding="utf-8")
    updated = _upsert_section(original, outputs_kdl)

    timestamp = int(time.time())
    backup_path = Path(f"{config_path}.bak.{timestamp}")
    backup_path.write_text(original, encoding="utf-8")
    try:
        os.chmod(backup_path, 0o600)
    except OSError:
        pass

    with config_path.open("w", encoding="utf-8") as f:
        f.write(updated)
        f.flush()
        os.fsync(f.fileno())

    return backup_path


def _upsert_section(original: str, outputs_kdl: str) -> str:
    section_lines = [BEGIN_MARKER, *outputs_kdl.rstrip("\n").splitlines(), END_MARKER, ""]
    lines = original.splitlines()

    if BEGIN_MARKER in lines:
        start = lines.index(BEGIN_MARKER)
        try:
            end = lines.index(END_MARKER, start + 1)
        except ValueError as exc:
            raise ConfigError("Found BEGIN marker but missing END marker.") from exc
        new_lines = lines[:start] + section_lines + lines[end + 1 :]
    else:
        new_lines = section_lines + lines

    return "\n".join(new_lines).rstrip() + "\n"

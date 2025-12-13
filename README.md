# NiriMon

NiriMon is a TUI (Terminal User Interface) tool for configuring monitors on Linux running Wayland with [niri](https://github.com/YaLTeR/niri). Inspired by [hyprmon](https://github.com/erans/hyprmon), it provides a visual interface where you can arrange monitors using keyboard and mouse controls.

## Features (Planned)

- **Visual Monitor Layout**: See all your monitors as proportional boxes in a spatial map
- **Keyboard & Mouse Control**: Move monitors with arrow keys or drag them with your mouse
- **Smart Snapping**: Automatic edge and center alignment with visual guides
- **Scale Selection**: Interactive menu with common DPI scaling values
- **Resolution & Refresh Rate**: Choose from all available display modes
- **VRR Support**: Configure Variable Refresh Rate settings
- **Live Apply**: Instantly apply changes via niri IPC
- **Configuration Export**: Export monitor layouts to niri config format
- **Monitor Profiles**: Save and restore different monitor configurations

## Tech Stack

| Component | Choice | Description |
|-----------|--------|-------------|
| UI Framework | [Textual](https://textual.textualize.io/) | Modern Python TUI framework |
| IPC | Unix Socket + JSON | niri native IPC protocol |
| CLI | [tyro](https://github.com/brentyi/tyro) | Type-safe CLI framework |
| Package Manager | [pixi](https://pixi.sh/) | Modern Python package management |

## niri IPC

NiriMon communicates with niri through its IPC socket:

- Socket path: `$NIRI_SOCKET` (e.g., `/run/user/1000/niri.wayland-1.2474.sock`)
- Protocol: JSON-RPC over Unix Socket
- Event stream: Supports real-time compositor events

See [niri IPC Wiki](https://github.com/YaLTeR/niri/wiki/IPC) for protocol details.

## Project Structure

```
nirimon/
├── README.md
├── pyproject.toml
├── pixi.toml
├── src/nirimon/
│   ├── __init__.py
│   ├── __main__.py       # CLI entry point
│   ├── app.py            # Textual App main class
│   ├── ipc.py            # niri IPC communication
│   ├── models.py         # Data models
│   └── widgets/          # UI components
└── refs/                 # Reference source code
    ├── hyprmon/          # Go + Bubble Tea monitor config tool
    └── niri/             # niri Wayland compositor
```

## Development

```bash
# Clone with submodules
git clone --recurse-submodules https://github.com/user/nirimon.git
cd nirimon

# Or, if already cloned
git submodule update --init --recursive

# Install dependencies (using pixi)
pixi install

# Run the application
pixi run nirimon
```

## Acknowledgments

- [hyprmon](https://github.com/erans/hyprmon) - Inspiration and reference implementation for Hyprland
- [niri](https://github.com/YaLTeR/niri) - The scrollable-tiling Wayland compositor
- [Textual](https://textual.textualize.io/) - Python TUI framework
- [Bubble Tea](https://github.com/charmbracelet/bubbletea) - Go TUI framework (used by hyprmon)

## License

Apache License 2.0

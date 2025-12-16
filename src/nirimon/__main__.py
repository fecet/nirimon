"""CLI entry point for NiriMon."""

# stdlib
from dataclasses import dataclass, field
from pathlib import Path
import sys
from typing import Annotated

# third-party
import tyro

# local
from . import app as nirimon_app
from . import ipc


@dataclass(frozen=True, slots=True)
class Run:
    """Run the TUI."""

    demo: bool = False
    socket: Path | None = None
    config: Path | None = None
    live_apply: bool = False


@dataclass(frozen=True, slots=True)
class Export:
    """Export current output configuration as niri KDL."""

    demo: bool = False
    socket: Path | None = None
    out: Path | None = None


Command = Annotated[Run, tyro.conf.subcommand("run", prefix_name=False)] | Annotated[
    Export, tyro.conf.subcommand("export", prefix_name=False)
]


@dataclass(frozen=True, slots=True)
class Args:
    command: Command = field(default_factory=Run)


def main(argv: list[str] | None = None) -> None:
    args = tyro.cli(tyro.conf.OmitSubcommandPrefixes[Args], args=argv)

    try:
        match args.command:
            case Run(demo=demo, socket=socket_path, config=config_path, live_apply=live_apply):
                client = None if demo else ipc.NiriIpcClient.from_env_or_path(socket_path)
                state = nirimon_app.load_initial_state(client=client, demo=demo)
                nirimon_app.NiriMonApp(
                    state=state, client=client, config_path=config_path, live_apply=live_apply
                ).run()
            case Export(demo=demo, socket=socket_path, out=out_path):
                client = None if demo else ipc.NiriIpcClient.from_env_or_path(socket_path)
                state = nirimon_app.load_initial_state(client=client, demo=demo)
                kdl = nirimon_app.export_niri_kdl(state)
                if out_path is None:
                    sys.stdout.write(kdl)
                    if not kdl.endswith("\n"):
                        sys.stdout.write("\n")
                else:
                    out_path.write_text(kdl, encoding="utf-8")
            case _:
                raise AssertionError("Unhandled command")
    except ipc.NiriIpcError as exc:
        print(f"nirimon: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()

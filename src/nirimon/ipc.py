"""Blocking client for the niri IPC socket (JSON-RPC over Unix socket)."""

# stdlib
from contextlib import contextmanager
import json
import os
from pathlib import Path
import socket
from typing import Any, Iterator, Mapping

# local
from . import models

NIRI_SOCKET_ENV = "NIRI_SOCKET"


class NiriIpcError(RuntimeError):
    """Raised when communicating with the niri IPC socket fails."""


class NiriReplyError(NiriIpcError):
    """Raised when niri returns an error reply."""


class NiriIpcClient:
    def __init__(self, socket_path: Path) -> None:
        self._socket_path = socket_path

    @classmethod
    def from_env_or_path(cls, socket_path: Path | None) -> "NiriIpcClient":
        if socket_path is not None:
            return cls(socket_path)

        raw = os.environ.get(NIRI_SOCKET_ENV)
        if not raw:
            raise NiriIpcError(
                f"{NIRI_SOCKET_ENV} is not set; run inside niri or pass --socket, or use --demo."
            )
        return cls(Path(raw))

    @contextmanager
    def session(self) -> Iterator["NiriIpcSession"]:
        session = NiriIpcSession(self._socket_path)
        try:
            session.open()
            yield session
        finally:
            session.close()

    def get_outputs(self) -> dict[str, models.Output]:
        with self.session() as session:
            reply = session.request("Outputs")

        ok = _expect_ok(reply)
        raw_outputs = ok.get("Outputs")
        if not isinstance(raw_outputs, Mapping):
            raise NiriIpcError("Unexpected reply: missing Outputs")

        outputs: dict[str, models.Output] = {}
        for name, data in raw_outputs.items():
            if isinstance(name, str) and isinstance(data, Mapping):
                outputs[name] = models.Output.from_json(data)
        return outputs

    def set_output_position(self, *, output: str, x: int, y: int) -> None:
        request = {
            "Output": {
                "output": output,
                "action": {"Position": {"position": {"Specific": {"x": x, "y": y}}}},
            }
        }
        with self.session() as session:
            reply = session.request(request)
        _expect_ok(reply)

    def set_output_scale(self, *, output: str, scale: float) -> None:
        request = {
            "Output": {
                "output": output,
                "action": {"Scale": {"scale": {"Specific": scale}}},
            }
        }
        with self.session() as session:
            reply = session.request(request)
        _expect_ok(reply)

    def set_output_mode(
        self,
        *,
        output: str,
        width: int,
        height: int,
        refresh_hz: float | None,
    ) -> None:
        request = {
            "Output": {
                "output": output,
                "action": {
                    "Mode": {
                        "mode": {
                            "Specific": {
                                "width": width,
                                "height": height,
                                "refresh": refresh_hz,
                            }
                        }
                    }
                },
            }
        }
        with self.session() as session:
            reply = session.request(request)
        _expect_ok(reply)

    def set_output_vrr(self, *, output: str, enabled: bool, on_demand: bool = False) -> None:
        request = {
            "Output": {
                "output": output,
                "action": {"Vrr": {"vrr": {"vrr": enabled, "on_demand": on_demand}}},
            }
        }
        with self.session() as session:
            reply = session.request(request)
        _expect_ok(reply)

    def set_output_enabled(self, *, output: str, enabled: bool) -> None:
        action = "On" if enabled else "Off"
        request = {"Output": {"output": output, "action": action}}
        with self.session() as session:
            reply = session.request(request)
        _expect_ok(reply)

    def load_config_file(self) -> None:
        with self.session() as session:
            reply = session.request({"Action": {"LoadConfigFile": {}}})
        _expect_ok(reply)


class NiriIpcSession:
    def __init__(self, socket_path: Path) -> None:
        self._socket_path = socket_path
        self._socket: socket.socket | None = None
        self._file: Any | None = None

    def open(self) -> None:
        if self._socket is not None:
            return
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.connect(os.fspath(self._socket_path))
        except OSError as exc:
            sock.close()
            raise NiriIpcError(f"Failed to connect to niri socket: {exc}") from exc

        self._socket = sock
        self._file = sock.makefile("rwb")

    def close(self) -> None:
        if self._file is not None:
            try:
                self._file.close()
            finally:
                self._file = None
        if self._socket is not None:
            try:
                self._socket.close()
            finally:
                self._socket = None

    def request(self, request: Any) -> Any:
        if self._file is None:
            raise NiriIpcError("Session is not open")

        payload = json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._file.write(payload + b"\n")
        self._file.flush()

        line = self._file.readline()
        if not line:
            raise NiriIpcError("No reply from niri")
        try:
            return json.loads(line)
        except json.JSONDecodeError as exc:
            raise NiriIpcError(f"Invalid JSON reply from niri: {exc}") from exc


def _expect_ok(reply: Any) -> Mapping[str, Any]:
    if not isinstance(reply, Mapping):
        raise NiriIpcError("Unexpected reply type from niri")

    if "Err" in reply:
        message = reply.get("Err")
        raise NiriReplyError(str(message))

    ok = reply.get("Ok")
    if not isinstance(ok, Mapping):
        raise NiriIpcError("Unexpected Ok reply from niri")
    return ok

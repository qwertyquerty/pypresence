"""Util functions that are needed but messy."""

from __future__ import annotations

import asyncio
import os
import socket
import sys
import tempfile


def remove_none(d: dict) -> dict:
    for item in d.copy():
        if isinstance(d[item], dict):
            if len(d[item]):
                d[item] = remove_none(d[item])
            if not len(d[item]):
                del d[item]
        elif d[item] is None:
            del d[item]
    return d


ERROR_FILE_NOT_FOUND = 2


def _windows_pipe_has_server(path: str) -> bool:
    """Checks that a Windows named pipe has a server, without connecting to it.

    Opening the pipe (open(), os.stat(), os.path.exists()) takes one of the server's
    listening instances. Discord's Phoenix client needs a moment to put up the next
    one, so back-to-back probes fail with ERROR_PIPE_BUSY and the pipe was skipped.
    WaitNamedPipeW waits for a free instance but does not take it.
    """
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    kernel32.WaitNamedPipeW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD]
    kernel32.WaitNamedPipeW.restype = wintypes.BOOL

    # WaitNamedPipeW rejects the \\?\pipe\ form that os.scandir() returns.
    name = "\\\\.\\pipe\\" + os.path.basename(path)
    if kernel32.WaitNamedPipeW(name, 100):
        return True

    # Still busy after the wait means a server is there: the connection itself
    # (asyncio's create_pipe_connection) retries until an instance is free.
    return ctypes.get_last_error() != ERROR_FILE_NOT_FOUND  # type: ignore[attr-defined]


def test_ipc_path(path: str) -> bool:
    """Tests an IPC pipe to ensure that it actually works"""
    if sys.platform == "win32":
        return _windows_pipe_has_server(path)
    else:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.connect(path)
            return True


# Returns on first IPC pipe matching Discord's
def get_ipc_path(pipe: int | None = None) -> str | None:
    ipc = "discord-ipc-"
    if pipe is not None:
        ipc = f"{ipc}{pipe}"

    if sys.platform in ("linux", "darwin"):
        uid = os.getuid()  # type: ignore[attr-defined]
        tempdir = os.environ.get("XDG_RUNTIME_DIR") or (
            f"/run/user/{uid}"
            if os.path.exists(f"/run/user/{uid}")
            else tempfile.gettempdir()
        )
        paths = [
            ".",
            "..",
            "snap.discord",
            "app/com.discordapp.Discord",
            "app/com.discordapp.DiscordCanary",
        ]
    elif sys.platform == "win32":
        tempdir = r"\\?\pipe"
        paths = ["."]
    else:
        return

    for path in paths:
        full_path = os.path.abspath(os.path.join(tempdir, path))
        if sys.platform == "win32" or os.path.isdir(full_path):
            for entry in os.scandir(full_path):
                # os.path.exists() opens a Windows pipe, so it is skipped there
                if (
                    entry.name.startswith(ipc)
                    and (sys.platform == "win32" or os.path.exists(entry))
                    and test_ipc_path(entry.path)
                ):
                    return entry.path

    return None


def get_event_loop(force_fresh: bool = False) -> asyncio.AbstractEventLoop:
    if force_fresh:
        return asyncio.new_event_loop()
    try:
        running = asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.new_event_loop()
    if running.is_closed():
        return asyncio.new_event_loop()
    return running

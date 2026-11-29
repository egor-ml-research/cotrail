"""Every child process of cotrail starts here: git, gh, claude, pip, Graphify, cotrail itself in the background.

Windows: a console program (git.exe, python.exe) started by a process WITHOUT a console - the GUI launcher
`cotrail-mcpw`, a detached background sync - gets a console of its own, and that is a window flashing on the screen.
So every child gets CREATE_NO_WINDOW (a console that is never shown, inherited by its own children: git's helpers
stay hidden too) and STARTUPINFO with SW_HIDE. DETACHED_PROCESS is never used: with it CREATE_NO_WINDOW is ignored,
the child has no console at all, and each git it runs opens a new visible one.

An interactive call (output straight to the user's terminal: pip in `cotrail setup`) keeps the parent's console when
there is one. tests/test_proc.py fails when a module calls subprocess / os.system around this helper.
"""

from __future__ import annotations

import os
import subprocess
import sys

WINDOWS = os.name == "nt"
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
DETACHED_PROCESS = 0x00000008
STARTF_USESHOWWINDOW = 0x00000001
SW_HIDE = 0

CalledProcessError = subprocess.CalledProcessError
CompletedProcess = subprocess.CompletedProcess
DEVNULL = subprocess.DEVNULL
PIPE = subprocess.PIPE
STDOUT = subprocess.STDOUT
SubprocessError = subprocess.SubprocessError
TimeoutExpired = subprocess.TimeoutExpired


def _has_console() -> bool:
    if not WINDOWS:
        return True
    try:
        import ctypes

        return bool(ctypes.windll.kernel32.GetConsoleWindow())
    except Exception:  # noqa: BLE001
        return False


def _interactive(kw: dict) -> bool:
    """Output goes to the parent's terminal: nothing of stdout / stderr is redirected."""
    return not kw.get("capture_output") and kw.get("stdout") is None and kw.get("stderr") is None


def windowless(kw: dict, background: bool = False) -> dict:
    """The keyword arguments for subprocess with the Windows window flags (a no-op elsewhere, apart from a new session
    for a background child)."""
    kw = dict(kw)
    if not WINDOWS:
        if background:
            kw.setdefault("start_new_session", True)
        return kw
    if _interactive(kw) and not background and _has_console():
        return kw  # shares the user's visible terminal: no new window, and the user sees the output
    flags = (kw.get("creationflags", 0) | CREATE_NO_WINDOW) & ~DETACHED_PROCESS
    if background:
        flags |= CREATE_NEW_PROCESS_GROUP  # Ctrl+C in the parent's terminal does not reach it
    kw["creationflags"] = flags
    si = kw.get("startupinfo") or subprocess.STARTUPINFO()
    si.dwFlags |= STARTF_USESHOWWINDOW
    si.wShowWindow = SW_HIDE
    kw["startupinfo"] = si
    return kw


def run(cmd, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, **windowless(kw))  # noqa: PLW1510 - callers pass check= where they need it


def popen(cmd, *, background: bool = False, **kw) -> subprocess.Popen:
    """`background=True`: a child that outlives this process (own process group / session), still windowless."""
    return subprocess.Popen(cmd, **windowless(kw, background))


def pythonw() -> str:
    """The windowless interpreter next to this one on Windows (pythonw.exe), for commands that print nothing."""
    if WINDOWS:
        w = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        if os.path.exists(w):
            return w
    return sys.executable

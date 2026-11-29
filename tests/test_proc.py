"""No console windows on Windows: every child process goes through cotrail/proc.py (CREATE_NO_WINDOW, SW_HIDE, never
DETACHED_PROCESS), and hooks use the windowless entry points."""

import ast
from pathlib import Path

import pytest

from cotrail import proc as P

PKG = Path(__file__).resolve().parent.parent / "cotrail"
SPAWN = {"run", "Popen", "call", "check_call", "check_output", "getoutput", "getstatusoutput"}
OS_SPAWN = {"system", "popen", "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe",
            "execv", "execl", "posix_spawn"}


def _bypasses(path: Path) -> list[str]:
    tree = ast.parse(path.read_text("utf-8"), str(path))
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module == "subprocess":
            out += [f"{path.name}:{n.lineno} from subprocess import {a.name}" for a in n.names if a.name in SPAWN]
        if isinstance(n, ast.ImportFrom) and n.module == "asyncio":
            out += [f"{path.name}:{n.lineno} {a.name}" for a in n.names if a.name.startswith("create_subprocess")]
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name):
            mod, attr = n.func.value.id, n.func.attr
            if (mod == "subprocess" and attr in SPAWN) or (mod == "os" and attr in OS_SPAWN) or (
                    mod == "asyncio" and attr.startswith("create_subprocess")):
                out.append(f"{path.name}:{n.lineno} {mod}.{attr}()")
        if isinstance(n, ast.Constant) and n.value in (0x00000008,) and isinstance(getattr(n, "parent", None), ast.BinOp):
            out.append(f"{path.name}:{n.lineno} DETACHED_PROCESS flag")
    return out


def test_every_child_process_goes_through_the_helper():
    bad = [b for p in sorted(PKG.rglob("*.py")) if p.name != "proc.py" for b in _bypasses(p)]
    assert not bad, "call cotrail.proc.run / popen instead:\n" + "\n".join(bad)


def test_no_detached_process_anywhere():
    for p in PKG.rglob("*.py"):
        if p.name != "proc.py":
            t = p.read_text("utf-8")
            assert "0x00000008" not in t and "DETACHED_PROCESS" not in t, p.name


@pytest.mark.skipif(not P.WINDOWS, reason="Windows window flags")
def test_windowless_flags(monkeypatch):
    kw = P.windowless({"capture_output": True, "creationflags": P.DETACHED_PROCESS})
    assert kw["creationflags"] & P.CREATE_NO_WINDOW and not kw["creationflags"] & P.DETACHED_PROCESS
    assert kw["startupinfo"].wShowWindow == P.SW_HIDE and kw["startupinfo"].dwFlags & P.STARTF_USESHOWWINDOW
    bg = P.windowless({"stdout": P.DEVNULL}, background=True)
    assert bg["creationflags"] & P.CREATE_NEW_PROCESS_GROUP and bg["creationflags"] & P.CREATE_NO_WINDOW
    monkeypatch.setattr(P, "_has_console", lambda: True)
    assert P.windowless({}) == {}  # interactive with a visible terminal: shares it, the user sees the output
    monkeypatch.setattr(P, "_has_console", lambda: False)
    assert P.windowless({})["creationflags"] & P.CREATE_NO_WINDOW  # e.g. under cotrail-mcpw: hidden


def test_helper_runs_and_captures():
    import sys

    r = P.run([sys.executable, "-c", "print('ok')"], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "ok"


@pytest.mark.skipif(not P.WINDOWS, reason="Windows entry points")
def test_hooks_use_the_windowless_entry_points():
    import tomllib

    from cotrail import clients as C
    from cotrail import setup as S

    meta = tomllib.loads((PKG.parent / "pyproject.toml").read_text("utf-8"))
    assert meta["project"]["gui-scripts"]["cotrailw"] == "cotrail.cli:main"
    assert S.hook_command().startswith("cotrailw ") and C.hook_cmd("cursor", None).startswith("cotrailw ")
    assert S.server_command() == "cotrail-mcpw"


def test_stale_git_hook_blocks_are_rewritten(tmp_path):
    """A hook block from an older version (python.exe: a console window on Windows) is replaced on the next sync."""
    import subprocess as sp

    from cotrail import autosync as A

    sp.run(["git", "init", "-q", str(tmp_path)], check=True)  # test setup, not product code
    assert A.install_hooks(tmp_path)
    hook = A.hooks_dir(tmp_path) / "post-commit"
    hook.write_text(hook.read_text("utf-8").replace(A._block(tmp_path, None).split("\n")[1], '"C:/x/python.exe" -m cotrail.cli'), "utf-8")
    assert A.refresh_old_hooks(tmp_path) and A._block(tmp_path, None).strip() in hook.read_text("utf-8")
    assert A.refresh_old_hooks(tmp_path) == []  # current blocks are left alone

"""Stage, check, diff, back up and install generated files."""
from __future__ import annotations

import difflib
import os
import shlex
import shutil
import stat
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from render import HEADER_PREFIX

SYNTAX_CHECKED = (".zshrc", ".p10k.zsh")


@dataclass
class Change:
    name: str
    path: Path
    status: str  # "new" | "same" | "update" | "foreign"
    old: str | None
    new: str


def is_generated(text: str) -> bool:
    return text.startswith(HEADER_PREFIX)


def check_syntax(files: dict, zsh: str | None = None) -> list:
    to_check = {n: t for n, t in files.items() if n in SYNTAX_CHECKED}
    if not to_check:
        return []
    zsh = zsh or shutil.which("zsh")
    if zsh is None:
        return ["zsh not found; cannot syntax-check the generated files"]
    errs = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in to_check.items():
            path = Path(tmp) / ("f" + name)
            path.write_text(text, encoding="utf-8")
            result = subprocess.run([zsh, "-n", str(path)], capture_output=True, text=True)
            if result.returncode != 0:
                errs.append(f"{name}: {result.stderr.strip()}")
    return errs


def classify(home: Path, files: dict) -> list:
    changes = []
    for name, new in files.items():
        path = Path(home) / name
        if path.exists():
            old = path.read_text(encoding="utf-8", errors="replace")
        elif os.path.lexists(path):  # broken symlink
            old = ""
        else:
            old = None
        if old is None:
            status = "new"
        elif old == new:
            status = "same"
        elif is_generated(old):
            status = "update"
        else:
            status = "foreign"
        changes.append(Change(name, path, status, old, new))
    return changes


def diff_text(changes: list) -> str:
    out = []
    for c in changes:
        if c.status == "same":
            out.append(f"{c.path}: unchanged")
        elif c.status == "new":
            out.append(f"{c.path}: new file ({len(c.new.splitlines())} lines)")
        else:
            lines = difflib.unified_diff(
                c.old.splitlines(True),
                c.new.splitlines(True),
                fromfile=f"{c.path} (current)",
                tofile=f"{c.path} (generated)",
            )
            out.append("".join(lines).rstrip("\n") or f"{c.path}: differs")
    return "\n\n".join(out) + "\n"


def apply(changes: list, backup_root: Path, now: datetime | None = None):
    todo = [c for c in changes if c.status != "same"]
    if not todo:
        return None
    stamp = (now or datetime.now()).strftime("%Y%m%dT%H%M%S%f")
    bdir = Path(backup_root) / stamp
    bdir.mkdir(parents=True, exist_ok=False)

    restore = ["#!/bin/sh", "set -eu"]
    for c in todo:
        quoted = shlex.quote(str(c.path))
        if c.path.is_symlink():
            restore.append(f"rm -f {quoted}")
            restore.append(f"ln -s {shlex.quote(os.readlink(c.path))} {quoted}")
        elif c.old is None:
            restore.append(f"rm -f {quoted}")
        else:
            shutil.copy2(c.path, bdir / c.name)
            restore.append(f"cp -p {shlex.quote(str(bdir / c.name))} {quoted}")
    script = bdir / "restore.sh"
    script.write_text("\n".join(restore) + "\n", encoding="utf-8")
    os.chmod(script, 0o755)

    for c in todo:
        mode = 0o644
        if c.path.exists() and not c.path.is_symlink():
            mode = stat.S_IMODE(c.path.stat().st_mode)
        fd, tmp = tempfile.mkstemp(dir=c.path.parent, prefix=f".{c.name}.zshgen-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(c.new)
            os.chmod(tmp, mode)
            os.replace(tmp, c.path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
    return bdir


def latest_backup(backup_root: Path):
    root = Path(backup_root)
    if not root.is_dir():
        return None
    dirs = sorted(d for d in root.iterdir() if (d / "restore.sh").is_file())
    return dirs[-1] if dirs else None


def run_restore(backup_dir: Path) -> int:
    return subprocess.run(["sh", str(Path(backup_dir) / "restore.sh")]).returncode

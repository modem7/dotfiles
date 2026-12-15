#!/usr/bin/env python3
"""zshgen: generate a zsh + Oh My Zsh (antidote) configuration."""
from __future__ import annotations

import argparse
import copy
import os
import shutil
import subprocess
import sys
from pathlib import Path

import catalogue
import install
import prereqs
import render
import resolve
import wizard
from version import VERSION


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zshgen", description="Generate a zsh + Oh My Zsh configuration.")
    p.add_argument("--preset", help="start from this preset (see --list-presets)")
    p.add_argument("--yes", action="store_true", help="non-interactive: use the preset as is (needs --preset)")
    p.add_argument("--dry-run", action="store_true", help="show what would change and stop")
    p.add_argument("--home", default=str(Path.home()), help="install into this directory (default: $HOME)")
    p.add_argument("--backup-root", help="backup directory (default: <home>/.zshgen-backup)")
    p.add_argument("--force", action="store_true", help="replace existing files not created by zshgen (they are backed up)")
    p.add_argument("--restore", nargs="?", const="latest", metavar="DIR", help="restore the latest (or given) backup")
    p.add_argument("--list-presets", action="store_true")
    p.add_argument("--add-plugin", action="append", default=[], metavar="ID", help="also enable this plugin (repeatable)")
    p.add_argument("--chsh", action="store_true", help="make zsh the default shell")
    p.add_argument("--version", action="version", version=f"zshgen {VERSION}")
    return p


def _ensure_prereqs(args, p, which, osr) -> int:
    absent = prereqs.missing(which)
    if not absent:
        return 0
    cmds = prereqs.install_commands(osr, absent)
    manual = " && ".join(" ".join(c) for c in cmds) if cmds else f"install: {' '.join(absent)}"
    print(f"Missing required packages: {' '.join(absent)}")
    if args.yes or not cmds:
        print(f"Install them and re-run: {manual}")
        return 3
    if not p.yes_no(f"Install them now with sudo ({manual})?", default=False):
        print(f"Install them and re-run: {manual}")
        return 3
    for cmd in cmds:
        if subprocess.run(cmd).returncode != 0:
            print(f"Command failed: {' '.join(cmd)}")
            return 3
    return 0


def _summary(a: dict) -> str:
    return (
        f"\nPreset: {a['name']}\nTheme: {a['theme']['id']}\n"
        f"Plugins: {', '.join(a['plugins']) or 'none'}\n"
        f"Alias groups: {', '.join(a['aliases']['groups']) or 'none'}\n"
    )


def main(argv=None, *, prompter=None, which=shutil.which, osr=None) -> int:
    args = _parser().parse_args(argv)
    prereqs.ensure_linux()
    cat = catalogue.load()
    p = prompter or wizard.Prompter()
    home = Path(args.home)
    backup_root = Path(args.backup_root) if args.backup_root else home / ".zshgen-backup"
    osr = osr if osr is not None else prereqs.read_os_release()

    if args.list_presets:
        for name, preset in cat.presets.items():
            print(f"{name}: {preset['desc']}")
        return 0

    if args.restore is not None:
        bdir = install.latest_backup(backup_root) if args.restore == "latest" else Path(args.restore)
        if bdir is None or not (bdir / "restore.sh").is_file():
            print("No backup to restore.", file=sys.stderr)
            return 2
        rc = install.run_restore(bdir)
        print(f"Restored from {bdir}" if rc == 0 else f"Restore failed (exit {rc})")
        return 0 if rc == 0 else 1

    if args.preset and args.preset not in cat.presets and args.preset != "custom":
        print(f"Unknown preset {args.preset!r}. Try --list-presets.", file=sys.stderr)
        return 2
    if args.yes and not args.preset:
        print("--yes needs --preset.", file=sys.stderr)
        return 2

    rc = _ensure_prereqs(args, p, which, osr)
    if rc:
        return rc

    interactive = not args.yes
    if interactive:
        answers = wizard.run_wizard(cat, p, preset=args.preset, which=which)
    else:
        answers = copy.deepcopy(cat.presets[args.preset])
    for pid in args.add_plugin:
        if pid not in answers["plugins"]:
            answers["plugins"].append(pid)

    errs = resolve.validate_answers(cat, answers)
    if errs:
        print("Invalid configuration:\n- " + "\n- ".join(errs), file=sys.stderr)
        return 2
    files = render.render(cat, answers, VERSION)
    errs = install.check_syntax(files)
    if errs:
        print("Generated files failed the zsh syntax check; nothing was installed:\n" + "\n".join(errs), file=sys.stderr)
        return 4

    changes = install.classify(home, files)
    print(_summary(answers))
    print(install.diff_text(changes))
    if args.dry_run:
        return 0

    foreign = [c for c in changes if c.status == "foreign"]
    if foreign:
        names = ", ".join(str(c.path) for c in foreign)
        if args.force:
            pass
        elif interactive and p.yes_no(f"These files were not created by zshgen and will be backed up and replaced: {names}. Continue?", default=False):
            pass
        else:
            print(f"Refusing to replace files not created by zshgen: {names}\nRe-run with --force to back them up and replace them.", file=sys.stderr)
            return 2
    elif interactive and not p.yes_no("Install these files?", default=True):
        print("Nothing installed.")
        return 1

    backup = install.apply(changes, backup_root)
    if backup is None:
        print("Already up to date.")
    else:
        print(f"Installed. Backup and restore script: {backup}\nUndo with: zshgen.py --restore")

    zsh_path = which("zsh")
    if zsh_path and os.environ.get("SHELL") != zsh_path:
        if args.chsh or (interactive and p.yes_no(f"Make zsh ({zsh_path}) your default shell with chsh?", default=False)):
            if subprocess.run(["chsh", "-s", zsh_path]).returncode != 0:
                print(f"Could not change shell automatically. Run: chsh -s {zsh_path}")
    print("Open a new terminal, or run: exec zsh")
    return 0


if __name__ == "__main__":
    sys.exit(main())

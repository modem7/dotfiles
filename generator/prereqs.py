"""Detect the distro and the packages zshgen needs."""
from __future__ import annotations

import platform
import shutil

REQUIRED = ("zsh", "git")


def parse_os_release(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        out[key.strip()] = value.strip().strip("\"'")
    return out


def read_os_release(path: str = "/etc/os-release") -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            return parse_os_release(fh.read())
    except OSError:
        return {}


def missing(which=shutil.which) -> list:
    return [cmd for cmd in REQUIRED if not which(cmd)]


def install_commands(osr: dict, pkgs: list):
    ids = [osr.get("ID", "")] + osr.get("ID_LIKE", "").split()
    if any(i in ("debian", "ubuntu") for i in ids):
        return [["sudo", "apt-get", "update"], ["sudo", "apt-get", "install", "-y", *pkgs]]
    if any(i in ("fedora", "rhel", "centos") for i in ids):
        return [["sudo", "dnf", "install", "-y", *pkgs]]
    if any(i in ("arch",) for i in ids):
        return [["sudo", "pacman", "-S", "--noconfirm", *pkgs]]
    return None


def ensure_linux(system=platform.system) -> None:
    if system() != "Linux":
        raise SystemExit("zshgen supports Linux only.")

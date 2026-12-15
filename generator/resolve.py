"""Resolve plugin dependencies and validate answer sets."""
from __future__ import annotations

import shutil

from catalogue import ALIAS_NAME_RE, ENV_NAME_RE


def available(entry: dict, which=shutil.which) -> bool:
    return all(which(cmd) for cmd in entry.get("needs_cmd", []))


def resolve_plugins(cat, selected, theme_requires=()):
    seen: dict[str, dict] = {}

    def add(pid):
        if pid in seen:
            return
        entry = cat.plugins[pid]
        for ref in entry.get("requires", []):
            add(ref)
        seen[pid] = entry

    for pid in list(theme_requires) + list(selected):
        add(pid)
    for pid, entry in seen.items():
        for other in entry.get("conflicts", []):
            if other in seen:
                raise ValueError(f"plugins {pid} and {other} conflict")
    return sorted(seen.values(), key=lambda e: (e["order"], e["id"]))


def validate_answers(cat, a: dict) -> list[str]:
    errs: list[str] = []
    if a.get("schema") != 1:
        errs.append("schema must be 1")

    theme = a.get("theme") or {}
    tid = theme.get("id")
    theme_ok = tid in cat.themes
    if not theme_ok:
        errs.append(f"unknown theme {tid!r}")
    elif cat.themes[tid].get("p10k") and theme.get("p10k_config") not in ("repo", "wizard"):
        errs.append("theme p10k needs p10k_config 'repo' or 'wizard'")

    plugin_ids = a.get("plugins", [])
    unknown = [p for p in plugin_ids if p not in cat.plugins]
    for p in unknown:
        errs.append(f"unknown plugin {p!r}")
    if theme_ok and not unknown:
        try:
            resolve_plugins(cat, plugin_ids, cat.themes[tid].get("requires", []))
        except ValueError as exc:
            errs.append(str(exc))

    env = a.get("env", {})
    for name, value in env.items():
        if not ENV_NAME_RE.fullmatch(name):
            errs.append(f"invalid environment variable name {name!r}")
        if not isinstance(value, str) or "\n" in value:
            errs.append(f"environment variable {name}: value must be a single-line string")

    aliases = a.get("aliases", {})
    for gid in aliases.get("groups", []):
        if gid not in cat.aliases:
            errs.append(f"unknown alias group {gid!r}")
            continue
        for var in cat.aliases[gid].get("needs_env", []):
            if not env.get(var):
                errs.append(f"alias group {gid!r} needs environment variable {var}")
    for name, cmd in aliases.get("custom", {}).items():
        if not ALIAS_NAME_RE.fullmatch(name):
            errs.append(f"invalid alias name {name!r}")
        if not isinstance(cmd, str) or "\n" in cmd:
            errs.append(f"alias {name}: command must be a single-line string")

    for cname, value in a.get("options", {}).items():
        spec = cat.options.get(cname)
        if spec is None:
            errs.append(f"unknown option category {cname!r}")
            continue
        known = {b["id"] for b in spec["bundles"]}
        if spec["multi"]:
            if not isinstance(value, list):
                errs.append(f"option {cname}: expected a list of bundle ids")
                continue
            picks = value
        else:
            if value is not None and not isinstance(value, str):
                errs.append(f"option {cname}: expected one bundle id or null")
                continue
            picks = [] if value is None else [value]
        for bid in picks:
            if bid not in known:
                errs.append(f"unknown bundle {bid!r} in option {cname}")
    return errs

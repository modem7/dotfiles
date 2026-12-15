"""Load and validate the zshgen catalogue and presets."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

GEN_DIR = Path(__file__).resolve().parent
REPO_ROOT = GEN_DIR.parent
ALIAS_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class CatalogueError(ValueError):
    """Raised when catalogue or preset data is malformed."""


@dataclass(frozen=True)
class Catalogue:
    plugins: dict
    themes: dict
    aliases: dict
    options: dict
    presets: dict
    gen_dir: Path


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _index(entries, kind, errs):
    out = {}
    for entry in entries:
        eid = entry.get("id")
        if not isinstance(eid, str) or not eid:
            errs.append(f"{kind}: entry without id: {entry!r}")
        elif eid in out:
            errs.append(f"{kind}: duplicate id {eid!r}")
        else:
            out[eid] = entry
    return out


def snippet_path(cat: Catalogue, category: str, bundle_id: str) -> Path:
    return cat.gen_dir / "catalogue" / "snippets" / category / f"{bundle_id}.zsh"


def load(gen_dir: Path = GEN_DIR) -> Catalogue:
    errs: list[str] = []
    cdir = gen_dir / "catalogue"
    plugins = _index(_read(cdir / "plugins.json"), "plugins", errs)
    themes = _index(_read(cdir / "themes.json"), "themes", errs)
    aliases = _index(_read(cdir / "aliases.json"), "aliases", errs)
    options = _read(cdir / "options.json")
    presets = {}
    for path in sorted((gen_dir / "presets").glob("*.json")):
        preset = _read(path)
        if preset.get("name") != path.stem:
            errs.append(f"preset {path.name}: name must be {path.stem!r}")
        presets[path.stem] = preset
    cat = Catalogue(plugins, themes, aliases, options, presets, gen_dir)
    errs.extend(_check(cat))
    if errs:
        raise CatalogueError("\n".join(errs))
    return cat


def _check(cat: Catalogue) -> list[str]:
    errs: list[str] = []
    for pid, p in cat.plugins.items():
        for key in ("line", "desc", "category"):
            if not isinstance(p.get(key), str):
                errs.append(f"plugin {pid}: missing string field {key!r}")
        if not isinstance(p.get("order"), int):
            errs.append(f"plugin {pid}: order must be an int")
        for key in ("requires", "conflicts"):
            for ref in p.get(key, []):
                if ref not in cat.plugins:
                    errs.append(f"plugin {pid}: {key} unknown plugin {ref!r}")
    for tid, t in cat.themes.items():
        if not isinstance(t.get("desc"), str):
            errs.append(f"theme {tid}: missing desc")
        if t.get("line") is not None and not isinstance(t.get("order"), int):
            errs.append(f"theme {tid}: order must be an int")
        for ref in t.get("requires", []):
            if ref not in cat.plugins:
                errs.append(f"theme {tid}: requires unknown plugin {ref!r}")
    for gid, g in cat.aliases.items():
        if not isinstance(g.get("desc"), str):
            errs.append(f"alias group {gid}: missing desc")
        for name, cmd in g.get("aliases", {}).items():
            if not ALIAS_NAME_RE.fullmatch(name) or not isinstance(cmd, str):
                errs.append(f"alias group {gid}: bad alias {name!r}")
        for var in g.get("needs_env", []):
            if not ENV_NAME_RE.fullmatch(var):
                errs.append(f"alias group {gid}: bad env name {var!r}")
    for cname, c in cat.options.items():
        if not isinstance(c.get("title"), str):
            errs.append(f"option {cname}: missing title")
        if not isinstance(c.get("order"), int):
            errs.append(f"option {cname}: order must be an int")
        if not isinstance(c.get("multi"), bool):
            errs.append(f"option {cname}: multi must be a bool")
        for b in c.get("bundles", []):
            if not snippet_path(cat, cname, str(b.get("id"))).is_file():
                errs.append(f"option {cname}: missing snippet file for bundle {b.get('id')!r}")
    return errs

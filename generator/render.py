"""Render a validated answer set into the files zshgen installs."""
from __future__ import annotations

import json
import shlex

import catalogue
from resolve import resolve_plugins, validate_answers

HEADER_PREFIX = "# zshgen:"


def header(version: str, answers: dict) -> str:
    blob = json.dumps(answers, sort_keys=True, separators=(",", ":"))
    return f"{HEADER_PREFIX} v{version} answers={blob}\n"


def _template(cat, name: str) -> str:
    return (cat.gen_dir / "templates" / name).read_text(encoding="utf-8")


def _snippet(cat, category: str, bundle_id: str) -> str:
    return catalogue.snippet_path(cat, category, bundle_id).read_text(encoding="utf-8")


def _env_section(env: dict) -> str:
    lines = ["typeset -U PATH path", 'export PATH="$HOME/bin:$HOME/.local/bin:$PATH"']
    for name in sorted(env):
        lines.append(f"export {name}=${{{name}:-{shlex.quote(env[name])}}}")
    lines.append("[[ -f ~/.zshenv.local ]] && source ~/.zshenv.local")
    return "\n".join(lines) + "\n"


def _alias_section(cat, aliases: dict) -> str:
    pairs = []
    for gid in aliases.get("groups", []):
        pairs.extend(cat.aliases[gid]["aliases"].items())
    pairs.extend(aliases.get("custom", {}).items())
    if not pairs:
        return ""
    body = "\n".join(f"alias {name}={shlex.quote(cmd)}" for name, cmd in pairs)
    return "# Aliases\n" + body + "\n"


def render(cat, answers: dict, version: str) -> dict:
    errs = validate_answers(cat, answers)
    if errs:
        raise ValueError("invalid answers:\n- " + "\n- ".join(errs))

    theme = cat.themes[answers["theme"]["id"]]
    plugins = resolve_plugins(cat, answers.get("plugins", []), theme.get("requires", []))
    hdr = header(version, answers)

    entries = [(e["order"], e["id"], e["line"]) for e in plugins]
    if theme.get("line"):
        entries.append((theme["order"], theme["id"], theme["line"]))
    entries.sort()
    plugins_txt = hdr + "".join(f"{line}\n" for _, _, line in entries)

    parts = []
    if theme.get("instant_prompt"):
        parts.append(_template(cat, "10-p10k-instant.zsh"))
    parts.append(_env_section(answers.get("env", {})))
    parts.append(_template(cat, "20-antidote.zsh"))
    chosen = answers.get("options", {})
    for cname, spec in sorted(cat.options.items(), key=lambda kv: kv[1]["order"]):
        value = chosen.get(cname)
        picks = value if isinstance(value, list) else ([value] if value else [])
        for bundle in spec["bundles"]:
            if bundle["id"] in picks:
                parts.append(_snippet(cat, cname, bundle["id"]))
    parts.append(_alias_section(cat, answers.get("aliases", {})))
    if theme.get("post"):
        parts.append("\n".join(theme["post"]) + "\n")
    body = "\n".join(p.rstrip("\n") + "\n" for p in parts if p.strip())

    files = {".zshrc": hdr + "\n" + body, ".zsh_plugins.txt": plugins_txt}
    if answers["theme"].get("p10k_config") == "repo":
        src = cat.gen_dir.parent / ".p10k.zsh"
        if not src.is_file():
            raise FileNotFoundError(f"{src} not found; p10k_config 'repo' needs a full checkout")
        files[".p10k.zsh"] = src.read_text(encoding="utf-8")
    return files

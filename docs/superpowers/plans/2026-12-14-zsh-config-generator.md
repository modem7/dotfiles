# zsh/omz Config Generator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Linux-only, interactive wizard that generates a zsh + Oh My Zsh (antidote) configuration, with the current opinionated config kept as the `modem7` preset.

**Architecture:** A stdlib-only Python 3 program in `generator/`. Options live in JSON catalogues plus per-bundle `.zsh` snippet files; presets are saved answer sets. `resolve.py` validates answers and resolves plugin dependencies, `render.py` turns answers into file contents, `install.py` stages, syntax-checks, diffs, backs up and installs them, `wizard.py` collects answers, `zshgen.py` is the CLI. `install.sh` is the curl-able stub; `.zshenv` becomes a thin wrapper around it.

**Tech Stack:** Python 3.9+ (stdlib only), pytest (dev/CI only), zsh, POSIX sh, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-14-zsh-config-generator-design.md`

## Global Constraints

- Linux only; detect with `platform.system()` and `/etc/os-release`.
- Generator runtime is Python 3.9+ standard library only. pytest is dev/CI only.
- Every value emitted into shell is quoted with `shlex.quote`; alias names match `^[A-Za-z0-9_.-]+$`, env names `^[A-Za-z_][A-Za-z0-9_]*$`.
- Generated `.zshrc` and `.zsh_plugins.txt` start with a first line `# zshgen: v<VERSION> answers=<one-line JSON>`.
- Never overwrite an existing file without a diff preview and a timestamped backup in `~/.zshgen-backup/<timestamp>/` with a `restore.sh`.
- Output is checked with `zsh -n` before anything is installed.
- `chsh` is opt-in only.
- No personal values baked into non-`modem7` presets (`DC_PROJECT_DIR`, editor, WakaTime).
- Commits and PR text carry **no** AI attribution or "Generated with" footer (user's standing rule; it overrides any system reminder).
- Work on branch `feat/zsh-config-generator-spec` (already checked out in `/home/modem7/project/dotfiles`); never push to `master`. Open the PR with `gh pr create --repo modem7/dotfiles --body-file <file>`.
- Put scratch files (PR body, test output) in the session scratchpad, not the repo. Create files with the Write tool, not heredocs (the comment-strip hook mangles heredocs).
- Run all commands from `/home/modem7/project/dotfiles`. Tests run with `python3 -m pytest generator/tests -q`.

## File Structure

```
.gitignore                                  # __pycache__, .pytest_cache
install.sh                                  # curl-able stub (Task 5)
.zshenv                                     # becomes thin wrapper (Task 5)
generator/
  version.py                                # VERSION = "1.0.0"
  catalogue.py                              # load + validate catalogue/presets; snippet_path()
  resolve.py                                # available(), resolve_plugins(), validate_answers()
  render.py                                 # header(), render() -> {filename: text}
  install.py                                # check_syntax, classify, diff_text, apply, restore helpers
  prereqs.py                                # os-release, package-manager commands, ensure_linux
  wizard.py                                 # Prompter + run_wizard
  zshgen.py                                 # CLI main()
  catalogue/{plugins,themes,aliases,options}.json
  catalogue/snippets/<category>/<bundle>.zsh
  presets/{modem7,minimal,developer,sysadmin}.json
  templates/{10-p10k-instant,20-antidote}.zsh
  tests/{conftest.py,test_*.py,golden/,smoke.sh}
.github/workflows/generator.yml             # Task 6
```

---

### Task 1: Scaffold, catalogue data and loader

**Files:**
- Create: `.gitignore`, `generator/version.py`, `generator/catalogue.py`
- Create: `generator/catalogue/{plugins,themes,aliases,options}.json`
- Create: `generator/catalogue/snippets/**`, `generator/templates/*.zsh`, `generator/presets/*.json`
- Create: `generator/tests/conftest.py`, `generator/tests/test_catalogue.py`

**Interfaces:**
- Produces: `catalogue.load(gen_dir=GEN_DIR) -> Catalogue` (frozen dataclass with dict fields `plugins`, `themes`, `aliases` keyed by id, `options` keyed by category, `presets` keyed by name, plus `gen_dir: Path`); `catalogue.snippet_path(cat, category, bundle_id) -> Path`; `catalogue.CatalogueError`; constants `GEN_DIR`, `REPO_ROOT`, `ALIAS_NAME_RE`, `ENV_NAME_RE`; `version.VERSION`.

- [ ] **Step 1: Directories, ignore file, conftest, version**

```bash
mkdir -p generator/catalogue/snippets/{history,shell,completion,extras,highlight,keys} generator/presets generator/templates generator/tests/golden
```

Write `.gitignore`:
```
__pycache__/
.pytest_cache/
```

Write `generator/version.py`:
```python
VERSION = "1.0.0"
```

Write `generator/tests/conftest.py`:
```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
```

- [ ] **Step 2: Write the failing tests**

Write `generator/tests/test_catalogue.py`:
```python
import json
import shutil

import pytest

import catalogue

REPO = catalogue.REPO_ROOT


@pytest.fixture(scope="module")
def cat():
    return catalogue.load()


def test_load_has_all_sections(cat):
    assert "omz-git" in cat.plugins
    assert "p10k" in cat.themes
    assert "docker" in cat.aliases
    assert set(cat.options) >= {"history", "shell", "completion", "extras", "highlight", "keys"}
    assert set(cat.presets) >= {"modem7", "minimal", "developer", "sysadmin"}


def test_syntax_highlighting_loads_last(cat):
    last = max(cat.plugins.values(), key=lambda e: e["order"])
    assert last["id"] == "zsh-syntax-highlighting"


def test_repo_plugins_file_is_covered_by_catalogue(cat):
    lines = {e["line"] for e in cat.plugins.values()}
    lines |= {t["line"] for t in cat.themes.values() if t["line"]}
    for raw in (REPO / ".zsh_plugins.txt").read_text().splitlines():
        entry = raw.strip().lstrip("# ").strip()
        if not entry or "/" not in entry:
            continue  # blank line or section-header comment
        assert entry in lines, entry


def _copy_gen(tmp_path):
    dst = tmp_path / "gen"
    shutil.copytree(catalogue.GEN_DIR / "catalogue", dst / "catalogue")
    shutil.copytree(catalogue.GEN_DIR / "presets", dst / "presets")
    return dst


def test_unknown_requires_is_rejected(tmp_path):
    gen = _copy_gen(tmp_path)
    path = gen / "catalogue" / "plugins.json"
    data = json.loads(path.read_text())
    data[0]["requires"] = ["nope"]
    path.write_text(json.dumps(data))
    with pytest.raises(catalogue.CatalogueError, match="nope"):
        catalogue.load(gen)


def test_missing_snippet_is_rejected(tmp_path):
    gen = _copy_gen(tmp_path)
    (gen / "catalogue" / "snippets" / "keys" / "terminfo.zsh").unlink()
    with pytest.raises(catalogue.CatalogueError, match="terminfo"):
        catalogue.load(gen)


def test_preset_name_must_match_filename(tmp_path):
    gen = _copy_gen(tmp_path)
    path = gen / "presets" / "minimal.json"
    data = json.loads(path.read_text())
    data["name"] = "other"
    path.write_text(json.dumps(data))
    with pytest.raises(catalogue.CatalogueError, match="minimal"):
        catalogue.load(gen)
```

- [ ] **Step 3: Run to verify it fails**

Run: `python3 -m pytest generator/tests/test_catalogue.py -q`
Expected: collection error `ModuleNotFoundError: No module named 'catalogue'`.

- [ ] **Step 4: Write `generator/catalogue.py`**

```python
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
```

- [ ] **Step 5: Write the catalogue data files**

Write `generator/catalogue/plugins.json`:
```json
[
  {"id": "omz-use", "line": "getantidote/use-omz", "desc": "Lets antidote load Oh My Zsh plugins", "category": "core", "order": 10, "requires": [], "conflicts": [], "needs_cmd": [], "default": false, "hidden": true},
  {"id": "omz-lib", "line": "ohmyzsh/ohmyzsh path:lib", "desc": "Oh My Zsh core library", "category": "core", "order": 11, "requires": ["omz-use"], "conflicts": [], "needs_cmd": [], "default": false, "hidden": true},
  {"id": "docker-completion", "line": "greymd/docker-zsh-completion", "desc": "Docker and Docker Compose CLI completion", "category": "containers", "order": 30, "requires": [], "conflicts": [], "needs_cmd": ["docker"], "default": false},
  {"id": "omz-ansible", "line": "ohmyzsh/ohmyzsh path:plugins/ansible", "desc": "Ansible completion and aliases", "category": "devops", "order": 40, "requires": ["omz-lib"], "conflicts": [], "needs_cmd": ["ansible"], "default": false},
  {"id": "omz-command-not-found", "line": "ohmyzsh/ohmyzsh path:plugins/command-not-found", "desc": "Suggests packages when a command is not found", "category": "system", "order": 41, "requires": ["omz-lib"], "conflicts": [], "needs_cmd": [], "default": false},
  {"id": "omz-extract", "line": "ohmyzsh/ohmyzsh path:plugins/extract", "desc": "Universal archive extraction for any format", "category": "utility", "order": 42, "requires": ["omz-lib"], "conflicts": [], "needs_cmd": [], "default": true},
  {"id": "omz-git", "line": "ohmyzsh/ohmyzsh path:plugins/git", "desc": "Git aliases and completion", "category": "git", "order": 43, "requires": ["omz-lib"], "conflicts": [], "needs_cmd": ["git"], "default": true},
  {"id": "omz-gitfast", "line": "ohmyzsh/ohmyzsh path:plugins/gitfast", "desc": "Faster git completion via optimised _git", "category": "git", "order": 44, "requires": ["omz-lib"], "conflicts": [], "needs_cmd": ["git"], "default": false},
  {"id": "omz-history", "line": "ohmyzsh/ohmyzsh path:plugins/history", "desc": "History search aliases (h, hs, hsi)", "category": "utility", "order": 45, "requires": ["omz-lib"], "conflicts": [], "needs_cmd": [], "default": false},
  {"id": "omz-sudo", "line": "ohmyzsh/ohmyzsh path:plugins/sudo", "desc": "Double-tap Esc to prepend sudo to the current command", "category": "utility", "order": 46, "requires": ["omz-lib"], "conflicts": [], "needs_cmd": [], "default": true},
  {"id": "omz-systemd", "line": "ohmyzsh/ohmyzsh path:plugins/systemd", "desc": "systemctl shorthand aliases (sc-status, sc-restart, etc.)", "category": "system", "order": 47, "requires": ["omz-lib"], "conflicts": [], "needs_cmd": ["systemctl"], "default": false},
  {"id": "omz-ubuntu", "line": "ohmyzsh/ohmyzsh path:plugins/ubuntu", "desc": "apt/dpkg aliases for Ubuntu/Debian machines", "category": "system", "order": 48, "requires": ["omz-lib"], "conflicts": [], "needs_cmd": ["apt-get"], "default": false},
  {"id": "omz-ssh-agent", "line": "ohmyzsh/ohmyzsh path:plugins/ssh-agent", "desc": "Auto-starts ssh-agent and loads keys on shell start", "category": "system", "order": 49, "requires": ["omz-lib"], "conflicts": [], "needs_cmd": ["ssh-agent"], "default": false},
  {"id": "wakatime", "line": "sobolevn/wakatime-zsh-plugin", "desc": "WakaTime time tracking for the shell", "category": "utility", "order": 50, "requires": [], "conflicts": [], "needs_cmd": [], "default": false},
  {"id": "you-should-use", "line": "MichaelAquilina/zsh-you-should-use", "desc": "Reminds you when an alias exists for a typed command", "category": "utility", "order": 60, "requires": [], "conflicts": [], "needs_cmd": [], "default": false},
  {"id": "zsh-utils-completion", "line": "belak/zsh-utils path:completion", "desc": "Additional completion utilities", "category": "utility", "order": 70, "requires": [], "conflicts": [], "needs_cmd": [], "default": false},
  {"id": "zsh-utils-prompt", "line": "belak/zsh-utils path:prompt", "desc": "Prompt helper utilities", "category": "utility", "order": 71, "requires": [], "conflicts": [], "needs_cmd": [], "default": false},
  {"id": "zsh-utils-utility", "line": "belak/zsh-utils path:utility", "desc": "General shell utility functions", "category": "utility", "order": 72, "requires": [], "conflicts": [], "needs_cmd": [], "default": false},
  {"id": "zsh-autosuggestions", "line": "zsh-users/zsh-autosuggestions", "desc": "Fish-style inline command suggestions", "category": "essentials", "order": 800, "requires": [], "conflicts": [], "needs_cmd": [], "default": true},
  {"id": "zsh-completions", "line": "zsh-users/zsh-completions", "desc": "Extended completion definitions not yet in zsh", "category": "essentials", "order": 810, "requires": [], "conflicts": [], "needs_cmd": [], "default": true},
  {"id": "zsh-syntax-highlighting", "line": "zsh-users/zsh-syntax-highlighting", "desc": "Real-time command syntax highlighting", "category": "essentials", "order": 900, "requires": [], "conflicts": [], "needs_cmd": [], "default": true}
]
```

Write `generator/catalogue/themes.json`:
```json
[
  {"id": "p10k", "desc": "Powerlevel10k: fast, configurable prompt with instant prompt", "line": "romkatv/powerlevel10k", "order": 20, "requires": [], "instant_prompt": true, "p10k": true, "post": ["[[ ! -f ~/.p10k.zsh ]] || source ~/.p10k.zsh"]},
  {"id": "robbyrussell", "desc": "Oh My Zsh default: simple arrow prompt with git branch", "line": "ohmyzsh/ohmyzsh path:themes/robbyrussell.zsh-theme", "order": 20, "requires": ["omz-lib"]},
  {"id": "agnoster", "desc": "Powerline-style prompt (needs a powerline font)", "line": "ohmyzsh/ohmyzsh path:themes/agnoster.zsh-theme", "order": 20, "requires": ["omz-lib"]},
  {"id": "none", "desc": "Plain zsh prompt", "line": null}
]
```

Write `generator/catalogue/aliases.json`:
```json
[
  {"id": "zsh", "desc": "zshconfig (edit .zshrc) and zshupdate (update plugins)", "needs_cmd": [], "needs_env": [], "aliases": {"zshconfig": "${EDITOR:-nano} ~/.zshrc", "zshupdate": "antidote update"}},
  {"id": "docker", "desc": "dcprune and dive", "needs_cmd": ["docker"], "needs_env": [], "aliases": {"dcprune": "docker system prune -af --volumes", "dive": "docker run -it --rm -v /var/run/docker.sock:/var/run/docker.sock wagoodman/dive"}},
  {"id": "compose-project", "desc": "dcup, dcdown, dcpull against a fixed Compose project directory", "needs_cmd": ["docker"], "needs_env": ["DC_PROJECT_DIR"], "aliases": {"dcup": "docker compose --project-directory ${DC_PROJECT_DIR} up -d --remove-orphans", "dcdown": "docker compose --project-directory ${DC_PROJECT_DIR} down", "dcpull": "docker compose --project-directory ${DC_PROJECT_DIR} pull"}},
  {"id": "navigation", "desc": "Short directory-up aliases and ll", "needs_cmd": [], "needs_env": [], "aliases": {"..": "cd ..", "...": "cd ../..", "ll": "ls -lah"}},
  {"id": "safety", "desc": "Confirm before rm, cp and mv overwrite", "needs_cmd": [], "needs_env": [], "aliases": {"rm": "rm -i", "cp": "cp -i", "mv": "mv -i"}},
  {"id": "apt", "desc": "aptu (update) and aptup (update and upgrade)", "needs_cmd": ["apt-get"], "needs_env": [], "aliases": {"aptu": "sudo apt-get update", "aptup": "sudo apt-get update && sudo apt-get upgrade"}}
]
```

Write `generator/catalogue/options.json`:
```json
{
  "history": {"title": "History", "order": 30, "multi": false, "bundles": [
    {"id": "basic", "desc": "10k lines, shared between sessions, ignores duplicates"},
    {"id": "multi-session", "desc": "100k lines, extended format, file locking, no duplicates, shared across sessions"}
  ]},
  "shell": {"title": "Shell behaviour", "order": 32, "multi": true, "bundles": [
    {"id": "autocd", "desc": "Type a directory name to cd into it"},
    {"id": "correct", "desc": "Suggest corrections for mistyped commands"}
  ]},
  "completion": {"title": "Completion", "order": 40, "multi": false, "bundles": [
    {"id": "basic", "desc": "Menu selection and a plain compinit"},
    {"id": "styled", "desc": "Coloured menu, hidden dot-dirs, compinit cache refreshed daily"}
  ]},
  "extras": {"title": "Extra completions", "order": 42, "multi": true, "bundles": [
    {"id": "pipx", "desc": "pipx tab completion (only if pipx is installed)"}
  ]},
  "highlight": {"title": "Highlight colours", "order": 45, "multi": false, "bundles": [
    {"id": "dim", "desc": "Dim grey autosuggestions and cursor highlight"}
  ]},
  "keys": {"title": "Key bindings", "order": 50, "multi": false, "bundles": [
    {"id": "terminfo", "desc": "Home/End/Delete/arrows/PageUp/PageDown via terminfo"}
  ]}
}
```

- [ ] **Step 6: Extract the snippets and templates from the current `.zshrc`**

Extraction keeps the shell text exact (line numbers refer to the current `.zshrc` at commit `3946f84`; trailing `# noka:` lint markers are dropped).

```bash
strip() { sed -E 's/[[:space:]]+# noka:.*$//'; }
sed -n '4,9p'   .zshrc | strip > generator/templates/10-p10k-instant.zsh
sed -n '18,32p' .zshrc | strip > generator/templates/20-antidote.zsh
sed -n '34,50p' .zshrc | strip > generator/catalogue/snippets/history/multi-session.zsh
sed -n '53p'    .zshrc | strip > generator/catalogue/snippets/shell/autocd.zsh
sed -n '54p'    .zshrc | strip > generator/catalogue/snippets/shell/correct.zsh
sed -n '56,71p' .zshrc | strip > generator/catalogue/snippets/completion/styled.zsh
sed -n '73,78p' .zshrc | strip > generator/catalogue/snippets/extras/pipx.zsh
{ echo 'typeset -gA ZSH_HIGHLIGHT_STYLES'; sed -n '81,83p' .zshrc | strip; } > generator/catalogue/snippets/highlight/dim.zsh
sed -n '85,124p' .zshrc | strip > generator/catalogue/snippets/keys/terminfo.zsh
```

Write `generator/catalogue/snippets/history/basic.zsh`:
```zsh
HISTSIZE=10000
SAVEHIST=10000
HISTFILE=~/.zsh_history
setopt SHARE_HISTORY
setopt HIST_IGNORE_DUPS
setopt HIST_IGNORE_SPACE
```

Write `generator/catalogue/snippets/completion/basic.zsh`:
```zsh
zstyle ':completion:*' menu select
autoload -Uz compinit
compinit
```

Verify the extracted files are intact and valid zsh:
```bash
head -1 generator/templates/10-p10k-instant.zsh generator/templates/20-antidote.zsh | cat
grep -rn 'noka' generator/ || echo "no noka markers"
for f in $(find generator -name '*.zsh'); do zsh -n "$f" || echo "BAD: $f"; done
```
Expected: first lines are `# Enable Powerlevel10k instant prompt...` and `# Clone antidote if necessary.`, `no noka markers`, and no `BAD:` lines.

- [ ] **Step 7: Write the presets**

Write `generator/presets/modem7.json`:
```json
{
  "schema": 1,
  "name": "modem7",
  "desc": "modem7's own setup: p10k, docker/systemd tooling, 100k shared history",
  "theme": {"id": "p10k", "p10k_config": "repo"},
  "plugins": ["docker-completion", "omz-ansible", "omz-command-not-found", "omz-extract", "omz-git", "omz-gitfast", "omz-history", "omz-sudo", "omz-systemd", "omz-ubuntu", "you-should-use", "zsh-utils-completion", "zsh-utils-prompt", "zsh-utils-utility", "zsh-autosuggestions", "zsh-completions", "zsh-syntax-highlighting"],
  "aliases": {"groups": ["zsh", "docker"], "custom": {}},
  "env": {"DC_PROJECT_DIR": "/mnt/docker/HDA"},
  "options": {"history": "multi-session", "shell": ["autocd", "correct"], "completion": "styled", "extras": ["pipx"], "highlight": "dim", "keys": "terminfo"}
}
```

Write `generator/presets/minimal.json`:
```json
{
  "schema": 1,
  "name": "minimal",
  "desc": "Small and fast: Oh My Zsh default theme plus autosuggestions, completions, highlighting",
  "theme": {"id": "robbyrussell"},
  "plugins": ["zsh-autosuggestions", "zsh-completions", "zsh-syntax-highlighting"],
  "aliases": {"groups": ["zsh"], "custom": {}},
  "env": {},
  "options": {"history": "basic", "shell": [], "completion": "basic", "extras": [], "highlight": "dim", "keys": "terminfo"}
}
```

Write `generator/presets/developer.json`:
```json
{
  "schema": 1,
  "name": "developer",
  "desc": "Git, archives, docker completion, p10k prompt (configured on first run)",
  "theme": {"id": "p10k", "p10k_config": "wizard"},
  "plugins": ["docker-completion", "omz-extract", "omz-git", "omz-gitfast", "omz-sudo", "you-should-use", "zsh-autosuggestions", "zsh-completions", "zsh-syntax-highlighting"],
  "aliases": {"groups": ["zsh", "docker", "navigation"], "custom": {}},
  "env": {},
  "options": {"history": "multi-session", "shell": ["autocd"], "completion": "styled", "extras": ["pipx"], "highlight": "dim", "keys": "terminfo"}
}
```

Write `generator/presets/sysadmin.json`:
```json
{
  "schema": 1,
  "name": "sysadmin",
  "desc": "Servers: systemd, sudo, ansible, docker, safe rm/cp/mv, p10k prompt (configured on first run)",
  "theme": {"id": "p10k", "p10k_config": "wizard"},
  "plugins": ["docker-completion", "omz-ansible", "omz-command-not-found", "omz-extract", "omz-git", "omz-history", "omz-sudo", "omz-systemd", "zsh-autosuggestions", "zsh-completions", "zsh-syntax-highlighting"],
  "aliases": {"groups": ["zsh", "docker", "navigation", "safety"], "custom": {}},
  "env": {},
  "options": {"history": "multi-session", "shell": ["autocd", "correct"], "completion": "styled", "extras": ["pipx"], "highlight": "dim", "keys": "terminfo"}
}
```

- [ ] **Step 8: Run tests to verify they pass**

Run: `python3 -m pytest generator/tests/test_catalogue.py -q`
Expected: `6 passed`.

- [ ] **Step 9: Commit**

```bash
git add .gitignore generator
git commit -m "feat(generator): add catalogue, presets and loader"
```

---

### Task 2: Resolver, validator and renderer

**Files:**
- Create: `generator/resolve.py`, `generator/render.py`
- Create: `generator/tests/test_resolve.py`, `generator/tests/test_render.py`, `generator/tests/golden/*`

**Interfaces:**
- Consumes: `catalogue.load()`, `Catalogue` fields, `snippet_path`, `ALIAS_NAME_RE`, `ENV_NAME_RE`, `REPO_ROOT`; `version.VERSION`.
- Produces:
  - `resolve.available(entry: dict, which=shutil.which) -> bool` (True when every `needs_cmd` is found)
  - `resolve.resolve_plugins(cat, selected: list[str], theme_requires=()) -> list[dict]` (dependencies included, sorted by `(order, id)`, raises `ValueError` containing "conflict")
  - `resolve.validate_answers(cat, answers: dict) -> list[str]` (empty list means valid)
  - `render.HEADER_PREFIX = "# zshgen:"`, `render.header(version, answers) -> str` (one line ending in `\n`)
  - `render.render(cat, answers, version) -> dict[str, str]` mapping `".zshrc"`, `".zsh_plugins.txt"` and, for `p10k_config == "repo"`, `".p10k.zsh"` to file text; raises `ValueError("invalid answers:...")`.

- [ ] **Step 1: Write the failing resolver tests**

Write `generator/tests/test_resolve.py`:
```python
import copy
import dataclasses

import pytest

import catalogue
import resolve


@pytest.fixture(scope="module")
def cat():
    return catalogue.load()


def ids(entries):
    return [e["id"] for e in entries]


def test_requires_are_pulled_in_before_dependants(cat):
    assert ids(resolve.resolve_plugins(cat, ["omz-git"])) == ["omz-use", "omz-lib", "omz-git"]


def test_syntax_highlighting_sorts_last(cat):
    got = ids(resolve.resolve_plugins(cat, ["zsh-syntax-highlighting", "omz-git", "zsh-autosuggestions"]))
    assert got[-1] == "zsh-syntax-highlighting"


def test_duplicates_collapse(cat):
    assert ids(resolve.resolve_plugins(cat, ["omz-git", "omz-git"])).count("omz-git") == 1


def test_theme_requires_are_included(cat):
    assert ids(resolve.resolve_plugins(cat, [], theme_requires=["omz-lib"])) == ["omz-use", "omz-lib"]


def test_conflicts_raise(cat):
    plugins = copy.deepcopy(cat.plugins)
    plugins["omz-git"]["conflicts"] = ["omz-gitfast"]
    bad = dataclasses.replace(cat, plugins=plugins)
    with pytest.raises(ValueError, match="conflict"):
        resolve.resolve_plugins(bad, ["omz-git", "omz-gitfast"])


def test_available_checks_needs_cmd(cat):
    docker = cat.aliases["docker"]
    assert resolve.available(docker, lambda c: "/bin/" + c)
    assert not resolve.available(docker, lambda c: None)
    assert resolve.available(cat.aliases["zsh"], lambda c: None)


@pytest.mark.parametrize("name", ["modem7", "minimal", "developer", "sysadmin"])
def test_presets_are_valid(cat, name):
    assert resolve.validate_answers(cat, cat.presets[name]) == []


def _mutated(cat, fn):
    a = copy.deepcopy(cat.presets["minimal"])
    fn(a)
    return a


@pytest.mark.parametrize(
    "mutate, expected",
    [
        (lambda a: a.update(plugins=["nope"]), "unknown plugin"),
        (lambda a: a.update(theme={"id": "nope"}), "unknown theme"),
        (lambda a: a.update(theme={"id": "p10k"}), "p10k_config"),
        (lambda a: a.update(env={"bad-name": "x"}), "environment variable"),
        (lambda a: a["aliases"].update(groups=["compose-project"]), "needs environment variable"),
        (lambda a: a["aliases"].update(custom={"bad name": "x"}), "invalid alias name"),
        (lambda a: a["options"].update(history=["basic"]), "option history"),
        (lambda a: a["options"].update(nope="x"), "unknown option category"),
        (lambda a: a["options"].update(history="nope"), "unknown bundle"),
    ],
)
def test_invalid_answers_are_reported(cat, mutate, expected):
    errs = resolve.validate_answers(cat, _mutated(cat, mutate))
    assert any(expected in e for e in errs), errs
```

- [ ] **Step 2: Run to verify it fails**

Run: `python3 -m pytest generator/tests/test_resolve.py -q`
Expected: `ModuleNotFoundError: No module named 'resolve'`.

- [ ] **Step 3: Write `generator/resolve.py`**

```python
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
```

- [ ] **Step 4: Run resolver tests to verify they pass**

Run: `python3 -m pytest generator/tests/test_resolve.py -q`
Expected: all pass (about 22 tests).

- [ ] **Step 5: Write the failing renderer tests**

Write `generator/tests/test_render.py`:
```python
import copy
import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

import catalogue
import render
from version import VERSION

GOLDEN = Path(__file__).parent / "golden"
PRESETS = ["modem7", "minimal", "developer", "sysadmin"]
requires_zsh = pytest.mark.skipif(shutil.which("zsh") is None, reason="zsh not installed")


@pytest.fixture(scope="module")
def cat():
    return catalogue.load()


def _norm(line):
    return re.sub(r"\s+#\s.*$", "", line.strip()).strip()


def test_modem7_reproduces_current_zshrc(cat):
    out = render.render(cat, cat.presets["modem7"], VERSION)[".zshrc"]
    got = {_norm(line) for line in out.splitlines()}
    skipped = ("alias ", "export DC_PROJECT_DIR=")
    for raw in (catalogue.REPO_ROOT / ".zshrc").read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith(skipped):
            continue
        assert _norm(line) in got, f"missing from generated .zshrc: {line}"


def test_modem7_aliases_and_env(cat):
    out = render.render(cat, cat.presets["modem7"], VERSION)[".zshrc"]
    for name in ("zshconfig", "zshupdate", "dcprune", "dive"):
        assert re.search(rf"^alias {name}=", out, re.M), name
    assert "export DC_PROJECT_DIR=${DC_PROJECT_DIR:-/mnt/docker/HDA}" in out


def test_header_is_first_line_and_round_trips(cat):
    answers = cat.presets["minimal"]
    files = render.render(cat, answers, VERSION)
    for name in (".zshrc", ".zsh_plugins.txt"):
        first = files[name].splitlines()[0]
        assert first.startswith(render.HEADER_PREFIX)
        assert f"v{VERSION}" in first
        assert json.loads(first.split("answers=", 1)[1]) == answers


def test_instant_prompt_first_and_theme_source_last(cat):
    out = render.render(cat, cat.presets["modem7"], VERSION)[".zshrc"]
    assert out.index("p10k-instant-prompt") < out.index("antidote")
    assert out.rstrip().endswith("source ~/.p10k.zsh")


def test_minimal_plugins_file(cat):
    body = render.render(cat, cat.presets["minimal"], VERSION)[".zsh_plugins.txt"].splitlines()[1:]
    assert body == [
        "getantidote/use-omz",
        "ohmyzsh/ohmyzsh path:lib",
        "ohmyzsh/ohmyzsh path:themes/robbyrussell.zsh-theme",
        "zsh-users/zsh-autosuggestions",
        "zsh-users/zsh-completions",
        "zsh-users/zsh-syntax-highlighting",
    ]


def test_p10k_file_only_for_repo_config(cat):
    assert ".p10k.zsh" in render.render(cat, cat.presets["modem7"], VERSION)
    assert ".p10k.zsh" not in render.render(cat, cat.presets["developer"], VERSION)
    assert ".p10k.zsh" not in render.render(cat, cat.presets["minimal"], VERSION)
    repo_copy = (catalogue.REPO_ROOT / ".p10k.zsh").read_text()
    assert render.render(cat, cat.presets["modem7"], VERSION)[".p10k.zsh"] == repo_copy


def test_invalid_answers_raise(cat):
    bad = copy.deepcopy(cat.presets["minimal"])
    bad["plugins"] = ["nope"]
    with pytest.raises(ValueError, match="invalid answers"):
        render.render(cat, bad, VERSION)


@requires_zsh
def test_custom_alias_is_quoted_not_executed(cat, tmp_path):
    nasty = f"echo 'hi'; touch {tmp_path}/pwned"
    answers = copy.deepcopy(cat.presets["minimal"])
    answers["aliases"]["custom"] = {"x": nasty}
    out = render.render(cat, answers, VERSION)[".zshrc"]
    line = f"alias x={shlex.quote(nasty)}"
    assert line in out.splitlines()
    result = subprocess.run(["zsh", "-fc", line + "\nalias x"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert not (tmp_path / "pwned").exists()


@requires_zsh
@pytest.mark.parametrize("name", PRESETS)
def test_zsh_syntax_ok(cat, name, tmp_path):
    for fname, text in render.render(cat, cat.presets[name], VERSION).items():
        if fname not in (".zshrc", ".p10k.zsh"):
            continue
        path = tmp_path / f"{name}{fname}"
        path.write_text(text)
        result = subprocess.run(["zsh", "-n", str(path)], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("name", PRESETS)
def test_golden(cat, name):
    files = render.render(cat, cat.presets[name], VERSION)
    for fname in (".zshrc", ".zsh_plugins.txt"):
        path = GOLDEN / f"{name}{fname}"
        if os.environ.get("UPDATE_GOLDEN"):
            path.write_text(files[fname])
        assert path.read_text() == files[fname], f"{path} differs; rerun with UPDATE_GOLDEN=1 if intended"
```

- [ ] **Step 6: Run to verify it fails**

Run: `python3 -m pytest generator/tests/test_render.py -q`
Expected: `ModuleNotFoundError: No module named 'render'`.

- [ ] **Step 7: Write `generator/render.py`**

```python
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
```

- [ ] **Step 8: Run renderer tests (golden will fail first)**

Run: `python3 -m pytest generator/tests/test_render.py -q -k "not golden"`
Expected: all pass. If `test_modem7_reproduces_current_zshrc` reports a missing line, fix the snippet or template that should contain it (do not weaken the test).

- [ ] **Step 9: Generate and review the golden files**

```bash
UPDATE_GOLDEN=1 python3 -m pytest generator/tests/test_render.py -q -k golden
python3 -m pytest generator/tests -q
diff <(sed 1,2d generator/tests/golden/modem7.zshrc) <(sed 's/[[:space:]]*# noka:.*$//' .zshrc) | head -60
```
Expected: all tests pass. The `diff` shows only intended differences (header, the env block, alias quoting, the removed `noka` markers, and the `typeset -gA ZSH_HIGHLIGHT_STYLES` line). Read the diff; anything else is a bug.

- [ ] **Step 10: Commit**

```bash
git add generator
git commit -m "feat(generator): add resolver, validator and renderer with golden tests"
```

---

### Task 3: Installer (stage, check, diff, back up, restore)

**Files:**
- Create: `generator/install.py`, `generator/tests/test_install.py`

**Interfaces:**
- Consumes: `render.HEADER_PREFIX`.
- Produces:
  - `install.Change` dataclass: `name: str`, `path: Path`, `status: str` (`"new" | "same" | "update" | "foreign"`), `old: str | None`, `new: str`
  - `install.is_generated(text: str) -> bool`
  - `install.check_syntax(files: dict[str, str], zsh: str | None = None) -> list[str]` (error strings; empty is OK)
  - `install.classify(home: Path, files: dict[str, str]) -> list[Change]`
  - `install.diff_text(changes: list[Change]) -> str`
  - `install.apply(changes, backup_root: Path, now: datetime | None = None) -> Path | None` (backup dir, or `None` if nothing changed)
  - `install.latest_backup(backup_root: Path) -> Path | None`
  - `install.run_restore(backup_dir: Path) -> int`

- [ ] **Step 1: Write the failing tests**

Write `generator/tests/test_install.py`:
```python
import os
import shutil
from datetime import datetime

import pytest

import install

HDR = "# zshgen: v1.0.0 answers={}\n"
requires_zsh = pytest.mark.skipif(shutil.which("zsh") is None, reason="zsh not installed")


def files():
    return {".zshrc": HDR + "echo hi\n", ".zsh_plugins.txt": HDR + "zsh-users/zsh-autosuggestions\n"}


def test_classify_statuses(tmp_path):
    (tmp_path / ".zshrc").write_text(HDR + "old\n")
    (tmp_path / ".zsh_plugins.txt").write_text("hand written\n")
    by_name = {c.name: c for c in install.classify(tmp_path, files())}
    assert by_name[".zshrc"].status == "update"
    assert by_name[".zsh_plugins.txt"].status == "foreign"


def test_classify_new_and_same(tmp_path):
    (tmp_path / ".zshrc").write_text(files()[".zshrc"])
    by_name = {c.name: c for c in install.classify(tmp_path, files())}
    assert by_name[".zshrc"].status == "same"
    assert by_name[".zsh_plugins.txt"].status == "new"


def test_diff_text_shows_changes_and_summarises_new_files(tmp_path):
    (tmp_path / ".zshrc").write_text(HDR + "old\n")
    text = install.diff_text(install.classify(tmp_path, files()))
    assert "-old" in text and "+echo hi" in text
    assert ".zsh_plugins.txt: new file" in text


def test_apply_backs_up_installs_and_restores(tmp_path):
    home, bk = tmp_path / "home", tmp_path / "bk"
    home.mkdir()
    (home / ".zshrc").write_text("precious\n")
    changes = install.classify(home, files())
    backup = install.apply(changes, bk, now=datetime(2026, 1, 2, 3, 4, 5))
    assert (home / ".zshrc").read_text() == files()[".zshrc"]
    assert (backup / ".zshrc").read_text() == "precious\n"
    assert (backup / "restore.sh").is_file()
    assert install.latest_backup(bk) == backup
    assert install.run_restore(backup) == 0
    assert (home / ".zshrc").read_text() == "precious\n"
    assert not (home / ".zsh_plugins.txt").exists()


def test_apply_with_nothing_to_do_returns_none(tmp_path):
    for name, text in files().items():
        (tmp_path / name).write_text(text)
    assert install.apply(install.classify(tmp_path, files()), tmp_path / "bk") is None


def test_apply_leaves_no_temp_files(tmp_path):
    install.apply(install.classify(tmp_path, files()), tmp_path / "bk")
    assert sorted(p.name for p in tmp_path.iterdir() if p.name != "bk") == [".zsh_plugins.txt", ".zshrc"]


def test_symlinked_zshrc_is_restored_as_symlink(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    target = tmp_path / "managed_zshrc"
    target.write_text("managed\n")
    (home / ".zshrc").symlink_to(target)
    backup = install.apply(install.classify(home, files()), tmp_path / "bk")
    assert not (home / ".zshrc").is_symlink()
    assert target.read_text() == "managed\n"
    install.run_restore(backup)
    assert (home / ".zshrc").is_symlink()
    assert os.readlink(home / ".zshrc") == str(target)


def test_existing_file_mode_is_preserved(tmp_path):
    (tmp_path / ".zshrc").write_text(HDR + "old\n")
    os.chmod(tmp_path / ".zshrc", 0o600)
    install.apply(install.classify(tmp_path, files()), tmp_path / "bk")
    assert (tmp_path / ".zshrc").stat().st_mode & 0o777 == 0o600


@requires_zsh
def test_check_syntax_accepts_good_and_rejects_bad():
    assert install.check_syntax({".zshrc": "echo ok\n"}) == []
    errs = install.check_syntax({".zshrc": "if true; then\n"})
    assert errs and errs[0].startswith(".zshrc:")


def test_check_syntax_ignores_non_zsh_files():
    assert install.check_syntax({".zsh_plugins.txt": "if then ("}, zsh="/nonexistent") == []
```

- [ ] **Step 2: Run to verify it fails**

Run: `python3 -m pytest generator/tests/test_install.py -q`
Expected: `ModuleNotFoundError: No module named 'install'`.

- [ ] **Step 3: Write `generator/install.py`**

```python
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
```

- [ ] **Step 4: Run to verify it passes**

Run: `python3 -m pytest generator/tests/test_install.py -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add generator
git commit -m "feat(generator): add installer with diff, backup and restore"
```

---

### Task 4: Prerequisites, wizard and CLI

**Files:**
- Create: `generator/prereqs.py`, `generator/wizard.py`, `generator/zshgen.py`
- Create: `generator/tests/test_prereqs.py`, `generator/tests/test_wizard.py`, `generator/tests/test_cli.py`

**Interfaces:**
- Consumes: everything from Tasks 1-3 (`catalogue.load`, `resolve.available/validate_answers`, `render.render`, `install.*`, `version.VERSION`).
- Produces:
  - `prereqs.REQUIRED = ("zsh", "git")`; `parse_os_release(text) -> dict`; `read_os_release(path="/etc/os-release") -> dict`; `missing(which=shutil.which) -> list[str]`; `install_commands(osr: dict, pkgs: list[str]) -> list[list[str]] | None`; `ensure_linux(system=platform.system) -> None` (raises `SystemExit`)
  - `wizard.Prompter(input_fn=input, print_fn=print)` with `ask(prompt) -> str`, `yes_no(prompt, default=False) -> bool`, `text(prompt, default="") -> str`, `choose_one(title, options, default=None, allow_none=False) -> str | None`, `choose_many(title, options, defaults) -> list[str]`, `pairs(title, existing, name_re) -> dict`; `wizard.run_wizard(cat, p, preset=None, which=shutil.which) -> dict`
  - `zshgen.main(argv=None, *, prompter=None, which=shutil.which, osr=None) -> int`. Exit codes: 0 ok, 1 declined, 2 usage/validation/foreign-file refusal, 3 missing prerequisites, 4 syntax-check failure.
  - CLI flags: `--preset NAME`, `--yes`, `--dry-run`, `--home DIR`, `--backup-root DIR`, `--force`, `--restore [DIR]`, `--list-presets`, `--add-plugin ID` (repeatable), `--chsh`, `--version`.

- [ ] **Step 1: Write the failing prereqs tests**

Write `generator/tests/test_prereqs.py`:
```python
import pytest

import prereqs

UBUNTU = 'ID=ubuntu\nID_LIKE=debian\nNAME="Ubuntu"\n'


def test_parse_os_release_strips_quotes():
    osr = prereqs.parse_os_release('ID=linuxmint\nID_LIKE="ubuntu debian"\n# c\n')
    assert osr == {"ID": "linuxmint", "ID_LIKE": "ubuntu debian"}


def test_apt_commands():
    osr = prereqs.parse_os_release(UBUNTU)
    assert prereqs.install_commands(osr, ["zsh", "git"]) == [
        ["sudo", "apt-get", "update"],
        ["sudo", "apt-get", "install", "-y", "zsh", "git"],
    ]


def test_derivative_uses_id_like():
    osr = prereqs.parse_os_release('ID=linuxmint\nID_LIKE="ubuntu debian"\n')
    assert prereqs.install_commands(osr, ["zsh"])[0][:3] == ["sudo", "apt-get", "update"]


def test_dnf_and_pacman():
    assert prereqs.install_commands({"ID": "fedora"}, ["zsh"]) == [["sudo", "dnf", "install", "-y", "zsh"]]
    assert prereqs.install_commands({"ID": "arch"}, ["zsh"]) == [["sudo", "pacman", "-S", "--noconfirm", "zsh"]]


def test_unknown_distro_has_no_commands():
    assert prereqs.install_commands({"ID": "plan9"}, ["zsh"]) is None


def test_missing_reports_in_required_order():
    assert prereqs.missing(lambda c: None) == ["zsh", "git"]
    assert prereqs.missing(lambda c: "/bin/" + c) == []
    assert prereqs.missing(lambda c: None if c == "git" else "/bin/zsh") == ["git"]


def test_ensure_linux_rejects_other_systems():
    prereqs.ensure_linux(lambda: "Linux")
    with pytest.raises(SystemExit):
        prereqs.ensure_linux(lambda: "Darwin")
```

- [ ] **Step 2: Run to verify it fails, then write `generator/prereqs.py`**

Run: `python3 -m pytest generator/tests/test_prereqs.py -q`
Expected: `ModuleNotFoundError: No module named 'prereqs'`.

```python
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
```

Run: `python3 -m pytest generator/tests/test_prereqs.py -q` → all pass.

- [ ] **Step 3: Write the failing wizard tests**

Write `generator/tests/test_wizard.py`:
```python
import pytest

import catalogue
import resolve
import wizard
from catalogue import ALIAS_NAME_RE


@pytest.fixture(scope="module")
def cat():
    return catalogue.load()


def scripted(*answers):
    it = iter(answers)
    said = []
    return wizard.Prompter(input_fn=lambda _p: next(it, ""), print_fn=said.append), said


OPTS = [("a", "A"), ("b", "B"), ("c", "C")]
ALL = lambda c: "/usr/bin/" + c  # noqa: E731


def test_choose_one_by_number_id_and_default():
    assert scripted("2")[0].choose_one("t", OPTS, default="a") == "b"
    assert scripted("c")[0].choose_one("t", OPTS, default="a") == "c"
    assert scripted("")[0].choose_one("t", OPTS, default="a") == "a"


def test_choose_one_reprompts_on_invalid_and_supports_none():
    p, said = scripted("9", "x", "1")
    assert p.choose_one("t", OPTS) == "a"
    assert any("Not a valid choice" in s for s in said)
    assert scripted("none")[0].choose_one("t", OPTS, default="a", allow_none=True) is None
    assert scripted("")[0].choose_one("t", OPTS, allow_none=True) is None


def test_choose_many_numbers_ids_none_and_default():
    assert scripted("1, c")[0].choose_many("t", OPTS, {"b"}) == ["a", "c"]
    assert scripted("none")[0].choose_many("t", OPTS, {"b"}) == []
    assert scripted("")[0].choose_many("t", OPTS, {"b", "c"}) == ["b", "c"]
    p, said = scripted("zzz", "2")
    assert p.choose_many("t", OPTS, set()) == ["b"]
    assert any("Not a valid choice" in s for s in said)


def test_pairs_validates_names():
    p, said = scripted("bad name=x", "no-equals", "ll=ls -l", "")
    assert p.pairs("t", {"keep": "1"}, ALIAS_NAME_RE) == {"keep": "1", "ll": "ls -l"}
    assert len([s for s in said if "Use name=value" in s or "Invalid name" in s]) == 2


def test_yes_no_defaults_and_answers():
    assert scripted("")[0].yes_no("q", default=True) is True
    assert scripted("")[0].yes_no("q", default=False) is False
    assert scripted("y")[0].yes_no("q") is True
    assert scripted("maybe", "n")[0].yes_no("q", default=True) is False


def test_run_wizard_custom_selection_is_valid(cat):
    p, _ = scripted(
        "custom",                           # preset
        "none",                             # theme
        "omz-git, zsh-syntax-highlighting", # plugins
        "zsh",                              # alias groups
        "ll=ls -l", "",                     # custom aliases
        "FOO=bar", "",                      # env
        "basic",                            # history
        "none",                             # shell
        "",                                 # completion (keeps preset default)
        "none",                             # extras
        "none",                             # highlight
        "",                                 # keys
    )
    a = wizard.run_wizard(cat, p, which=ALL)
    assert a["name"] == "custom"
    assert a["theme"] == {"id": "none"}
    assert a["plugins"] == ["omz-git", "zsh-syntax-highlighting"]
    assert a["aliases"] == {"groups": ["zsh"], "custom": {"ll": "ls -l"}}
    assert a["env"] == {"FOO": "bar"}
    assert a["options"]["history"] == "basic"
    assert a["options"]["highlight"] is None
    assert resolve.validate_answers(cat, a) == []


def test_run_wizard_asks_for_needed_env_and_keeps_repo_p10k(cat):
    p, _ = scripted("", "", "docker, compose-project", "/srv/compose")
    a = wizard.run_wizard(cat, p, preset="modem7", which=ALL)
    assert a["theme"] == {"id": "p10k", "p10k_config": "repo"}
    assert a["env"]["DC_PROJECT_DIR"] == "/srv/compose"
    assert "compose-project" in a["aliases"]["groups"]
    assert resolve.validate_answers(cat, a) == []


def test_run_wizard_hides_unavailable_alias_groups(cat):
    no_docker = lambda c: None if c == "docker" else "/usr/bin/" + c  # noqa: E731
    p, said = scripted()
    a = wizard.run_wizard(cat, p, preset="modem7", which=no_docker)
    listing = "\n".join(said)
    assert "compose-project:" not in listing
    assert "docker" not in a["aliases"]["groups"]
```

- [ ] **Step 4: Run to verify it fails, then write `generator/wizard.py`**

Run: `python3 -m pytest generator/tests/test_wizard.py -q`
Expected: `ModuleNotFoundError: No module named 'wizard'`.

```python
"""Interactive prompts that turn a preset into a customised answer set."""
from __future__ import annotations

import copy
import re
import shutil

from catalogue import ALIAS_NAME_RE, ENV_NAME_RE
from resolve import available


class Prompter:
    def __init__(self, input_fn=input, print_fn=print):
        self._input = input_fn
        self.say = print_fn

    def ask(self, prompt: str) -> str:
        try:
            return self._input(prompt).strip()
        except EOFError:
            return ""

    def yes_no(self, prompt: str, default: bool = False) -> bool:
        suffix = " [Y/n] " if default else " [y/N] "
        while True:
            answer = self.ask(prompt + suffix).lower()
            if not answer:
                return default
            if answer in ("y", "yes"):
                return True
            if answer in ("n", "no"):
                return False
            self.say("Please answer y or n.")

    def text(self, prompt: str, default: str = "") -> str:
        answer = self.ask(f"{prompt} [{default}] " if default else f"{prompt} ")
        return answer or default

    def choose_one(self, title, options, default=None, allow_none=False):
        ids = [oid for oid, _ in options]
        while True:
            self.say(f"\n{title}")
            for i, (oid, label) in enumerate(options, 1):
                self.say(f" {'*' if oid == default else ' '}{i}) {label}")
            if allow_none:
                self.say("  0) none")
            answer = self.ask("Choice (Enter keeps *): ")
            if not answer:
                if default is not None or allow_none:
                    return default
                self.say("Please choose one.")
                continue
            if allow_none and answer in ("0", "none"):
                return None
            if answer.isdigit() and 1 <= int(answer) <= len(ids):
                return ids[int(answer) - 1]
            if answer in ids:
                return answer
            self.say(f"Not a valid choice: {answer}")

    def choose_many(self, title, options, defaults):
        ids = [oid for oid, _ in options]
        while True:
            self.say(f"\n{title}")
            for i, (oid, label) in enumerate(options, 1):
                self.say(f" [{'x' if oid in defaults else ' '}] {i}) {label}")
            answer = self.ask("Numbers or ids, comma-separated, replaces the list ('none' for nothing, Enter keeps [x]): ")
            if not answer:
                return [oid for oid in ids if oid in defaults]
            if answer == "none":
                return []
            picked, ok = set(), True
            for token in re.split(r"[,\s]+", answer):
                if not token:
                    continue
                if token.isdigit() and 1 <= int(token) <= len(ids):
                    picked.add(ids[int(token) - 1])
                elif token in ids:
                    picked.add(token)
                else:
                    self.say(f"Not a valid choice: {token}")
                    ok = False
                    break
            if ok:
                return [oid for oid in ids if oid in picked]

    def pairs(self, title, existing, name_re):
        out = dict(existing)
        self.say(f"\n{title} (name=value, Enter to finish)")
        while True:
            answer = self.ask("> ")
            if not answer:
                return out
            if "=" not in answer:
                self.say("Use name=value")
                continue
            name, value = answer.split("=", 1)
            name = name.strip()
            if not name_re.fullmatch(name):
                self.say(f"Invalid name: {name!r}")
                continue
            out[name] = value.strip()


def _label(entry: dict, which) -> str:
    text = f"{entry['id']}: {entry['desc']}"
    absent = [c for c in entry.get("needs_cmd", []) if not which(c)]
    return text + (f" (needs {', '.join(absent)}, not found)" if absent else "")


def run_wizard(cat, p: Prompter, preset=None, which=shutil.which) -> dict:
    if preset is None:
        options = [(n, f"{n}: {pr['desc']}") for n, pr in cat.presets.items()]
        options.append(("custom", "custom: start from a minimal base and choose everything"))
        preset = p.choose_one("Start from a preset", options, default="minimal")
    base = "minimal" if preset == "custom" else preset
    if base not in cat.presets:
        raise KeyError(f"unknown preset {preset!r}")
    a = copy.deepcopy(cat.presets[base])
    a["name"] = preset
    if preset == "custom":
        a["desc"] = "Custom selection"

    old_theme = a["theme"]
    tid = p.choose_one(
        "Prompt theme",
        [(t, f"{t}: {e['desc']}") for t, e in cat.themes.items()],
        default=old_theme["id"],
    )
    theme = {"id": tid}
    if cat.themes[tid].get("p10k"):
        keep_repo = old_theme.get("id") == "p10k" and old_theme.get("p10k_config") == "repo"
        theme["p10k_config"] = "repo" if keep_repo else "wizard"
    a["theme"] = theme

    visible = [e for e in cat.plugins.values() if not e.get("hidden")]
    defaults = {e["id"] for e in visible if e["id"] in a["plugins"] and available(e, which)}
    a["plugins"] = p.choose_many("Plugins", [(e["id"], _label(e, which)) for e in visible], defaults)

    groups = [g for g in cat.aliases.values() if available(g, which)]
    shown = {g["id"] for g in groups}
    chosen = p.choose_many(
        "Alias groups",
        [(g["id"], f"{g['id']}: {g['desc']}") for g in groups],
        set(a["aliases"].get("groups", [])) & shown,
    )
    env = dict(a.get("env", {}))
    for gid in chosen:
        for var in cat.aliases[gid].get("needs_env", []):
            env[var] = p.text(f"Value for {var} (used by the {gid} aliases)", env.get(var, ""))
    custom = p.pairs("Custom aliases", a["aliases"].get("custom", {}), ALIAS_NAME_RE)
    a["aliases"] = {"groups": chosen, "custom": custom}
    a["env"] = p.pairs("Extra environment variables", env, ENV_NAME_RE)

    options = dict(a.get("options", {}))
    for cname, spec in sorted(cat.options.items(), key=lambda kv: kv[1]["order"]):
        choices = [(b["id"], f"{b['id']}: {b['desc']}") for b in spec["bundles"]]
        if spec["multi"]:
            options[cname] = p.choose_many(spec["title"], choices, set(options.get(cname, [])))
        else:
            options[cname] = p.choose_one(spec["title"], choices, default=options.get(cname), allow_none=True)
    a["options"] = options
    return a
```

Run: `python3 -m pytest generator/tests/test_wizard.py -q` → all pass.

- [ ] **Step 5: Write the failing CLI tests**

Write `generator/tests/test_cli.py`:
```python
import shutil

import pytest

import zshgen
from wizard import Prompter

requires_zsh = pytest.mark.skipif(shutil.which("zsh") is None, reason="zsh not installed")
ALL = lambda c: "/usr/bin/" + c  # noqa: E731
NONE = lambda c: None  # noqa: E731


def run(tmp_path, *extra, prompter=None, which=ALL):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    argv = [*extra, "--home", str(home), "--backup-root", str(tmp_path / "bk")]
    return zshgen.main(argv, prompter=prompter, which=which, osr={"ID": "ubuntu"}), home


@pytest.fixture(autouse=True)
def _shell(monkeypatch):
    monkeypatch.setenv("SHELL", "/usr/bin/zsh")


@requires_zsh
def test_yes_installs_preset(tmp_path):
    rc, home = run(tmp_path, "--preset", "minimal", "--yes")
    assert rc == 0
    assert (home / ".zshrc").read_text().startswith("# zshgen:")
    assert "zsh-users/zsh-autosuggestions" in (home / ".zsh_plugins.txt").read_text()


@requires_zsh
def test_dry_run_writes_nothing(tmp_path, capsys):
    rc, home = run(tmp_path, "--preset", "minimal", "--yes", "--dry-run")
    assert rc == 0
    assert not (home / ".zshrc").exists()
    assert ".zshrc: new file" in capsys.readouterr().out


def test_yes_requires_preset(tmp_path):
    assert run(tmp_path, "--yes")[0] == 2


def test_unknown_preset_is_rejected(tmp_path):
    assert run(tmp_path, "--preset", "nope", "--yes")[0] == 2


def test_missing_prereqs_abort_before_touching_files(tmp_path):
    rc, home = run(tmp_path, "--preset", "minimal", "--yes", which=NONE)
    assert rc == 3
    assert not (home / ".zshrc").exists()


@requires_zsh
def test_foreign_file_blocks_then_force_backs_up_and_restore_works(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".zshrc").write_text("mine\n")
    rc, _ = run(tmp_path, "--preset", "minimal", "--yes")
    assert rc == 2
    assert (home / ".zshrc").read_text() == "mine\n"
    rc, _ = run(tmp_path, "--preset", "minimal", "--yes", "--force")
    assert rc == 0
    assert (home / ".zshrc").read_text().startswith("# zshgen:")
    rc, _ = run(tmp_path, "--restore")
    assert rc == 0
    assert (home / ".zshrc").read_text() == "mine\n"


@requires_zsh
def test_add_plugin_extends_preset(tmp_path):
    rc, home = run(tmp_path, "--preset", "minimal", "--add-plugin", "omz-git", "--yes")
    assert rc == 0
    assert "ohmyzsh/ohmyzsh path:plugins/git" in (home / ".zsh_plugins.txt").read_text()
    assert run(tmp_path, "--preset", "minimal", "--add-plugin", "nope", "--yes")[0] == 2


def test_list_presets(tmp_path, capsys):
    assert run(tmp_path, "--list-presets")[0] == 0
    out = capsys.readouterr().out
    assert "modem7" in out and "minimal" in out


@requires_zsh
def test_interactive_defaults_match_non_interactive_output(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    p = Prompter(input_fn=lambda _p: "", print_fn=lambda _s: None)
    rc, home = run(tmp_path / "a", "--preset", "minimal", prompter=p)
    assert rc == 0
    rc2, home2 = run(tmp_path / "b", "--preset", "minimal", "--yes")
    assert rc2 == 0
    body = lambda h: (h / ".zshrc").read_text().split("\n", 1)[1]  # noqa: E731
    assert body(home) == body(home2)


@requires_zsh
def test_interactive_decline_installs_nothing(tmp_path):
    answers = iter([""] * 11 + ["n"])
    p = Prompter(input_fn=lambda _p: next(answers, ""), print_fn=lambda _s: None)
    rc, home = run(tmp_path, "--preset", "minimal", prompter=p)
    assert rc == 1
    assert not (home / ".zshrc").exists()
```

- [ ] **Step 6: Run to verify it fails, then write `generator/zshgen.py`**

Run: `python3 -m pytest generator/tests/test_cli.py -q`
Expected: `ModuleNotFoundError: No module named 'zshgen'`.

```python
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
```

- [ ] **Step 7: Run all tests**

Run: `python3 -m pytest generator/tests -q`
Expected: all pass. The interactive-defaults test asserts that an all-Enter wizard run produces the same `.zshrc` body as `--yes`, ignoring the header line.

- [ ] **Step 8: Manual smoke run in a throwaway home**

```bash
SMOKE="$(mktemp -d)" && python3 generator/zshgen.py --preset minimal --yes --home "$SMOKE" --backup-root "$SMOKE/bk" --dry-run && rm -rf "$SMOKE"
```
Expected: summary, `...: new file (N lines)` for both files, exit 0, nothing written.

- [ ] **Step 9: Commit**

```bash
git add generator
git commit -m "feat(generator): add prerequisites check, wizard and CLI"
```

---

### Task 5: `install.sh` stub and `.zshenv` wrapper

**Files:**
- Create: `install.sh`, `generator/tests/test_install_sh.py`
- Modify: `.zshenv` (full rewrite below)

**Interfaces:**
- Consumes: `generator/zshgen.py` CLI flags (`--preset`, `--add-plugin`, `--yes`, `--force`).
- Produces: `install.sh [zshgen args...]` using env `ZSHGEN_REPO` (default `modem7/dotfiles`) and `ZSHGEN_REF` (default `v1.0.0`).

- [ ] **Step 1: Write the failing test**

Write `generator/tests/test_install_sh.py`:
```python
import subprocess

import catalogue

SCRIPT = catalogue.REPO_ROOT / "install.sh"


def test_install_sh_is_valid_posix_sh():
    assert subprocess.run(["sh", "-n", str(SCRIPT)]).returncode == 0


def test_install_sh_pins_a_release_tag_not_master():
    text = SCRIPT.read_text()
    assert 'ZSHGEN_REF="${ZSHGEN_REF:-v1.0.0}"' in text
    assert "master" not in text.split("ZSHGEN_REF=", 1)[1].splitlines()[0]


def test_install_sh_refuses_non_linux_and_missing_python():
    text = SCRIPT.read_text()
    assert "Linux only" in text
    assert "python3" in text
```

- [ ] **Step 2: Run to verify it fails**

Run: `python3 -m pytest generator/tests/test_install_sh.py -q`
Expected: FAIL (`install.sh` does not exist).

- [ ] **Step 3: Write `install.sh`**

```sh
#!/bin/sh
# zshgen installer stub: downloads a pinned release of the generator and runs it.
#   sh -c "$(wget -qO- https://raw.githubusercontent.com/modem7/dotfiles/v1.0.0/install.sh)"
# Extra arguments are passed to zshgen (for example: --preset minimal --yes).
set -eu

ZSHGEN_REPO="${ZSHGEN_REPO:-modem7/dotfiles}"
ZSHGEN_REF="${ZSHGEN_REF:-v1.0.0}"

die() {
  printf 'zshgen: %s\n' "$*" >&2
  exit 1
}

[ "$(uname -s)" = "Linux" ] || die "Linux only."
command -v python3 >/dev/null 2>&1 || die "python3 is required (e.g. sudo apt-get install -y python3)."
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || die "python3 3.9 or newer is required."
command -v tar >/dev/null 2>&1 || die "tar is required."

if command -v wget >/dev/null 2>&1; then
  fetch() { wget -q -O - "$1"; }
elif command -v curl >/dev/null 2>&1; then
  fetch() { curl -fsSL "$1"; }
else
  die "wget or curl is required."
fi

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT INT TERM

url="https://github.com/${ZSHGEN_REPO}/archive/${ZSHGEN_REF}.tar.gz"
fetch "$url" | tar -xz -C "$tmp" --strip-components=1 || die "download failed: $url"
[ -f "$tmp/generator/zshgen.py" ] || die "archive ${ZSHGEN_REF} does not contain the generator."

# When piped (curl | sh) stdin is not a terminal; reconnect it so the wizard can prompt.
if [ ! -t 0 ] && (: </dev/tty) 2>/dev/null; then
  exec </dev/tty
fi

python3 "$tmp/generator/zshgen.py" "$@"
```

```bash
chmod +x install.sh
python3 -m pytest generator/tests/test_install_sh.py -q
```
Expected: 3 passed.

- [ ] **Step 4: Rewrite `.zshenv` as a thin wrapper**

Keep step 0 (prerequisites), WakaTime CLI install, bash-history merge, `chsh` and the sentinel. Replace the dotfile fetch and the `sed` plugin-enable with a call to `install.sh`. Write the whole file:

```zsh
# One-shot bootstrap — runs once on first zsh login, then self-disables.
# Usage: drop this file as ~/.zshenv on a new machine (after installing zsh).
# It generates .zshrc, .zsh_plugins.txt and .p10k.zsh with zshgen (the modem7
# preset, plus the WakaTime plugin), installs WakaTime, merges bash history,
# then leaves a sentinel so it never runs again. To build your own config,
# run install.sh without --yes instead (see README: "Generate your own").
#
# Existing ~/.zshrc etc. that zshgen did not create are NOT replaced; re-run
# with ZSHGEN_FORCE=1 to back them up and replace them.
#
# NOTE: WakaTime API key is NOT included here — set it manually in ~/.wakatime.cfg
# after first login.

_BOOTSTRAP_SENTINEL="$HOME/.zshenv_bootstrapped"

if [[ ! -f "$_BOOTSTRAP_SENTINEL" ]]; then
  echo "=== Bootstrap: starting zsh setup ==="

  # 0. Check prerequisites
  echo ">>> Checking prerequisites..."
  _missing=()
  for _cmd in zsh git python3 wget; do
    if ! command -v "$_cmd" &>/dev/null; then
      _missing+=("$_cmd")
    fi
  done
  if [[ ${#_missing[@]} -gt 0 ]]; then
    echo ">>> Missing required packages: ${_missing[*]}"
    if command -v apt-get &>/dev/null; then
      if read -q "?>>> Install them now with sudo apt-get? [y/N] "; then
        echo
        # noka: ZC1047 — intentional interactive sudo for this opt-in prereq install prompt
        if sudo apt-get update && sudo apt-get install -y "${_missing[@]}"; then
          echo ">>> Installed missing packages."
        else
          echo "ERROR: Failed to install missing packages automatically."
          echo "       Install manually: sudo apt-get install -y ${_missing[*]}"
          return 1
        fi
      else
        echo
        echo "ERROR: Missing required packages: ${_missing[*]}"
        echo "       Install manually: sudo apt-get install -y ${_missing[*]}"
        return 1
      fi
    else
      echo "ERROR: Missing required packages: ${_missing[*]}"
      echo "       Please install them and try again:"
      echo "       sudo apt-get install -y ${_missing[*]}"
      return 1
    fi
  fi
  echo ">>> Prerequisites OK"

  # 1. Generate dotfiles with zshgen (backs up anything it replaces)
  echo ">>> Generating dotfiles..."
  _zshgen_ref="${ZSHGEN_REF:-v1.0.0}"
  _zshgen_sh="$(mktemp)"
  if ! wget -q -O "$_zshgen_sh" "https://raw.githubusercontent.com/modem7/dotfiles/${_zshgen_ref}/install.sh" || [[ ! -s "$_zshgen_sh" ]]; then
    echo "ERROR: Failed to download install.sh (${_zshgen_ref}) — aborting bootstrap"
    rm -f "$_zshgen_sh"  # noka: ZC1059 — mktemp result, set just above
    return 1
  fi
  if ! ZSHGEN_REF="$_zshgen_ref" sh "$_zshgen_sh" --preset modem7 --add-plugin wakatime --yes ${ZSHGEN_FORCE:+--force}; then
    echo "ERROR: zshgen failed — aborting bootstrap (safe to retry)"
    rm -f "$_zshgen_sh"  # noka: ZC1059 — mktemp result, set just above
    return 1
  fi
  rm -f "$_zshgen_sh"  # noka: ZC1059 — mktemp result, set just above

  # 2. Install WakaTime CLI
  echo ">>> Installing WakaTime..."
  python3 -c "$(wget -q -O - https://raw.githubusercontent.com/wakatime/vim-wakatime/master/scripts/install_cli.py)"

  # 3. Merge bash history into zsh history
  echo ">>> Merging bash history..."
  if [[ -f ~/.bash_history ]]; then
    sort ~/.bash_history | uniq | awk '{print ": :0:;"$0}' >> ~/.zsh_history
  fi

  # 4. Set zsh as default shell
  echo ">>> Setting zsh as default shell..."
  if [[ "$SHELL" != "$(which zsh)" ]]; then
    if chsh -s "$(which zsh)"; then
      echo "    Default shell changed to zsh — takes effect on next login."
    else
      echo "    Could not change shell automatically."
      echo "    Run manually: chsh -s \$(which zsh)"
    fi
  else
    echo "    zsh is already the default shell."
  fi

  # 5. Mark bootstrap as complete
  touch "$_BOOTSTRAP_SENTINEL"
  echo "=== Bootstrap complete! ==="
  echo "    Remember to add your WakaTime API key to ~/.wakatime.cfg"
  echo "    Log off and back on (or run: exec zsh) to load your new config."
fi
```

- [ ] **Step 5: Verify the wrapper parses and its pieces work**

```bash
zsh -n .zshenv && echo "zshenv syntax OK"
SMOKE="$(mktemp -d)" && python3 generator/zshgen.py --preset modem7 --add-plugin wakatime --yes --home "$SMOKE" --backup-root "$SMOKE/bk" && grep -c wakatime "$SMOKE/.zsh_plugins.txt" && rm -rf "$SMOKE"
```
Expected: `zshenv syntax OK`, install succeeds, grep prints `1`. (`zshellcheck` is not installed locally; CI's Lint workflow checks `.zshenv`. Fix any finding it raises in the PR.)

- [ ] **Step 6: Commit**

```bash
git add install.sh .zshenv generator
git commit -m "feat: add install.sh stub and make .zshenv a thin zshgen wrapper"
```

---

### Task 6: CI, docs and plugin-table integration

**Files:**
- Create: `.github/workflows/generator.yml`, `generator/tests/smoke.sh`
- Modify: `scripts/update_plugins_readme.py`, `.github/workflows/update-readme.yml`, `README.md`, `docs/superpowers/specs/2026-12-14-zsh-config-generator-design.md`

**Interfaces:**
- Consumes: `generator/catalogue/plugins.json` (`line`, `desc`).

- [ ] **Step 1: Smoke script**

Write `generator/tests/smoke.sh`:
```sh
#!/bin/sh
# Runs inside a fresh debian/ubuntu container: generate the minimal preset and start zsh.
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq zsh git python3 wget ca-certificates >/dev/null
useradd -m tester
su - tester -c 'PYTHONDONTWRITEBYTECODE=1 python3 /src/generator/zshgen.py --preset minimal --yes && zsh -ic exit'
```

```bash
chmod +x generator/tests/smoke.sh
sh -n generator/tests/smoke.sh && echo OK
```

- [ ] **Step 2: CI workflow**

Write `.github/workflows/generator.yml` (action versions match the existing workflows; Renovate keeps them current):
```yaml
name: Generator

on:
  push:
    branches: [master]
    paths: ["generator/**", "install.sh", ".zshrc", ".p10k.zsh", ".zsh_plugins.txt", ".github/workflows/generator.yml"]
  pull_request:
    paths: ["generator/**", "install.sh", ".zshrc", ".p10k.zsh", ".zsh_plugins.txt", ".github/workflows/generator.yml"]

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    strategy:
      matrix:
        python-version: ["3.9", "3.14"]
    steps:
      - uses: actions/checkout@v7.0.1

      - uses: actions/setup-python@v7.1.0
        with:
          python-version: ${{ matrix.python-version }}

      - name: Install zsh
        run: sudo apt-get update && sudo apt-get install -y zsh

      - name: Install pytest
        run: python3 -m pip install pytest

      - name: Run tests
        run: python3 -m pytest generator/tests -q

  smoke:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    strategy:
      matrix:
        image: ["ubuntu:24.04", "debian:12"]
    steps:
      - uses: actions/checkout@v7.0.1

      - name: Generate and start zsh in ${{ matrix.image }}
        run: docker run --rm -v "$PWD:/src:ro" "${{ matrix.image }}" sh /src/generator/tests/smoke.sh
```

```bash
python3 -c "import yaml,sys; yaml.safe_load(open('.github/workflows/generator.yml'))" 2>/dev/null && echo "yaml OK" || echo "pyyaml not installed; check the file by eye"
```

- [ ] **Step 3: Run the smoke test locally if Docker is available**

```bash
docker run --rm -v "$PWD:/src:ro" ubuntu:24.04 sh /src/generator/tests/smoke.sh
```
Expected: exit 0, no zsh errors. This also confirms the `robbyrussell.zsh-theme` antidote path works; if antidote cannot load it, fix the `line` in `themes.json` (and the `agnoster` line) and regenerate golden files. Clean up afterwards: `docker image rm ubuntu:24.04` only if you pulled it for this and it was not present before; otherwise leave it.

- [ ] **Step 4: Make the plugins table read descriptions from the catalogue**

In `scripts/update_plugins_readme.py`, add after `load_cache`:
```python
CATALOGUE_FILE = REPO_ROOT / "generator" / "catalogue" / "plugins.json"


def load_catalogue_descriptions() -> dict[str, str]:
    """Descriptions maintained in the generator catalogue win over the cache."""
    if not CATALOGUE_FILE.exists():
        return {}
    return {e["line"]: e["desc"] for e in json.loads(CATALOGUE_FILE.read_text()) if e.get("desc")}
```
and change `main()`:
```python
    cache = {**load_cache(), **load_catalogue_descriptions()}
```
(replacing `cache = load_cache()`). Then in `.github/workflows/update-readme.yml` add `- generator/catalogue/plugins.json` to `paths:`.

Verify the table is unchanged by this switch:
```bash
python3 scripts/update_plugins_readme.py && git diff --stat README.md scripts/plugin_descriptions.json
```
Expected: `README.md already up to date.` (or, if the existing table differs only in the WakaTime and `belak/zsh-utils path:prompt` rows because the old cache lacked them, review that diff and keep it). `scripts/plugin_descriptions.json` should change only by gaining catalogue descriptions it did not have.

- [ ] **Step 5: README**

In `README.md`, replace the intro sentence under `# dotfiles`'s badges and add a section. After the existing "Personal zsh configuration..." paragraph add:
```markdown
> **Want your own?** The repo includes `zshgen`, an interactive generator that builds a zsh + Oh My Zsh config from presets and options. See [Generate your own](#generate-your-own).
```
Add this section before `## Bootstrap`:
```markdown
## Generate your own

`zshgen` asks which plugins, prompt theme, aliases and shell options you want, shows a diff against your existing files, backs them up, then installs. Linux only; needs `python3` (3.9+), `zsh` and `git`.

```bash
sh -c "$(wget -qO- https://raw.githubusercontent.com/modem7/dotfiles/v1.0.0/install.sh)"
```

Or from a clone: `python3 generator/zshgen.py`.

| Option | Purpose |
|---|---|
| `--preset NAME` | Start from `modem7`, `minimal`, `developer`, `sysadmin` (see `--list-presets`) |
| `--yes` | No prompts; use the preset as is (needs `--preset`) |
| `--dry-run` | Show the diff and stop |
| `--add-plugin ID` | Also enable a catalogue plugin (repeatable) |
| `--force` | Replace existing files zshgen did not create (they are backed up first) |
| `--restore` | Undo the last install from `~/.zshgen-backup/<timestamp>/` |
| `--chsh` | Make zsh your default shell |

Existing files are never replaced without a backup, and the generated `.zshrc` is checked with `zsh -n` before anything is written. To add your own plugin, alias group or option, edit the JSON in `generator/catalogue/` (plugins and aliases) or add a snippet under `generator/catalogue/snippets/`; see `generator/tests` for the checks every entry must pass.
```
In the `## Bootstrap` section, replace steps 1 and 5's wording to match the wrapper: step 2 becomes "Run `zshgen --preset modem7` (with the WakaTime plugin), which backs up and replaces nothing it did not create". In the Files table add rows `install.sh` (curl-able zshgen stub) and `generator/` (the generator, catalogue and tests).

- [ ] **Step 6: Amend the spec to match what was built**

Append to `docs/superpowers/specs/2026-12-14-zsh-config-generator-design.md`:
```markdown
## Implementation notes (deviations from the design above)

- Python floor is 3.9; modules are flat in `generator/` (`catalogue`, `resolve`, `render`, `install`, `prereqs`, `wizard`, `zshgen`) instead of a single `zshgen.py`.
- Option bundles are snippet files under `generator/catalogue/snippets/<category>/<bundle>.zsh`, not inline JSON. Only two static templates exist (`10-p10k-instant.zsh`, `20-antidote.zsh`); there is no placeholder substitution.
- `needs_cmd` hides an alias group when the command is absent. For plugins it only annotates the entry and removes it from the defaults.
- Extra CLI flags: `--force`, `--add-plugin`, `--chsh`, `--list-presets`, `--restore`. Without `--force` a file that zshgen did not create makes `--yes` runs exit 2.
- CI lives in a new `.github/workflows/generator.yml` rather than `lint.yml`.
- `scripts/update_plugins_readme.py` takes descriptions from the catalogue first, then its cache.
```

- [ ] **Step 7: Full verification**

```bash
python3 -m pytest generator/tests -q
git status -sb
```
Expected: all tests pass; only intended files changed.

- [ ] **Step 8: Commit, push the branch and open the PR**

```bash
git add -A
git commit -m "ci,docs: add generator workflow, README section and catalogue-backed plugins table"
git push -u origin feat/zsh-config-generator-spec
```
Write the PR body to the scratchpad with the Write tool (summary of the generator, the `modem7` preset staying byte-for-byte equivalent in behaviour, the new `.zshenv` wrapper, and "after merge: tag `v1.0.0` so the pinned `install.sh` default resolves"; no attribution footer), then:
```bash
gh pr create --repo modem7/dotfiles --base master --title "Add zshgen: interactive zsh/omz config generator" --body-file <scratchpad>/pr-body.md
```
The default `ZSHGEN_REF` is `v1.0.0`, which only exists once the user tags a release after merge; until then `ZSHGEN_REF=master` works for testing. Tagging is the user's call, so ask before running it.

---

## Self-Review

**Spec coverage:** layout and flow (Tasks 1, 4); catalogue with `requires`/`conflicts`/`order`/`needs_cmd`/presets (Tasks 1-2); rendering order, `shlex.quote`, header with answers, p10k `repo`/`wizard` split, `modem7` acceptance test (Task 2); `zsh -n` before install, backup + `restore.sh` + `--restore`, foreign-file default-no, prerequisite abort, opt-in `chsh`, apt/dnf/pacman offers (Tasks 3-4); pytest, golden files, `zsh -n` in CI, Docker ubuntu/debian smoke (Tasks 2, 6); `.zshenv` wrapper, README section, plugins table from catalogue, pinned tag `install.sh` (Tasks 5-6). Deviations are recorded in the spec's implementation notes (Task 6, Step 6).

**Placeholder scan:** no TBD/TODO; every code step has full content. The extraction commands in Task 1 Step 6 depend on `.zshrc` line numbers at commit `3946f84`; the verification commands in the same step catch drift.

**Type consistency:** `Catalogue` fields, `resolve_plugins(cat, selected, theme_requires)`, `validate_answers(cat, answers)`, `render.render(cat, answers, version)`, `install.Change`/`classify`/`apply`/`latest_backup`/`run_restore`, `Prompter` method names and `main(argv, *, prompter, which, osr)` are used identically across tasks and tests.

# zsh/omz config generator: design

Date: 2026-12-14
Status: draft, awaiting review

## Goal

Let anyone on Linux generate their own zsh + Oh My Zsh (via antidote) configuration, instead of copying the opinionated `modem7` config. The current config stays available as one preset.

## Decisions

| Topic | Decision |
|---|---|
| Interface | Interactive wizard, plus `--preset X --yes` and `--dry-run` for non-interactive use |
| Language | Python 3, standard library only (`python3` is already a bootstrap prerequisite) |
| Existing config | Kept as the `modem7` preset, alongside `minimal`, `developer`, `sysadmin` and fully custom |
| Scope | Plugins, prompt/theme, aliases and env vars, history/options/keybindings |
| Platform | Linux only, detected from `/etc/os-release` |
| Safety | Never overwrite without a diff preview and a timestamped backup |

## Layout

New files; existing `.zshrc`, `.zsh_plugins.txt`, `.p10k.zsh` stay for the `modem7` preset.

```
install.sh                  # curl-able stub: checks python3, fetches generator, runs it
generator/
  zshgen.py                 # entry point and wizard (argparse + prompts)
  catalogue/
    plugins.json
    themes.json
    aliases.json
    options.json
  presets/
    modem7.json  minimal.json  developer.json  sysadmin.json
  templates/                # one zshrc fragment per concern
  tests/
```

## Flow

1. Pick a preset or "custom".
2. Walk the sections (plugins, theme, aliases/env, history/options/keys); the preset supplies the defaults.
3. Show a summary.
4. Render to a staging directory.
5. Show a diff against any existing files.
6. Back up existing files to `~/.zshgen-backup/<timestamp>/`.
7. Install.

`--dry-run` stops after step 5. `--preset X --yes` skips the prompts.

## Catalogue

Options are data, not code. Plugin entry:

```json
{ "id": "omz-git", "line": "ohmyzsh/ohmyzsh path:plugins/git",
  "desc": "Git aliases and completion", "category": "git",
  "requires": ["omz-core"], "conflicts": [], "needs_cmd": ["git"],
  "default": true }
```

- `requires` pulls in dependencies. Any omz plugin needs `getantidote/use-omz` and `ohmyzsh/ohmyzsh path:lib`.
- `conflicts` blocks incompatible picks, such as two prompt themes.
- An `order` field controls load order, so `zsh-syntax-highlighting` always loads last.
- Alias groups (`docker`, `git`, `apt`, `navigation`, `safety`) carry `needs_cmd`; a group is not offered when its command is absent. Users may add free-form aliases and env vars.
- History, setopt, completion and keybindings are named bundles, not one flag per option.
- A preset is a saved answer set: `{theme, plugins[], alias_groups[], options{}, env{}}`.

No personal values are baked in. `DC_PROJECT_DIR`, the `nano` editor alias and WakaTime become wizard questions or optional catalogue entries. WakaTime's API key stays a manual step.

## Rendering

- One fragment per concern, concatenated in numeric order into `~/.zshrc`: `10-p10k-instant`, `20-antidote`, `30-history`, `40-completion`, `50-keys`, `60-aliases`, `90-theme`. The p10k instant-prompt block is always first.
- Plain `str.format`-style substitution; no templating library.
- Any value emitted into shell is quoted with `shlex.quote`, so a custom alias cannot break or inject into the file.
- Generated files carry a header with the generator version and the answers, so the generator can recognise and regenerate its own output.
- The full `.p10k.zsh` ships only with the `modem7` preset. Other users get `p10k configure` on first run or a small lean default.
- Acceptance check: the `modem7` preset reproduces the current `.zshrc` closely enough for the diff to be easy to review.

## Safety and errors

- The result is rendered to staging and checked with `zsh -n`; on failure nothing is installed.
- Install is backup, then an atomic `mv` per file. A `restore.sh` is written into the backup directory, and `zshgen --restore` uses it.
- If `~/.zshrc` exists with no zshgen header, the generator warns and defaults to "no".
- A failed download or missing prerequisite aborts before any file is touched.
- Prerequisites missing on `apt`, `dnf` or `pacman` systems are offered for install with confirmation. Otherwise the manual command is printed.
- `chsh` is opt-in and asked, never automatic.

## Testing

- `pytest` unit tests: catalogue schema validity, `requires`/`conflicts` resolution, ordering, renderer quoting.
- Golden-file tests for each preset.
- CI (extend `lint.yml`): `zsh -n` on every preset's output, plus a Docker `ubuntu` and `debian` smoke test running `zshgen --preset minimal --yes` then `zsh -ic exit`.

## Migration and docs

- The `.zshenv` bootstrap remains the quick path and becomes a thin wrapper running `install.sh --preset modem7 --yes`, so the existing one-liner keeps working.
- README gains a "Generate your own" section.
- `scripts/update_plugins_readme.py` reads the catalogue, so the plugin table has one source.
- `install.sh` fetches a pinned release tag, not `master`, so a copied one-liner is reproducible.

## Out of scope

- A web UI.
- A config-file/profile renderer (a `--save-profile` flag may follow later).
- macOS, Windows and WSL-specific handling.
- Prompt themes beyond p10k and a small set of omz themes in the first release.

## Implementation notes (deviations from the design above)

- Python floor is 3.9; modules are flat in `generator/` (`catalogue`, `resolve`, `render`, `install`, `prereqs`, `wizard`, `zshgen`) instead of a single `zshgen.py`.
- Option bundles are snippet files under `generator/catalogue/snippets/<category>/<bundle>.zsh`, not inline JSON. Only two static templates exist (`10-p10k-instant.zsh`, `20-antidote.zsh`); there is no placeholder substitution.
- `needs_cmd` hides an alias group when the command is absent. For plugins it only annotates the entry and removes it from the defaults.
- Extra CLI flags: `--force`, `--add-plugin`, `--chsh`, `--list-presets`, `--restore`. Without `--force` a file that zshgen did not create makes `--yes` runs exit 2.
- CI lives in a new `.github/workflows/generator.yml` rather than `lint.yml`.
- `scripts/update_plugins_readme.py` takes descriptions from the catalogue first, then its cache.

# dotfiles

[![Lint](https://github.com/modem7/dotfiles/actions/workflows/lint.yml/badge.svg)](https://github.com/modem7/dotfiles/actions/workflows/lint.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/modem7/dotfiles/blob/master/LICENSE)
[![Zsh](https://img.shields.io/badge/shell-zsh-89e051.svg)](https://www.zsh.org/)
[![antidote](https://img.shields.io/badge/plugins-antidote-blue.svg)](https://github.com/mattmc3/antidote)
[![Powerlevel10k](https://img.shields.io/badge/prompt-powerlevel10k-blueviolet.svg)](https://github.com/romkatv/powerlevel10k)

Personal zsh configuration for Debian/Ubuntu-based machines. Designed for platform engineering workflows — Docker, systemd, git, and SSH-heavy environments.

> **Want your own?** The repo includes `zshgen`, an interactive generator that builds a zsh + Oh My Zsh config from presets and options. See [Generate your own](#generate-your-own).

## Features

- **[Powerlevel10k](https://github.com/romkatv/powerlevel10k)** prompt with instant prompt enabled
- **[antidote](https://github.com/mattmc3/antidote)** plugin manager in static mode — fast startup, no deprecation warnings
- **One-shot bootstrap** via `.zshenv` — drop it in `~`, run `zsh`, and everything is configured automatically
- **Per-machine overrides** via `~/.zshenv.local` — keeps machine-specific config out of the repo
- History tuned for multi-session use: 100k entries, file locking, cross-session sharing
- Sensible completion, syntax highlighting, and autosuggestions out of the box

## Files

| File | Purpose |
|---|---|
| `.zshenv` | One-shot bootstrap — checks prerequisites, runs zshgen with the `modem7` preset, installs WakaTime, merges bash history, sets zsh as default shell |
| `.zshrc` | Main shell config — plugins, history, keybindings, aliases |
| `.zsh_plugins.txt` | antidote static plugin list |
| `.p10k.zsh` | Powerlevel10k prompt configuration |
| `install.sh` | curl-able zshgen stub (downloads a pinned release and runs it) |
| `generator/` | The zshgen generator, catalogue, presets and tests |

## How it loads

![Zsh startup load order: .zshenv, p10k instant prompt, environment, antidote, plugins and Oh My Zsh, shell options, then the p10k theme config](docs/zsh-startup-load-order.svg)

`.zshrc` shows the cached p10k prompt first, then sets the environment and hands plugin loading to antidote. antidote bundles `.zsh_plugins.txt` into `.zsh_plugins.zsh` (only when the list changes) and sources it, which pulls in Oh My Zsh and the plugins. The p10k config is sourced last.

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

## Bootstrap

On a fresh machine:

```bash
wget -q -O ~/.zshenv https://raw.githubusercontent.com/modem7/dotfiles/master/.zshenv && zsh
```

> No need to install zsh first — the bootstrap will check for it and offer to install what's missing.

The bootstrap will:
1. Verify all prerequisites are installed (`zsh`, `git`, `python3`, `wget`) — on Debian/Ubuntu it offers to `apt-get install` anything missing (with confirmation); elsewhere it prints the manual command
2. Run `zshgen --preset modem7` (with the WakaTime plugin) via `install.sh`, which backs up and replaces nothing it did not create, and aborts cleanly (no sentinel left behind, safe to retry) if the download or generation fails
3. Install the WakaTime CLI
4. Merge any existing bash history into zsh history
5. Set zsh as your default shell via `chsh`
6. Leave a sentinel file (`~/.zshenv_bootstrapped`) so it never runs again

> **Note:** WakaTime API key is not included. Set it manually in `~/.wakatime.cfg` after first login.

### Prerequisites

The bootstrap checks for these automatically and exits with a clear error if any are missing:

```bash
sudo apt-get install -y zsh git python3 wget
```

Optional tools with graceful degradation if absent: `pipx`, `bw` (Bitwarden CLI).

## Per-machine configuration

Machine-specific settings go in `~/.zshenv.local` — this file is not committed to the repo and is sourced automatically if present.

Example — override the Docker Compose project directory on a different machine:

```zsh
# ~/.zshenv.local
export DC_PROJECT_DIR="/mnt/docker/myserver"
```

The default `DC_PROJECT_DIR` is `/mnt/docker/HDA`.

## Plugins

Managed via antidote static mode. The bundle is only regenerated when `.zsh_plugins.txt` is newer than the compiled bundle, keeping shell startup fast.

<!-- PLUGINS_START -->
| Plugin | Purpose |
|---|---|
| `romkatv/powerlevel10k` | Prompt theme with instant prompt support |
| `greymd/docker-zsh-completion` | Docker and Docker Compose CLI completion |
| `ohmyzsh/ohmyzsh path:plugins/ansible` | Ansible completion and aliases |
| `ohmyzsh/ohmyzsh path:plugins/command-not-found` | Suggests packages when a command is not found |
| `ohmyzsh/ohmyzsh path:plugins/extract` | Universal archive extraction for any format |
| `ohmyzsh/ohmyzsh path:plugins/git` | Git aliases and completion |
| `ohmyzsh/ohmyzsh path:plugins/gitfast` | Faster git completion via optimised _git |
| `ohmyzsh/ohmyzsh path:plugins/history` | History search aliases (h, hs, hsi) |
| `ohmyzsh/ohmyzsh path:plugins/sudo` | Double-tap Esc to prepend sudo to the current command |
| `ohmyzsh/ohmyzsh path:plugins/systemd` | systemctl shorthand aliases (sc-status, sc-restart, etc.) |
| `ohmyzsh/ohmyzsh path:plugins/ubuntu` | apt/dpkg aliases for Ubuntu/Debian machines |
| ~~`sobolevn/wakatime-zsh-plugin`~~ *(disabled)* | WakaTime time tracking for the shell |
| `MichaelAquilina/zsh-you-should-use` | Reminds you when an alias exists for a typed command |
| `belak/zsh-utils path:completion` | Additional completion utilities |
| `belak/zsh-utils path:prompt` | Prompt helper utilities |
| `belak/zsh-utils path:utility` | General shell utility functions |
| `zsh-users/zsh-autosuggestions` | Fish-style inline command suggestions |
| `zsh-users/zsh-completions` | Extended completion definitions not yet in zsh |
| `zsh-users/zsh-syntax-highlighting` | Real-time command syntax highlighting |
<!-- PLUGINS_END -->

## Aliases

| Alias | Command |
|---|---|
| `zshconfig` | Open `.zshrc` in nano |
| `zshupdate` | Update all antidote plugins |
| `dcprune` | `docker system prune -af --volumes` |
| `dcup` *(commented)* | `docker compose up -d --remove-orphans` (uses `$DC_PROJECT_DIR`) |
| `dcdown` *(commented)* | `docker compose down` |
| `dcpull` *(commented)* | `docker compose pull` |
| `dive` | Run [dive](https://github.com/wagoodman/dive) via Docker |
| `bwu` *(commented)* | Unlock Bitwarden and sync |

## License

MIT

# dotfiles

[![Lint](https://github.com/modem7/dotfiles/actions/workflows/lint.yml/badge.svg)](https://github.com/modem7/dotfiles/actions/workflows/lint.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/modem7/dotfiles/blob/master/LICENSE)
[![Zsh](https://img.shields.io/badge/shell-zsh-89e051.svg)](https://www.zsh.org/)
[![antidote](https://img.shields.io/badge/plugins-antidote-blue.svg)](https://github.com/mattmc3/antidote)
[![Powerlevel10k](https://img.shields.io/badge/prompt-powerlevel10k-blueviolet.svg)](https://github.com/romkatv/powerlevel10k)

A zsh setup for Debian/Ubuntu-based machines, plus `zshgen`, a generator that builds the same kind of setup for you. Linux only.

If you have never used zsh, Oh My Zsh, Powerlevel10k or antidote, start with [What is all this?](#what-is-all-this) and [Quick start](#quick-start).

## What is all this?

Four pieces work together:

| Piece | What it is | Why you would want it |
|---|---|---|
| [zsh](https://www.zsh.org/) | A shell: the program that reads the commands you type in a terminal. Bash is another one. | Better tab completion, history and customisation than bash out of the box. |
| [Oh My Zsh](https://ohmyz.sh/) (omz) | A collection of plugins and themes for zsh. | Ready-made shortcuts and completion for tools such as git, docker and systemd. |
| [antidote](https://github.com/mattmc3/antidote) | A plugin manager: it downloads the plugins you list and loads them when zsh starts. | One short text file (`.zsh_plugins.txt`) decides what is loaded. |
| [Powerlevel10k](https://github.com/romkatv/powerlevel10k) (p10k) | A prompt theme: the text shown before each command (directory, git branch and so on). | It is fast and shows useful context at a glance. |

How they fit: zsh starts and reads `.zshrc`. `.zshrc` asks antidote to load the plugins in `.zsh_plugins.txt`. That list includes Oh My Zsh plugins and the Powerlevel10k theme. Finally the p10k settings in `.p10k.zsh` are applied.

`zshgen` writes those files for you, so you do not have to learn each tool first.

### How it loads

<a href="docs/zsh-startup-load-order-light.svg">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/zsh-startup-load-order-dark.svg">
  <img alt="Zsh startup load order: .zshenv, p10k instant prompt, environment, antidote, plugins and Oh My Zsh, shell options, then ~/.p10k.zsh sourced last" src="docs/zsh-startup-load-order-light.svg">
</picture>
</a>

*Click the diagram to open it full size.*

`.zshrc` shows the cached p10k prompt first, then sets the environment and hands plugin loading to antidote. antidote bundles `.zsh_plugins.txt` into `.zsh_plugins.zsh` (only when the list changes) and sources it, which pulls in Oh My Zsh and the plugins. The p10k config is sourced last.

## Quick start

You need Linux, `python3`, `git` and `zsh`. If `zsh` or `git` is missing, `zshgen` offers to install it with `sudo` (it asks first). Either path below needs `wget` or `curl`.

### Fonts

The prompt uses icons that ordinary fonts do not have, so install a [Nerd Font](https://www.nerdfonts.com/) in the terminal you connect from, not on the server, and select it in that terminal's settings. Without one you see empty boxes instead of icons.

- Download from [nerdfonts.com/font-downloads](https://www.nerdfonts.com/font-downloads) or the [nerd-fonts releases](https://github.com/ryanoasis/nerd-fonts/releases/latest) (for example `JetBrainsMono` or `FiraCode`).
- Powerlevel10k's recommended font is MesloLGS NF, available from the [powerlevel10k font instructions](https://github.com/romkatv/powerlevel10k#meslolgs-nf).

### Path 1: generate your own config (recommended)

Run the installer. It downloads the pinned `v1.0.0` release of zshgen and starts it:

```bash
sh -c "$(wget -qO- https://raw.githubusercontent.com/modem7/dotfiles/v1.0.0/install.sh)"
```

What to expect:

1. A short wizard asks you to pick a starting preset, a theme, plugins, alias groups and shell options. Press Enter to keep the marked default.
2. zshgen prints a summary and a diff of what it would write. Nothing has been changed yet.
3. It asks `Install these files?`. Answer `y` to continue.
4. It saves any file it is about to change to `~/.zshgen-backup/<timestamp>/` and then writes the new files.
5. It offers to make zsh your default shell with `chsh`. The default answer is no.
6. Open a new terminal, or run `exec zsh`. The first start downloads antidote and the plugins, so it takes a little longer. If you picked a preset that says "configured on first run", the Powerlevel10k setup questions appear then.

To preview without changing anything, add `--dry-run`. To skip the wizard, use a preset:

```bash
sh -c "$(wget -qO- https://raw.githubusercontent.com/modem7/dotfiles/v1.0.0/install.sh)" sh --preset minimal --yes
```

From a clone you can run `python3 generator/zshgen.py` instead.

### Path 2: the full modem7 bootstrap

This is the author's own setup, and it makes more changes (WakaTime, bash history, `chsh`). On a fresh machine:

```bash
wget -q -O ~/.zshenv https://raw.githubusercontent.com/modem7/dotfiles/master/.zshenv && zsh
```

The bootstrap does this, once:

1. Checks for `zsh`, `git`, `python3` and `wget`. On Debian/Ubuntu it offers to `apt-get install` anything missing (with confirmation); elsewhere it prints the manual command.
2. Runs `zshgen --preset modem7 --add-plugin wakatime --yes` through `install.sh`. It does not replace files it did not create, and stops cleanly (safe to retry) if the download or generation fails.
3. Installs the WakaTime CLI.
4. Merges any existing bash history into zsh history.
5. Sets zsh as your default shell with `chsh`.
6. Creates `~/.zshenv_bootstrapped` so it never runs again.

> The WakaTime API key is not included. Set it manually in `~/.wakatime.cfg` after first login.

If you already have a `~/.zshrc` that zshgen did not create, the bootstrap stops instead of replacing it. Re-run with `ZSHGEN_FORCE=1` to back it up and replace it. To redo the bootstrap, delete `~/.zshenv_bootstrapped`.

### Undo

zshgen can undo its last install:

```bash
python3 generator/zshgen.py --restore
```

If you used the installer without a clone, download it again with `install.sh`, which passes arguments through:

```bash
sh -c "$(wget -qO- https://raw.githubusercontent.com/modem7/dotfiles/v1.0.0/install.sh)" sh --restore
```

This restores the files that were backed up and deletes the files that zshgen created from scratch. It does not undo `chsh`, and it does not remove antidote, the downloaded plugins or the files in the backup folder.

## What does this change on my machine?

`zshgen` writes these files in your home directory:

| File | Contents |
|---|---|
| `~/.zshrc` | Main shell config: history, completion, aliases, antidote loading |
| `~/.zsh_plugins.txt` | The plugin list antidote reads |
| `~/.p10k.zsh` | Powerlevel10k prompt settings (only for presets that ship one, or after `p10k configure`) |

On first start of the new shell, antidote itself is cloned into `~/.antidote`, and it builds `~/.zsh_plugins.zsh` and downloads the plugins.

Safety rules:

- Every run shows a diff first. `--dry-run` shows it and stops.
- Files are backed up to `~/.zshgen-backup/<timestamp>/` before they are changed, together with a `restore.sh` script.
- A file zshgen did not create is never replaced unless you confirm it or pass `--force`, and it is backed up first.
- The generated `.zshrc` and `.p10k.zsh` are checked with `zsh -n` before anything is written.
- Changing your default shell with `chsh` is opt-in: zshgen asks (default no) or you pass `--chsh`. The modem7 bootstrap runs `chsh` itself.
- Nothing is run with `sudo` except installing missing `zsh` or `git`, after you confirm.

## Presets

| Preset | For | Theme |
|---|---|---|
| `minimal` | Small and fast: autosuggestions, completions, highlighting | Oh My Zsh `robbyrussell` |
| `developer` | Git, archives, docker completion | p10k, configured on first run |
| `sysadmin` | Servers: systemd, sudo, ansible, docker, safe `rm`/`cp`/`mv` aliases | p10k, configured on first run |
| `modem7` | The author's own setup, 100k shared history | p10k, using this repo's `.p10k.zsh` |

Run `python3 generator/zshgen.py --list-presets` to print them.

## Generate your own: options

| Option | Purpose |
|---|---|
| `--preset NAME` | Start from `modem7`, `minimal`, `developer`, `sysadmin` (see `--list-presets`) |
| `--yes` | No prompts; use the preset as is (needs `--preset`) |
| `--dry-run` | Show the diff and stop |
| `--add-plugin ID` | Also enable a catalogue plugin (repeatable) |
| `--force` | Replace existing files zshgen did not create (they are backed up first) |
| `--restore` | Undo the last install from `~/.zshgen-backup/<timestamp>/` |
| `--chsh` | Make zsh your default shell |

Other flags: `--home DIR` (install somewhere other than `$HOME`), `--backup-root DIR`, `--list-presets` and `--version`.

Exit codes: `0` success, `1` you declined the install (or a restore failed), `2` bad arguments or a refused replacement, `3` required packages missing, `4` the generated files failed the syntax check.

To pin a different release, set `ZSHGEN_REF` (default `v1.0.0`) when running `install.sh`. To add your own plugin, alias group or option, edit the JSON in `generator/catalogue/` (plugins and aliases) or add a snippet under `generator/catalogue/snippets/`; see `generator/tests` for the checks every entry must pass.

## Troubleshooting

**`zsh`, `git` or `python3` not found.** Install them, then run the command again:

```bash
sudo apt-get install -y zsh git python3
```

zshgen needs Python 3. Linux only: on macOS or Windows it exits with an error.

**Prompt icons look like boxes or question marks.** Powerlevel10k uses special symbols. Install a [Nerd Font](https://www.nerdfonts.com/) (for example MesloLGS NF, which p10k recommends) and select it in your terminal's font settings. Then run the p10k setup again:

```bash
p10k configure
```

**Nothing changed after installing.** Your current terminal still runs the old shell. Open a new terminal, or run:

```bash
exec zsh
```

**The first start is slow.** The first start clones antidote and downloads every plugin. Later starts use the cached bundle.

**Something went wrong.** Undo the last install with `--restore` (see [Undo](#undo)).

## Glossary

| Term | Meaning |
|---|---|
| Shell | The program that runs the commands you type. zsh and bash are shells. |
| Prompt | The text shown before the cursor, such as `~/project main >`. |
| Plugin | A bundle of aliases, completions or features loaded into the shell. |
| Theme | A plugin that styles the prompt. |
| Preset | A ready-made set of choices (plugins, theme, aliases, options) to start from. |
| Alias | A short name for a longer command, such as `zshupdate`. |
| Instant prompt | A p10k feature that draws the prompt immediately while plugins load. |
| Static mode | antidote pre-builds one file of all plugins, so startup does not re-read each plugin. |
| Nerd Font | A font that includes the icons p10k draws. |
| `chsh` | The command that changes your default login shell. |

## What is in this repo

| File | Purpose |
|---|---|
| `.zshenv` | One-shot bootstrap: checks prerequisites, runs zshgen with the `modem7` preset, installs WakaTime, merges bash history, sets zsh as default shell |
| `.zshrc` | Main shell config: plugins, history, keybindings, aliases |
| `.zsh_plugins.txt` | antidote static plugin list |
| `.p10k.zsh` | Powerlevel10k prompt configuration |
| `install.sh` | curl-able zshgen stub (downloads a pinned release and runs it) |
| `generator/` | The zshgen generator, catalogue, presets and tests |

Features of the modem7 setup: Powerlevel10k with instant prompt, antidote in static mode, history tuned for multi-session use (100k entries, file locking, cross-session sharing), and completion, syntax highlighting and autosuggestions out of the box.

## Per-machine configuration

Machine-specific settings go in `~/.zshenv.local`. This file is not committed to the repo and is sourced automatically if present.

Example: override the Docker Compose project directory on a different machine:

```zsh
# ~/.zshenv.local
export DC_PROJECT_DIR="/mnt/docker/myserver"
```

The default `DC_PROJECT_DIR` is `/mnt/docker/HDA`.

## Plugins

These are the plugins in this repo's own `.zsh_plugins.txt`. They are managed by antidote in static mode: the bundle is only regenerated when `.zsh_plugins.txt` is newer than the compiled bundle.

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
| `ohmyzsh/ohmyzsh path:plugins/pip` | pip completion and aliases |
| `ohmyzsh/ohmyzsh path:plugins/safe-paste` | Pasted text is not executed until you press Enter |
| `ohmyzsh/ohmyzsh path:plugins/ssh` | ssh host completion from config and known_hosts |
| `ohmyzsh/ohmyzsh path:plugins/sudo` | Double-tap Esc to prepend sudo to the current command |
| `ohmyzsh/ohmyzsh path:plugins/systemd` | systemctl shorthand aliases (sc-status, sc-restart, etc.) |
| `ohmyzsh/ohmyzsh path:plugins/tmux` | tmux aliases and helpers |
| `ohmyzsh/ohmyzsh path:plugins/ubuntu` | apt/dpkg aliases for Ubuntu/Debian machines |
| `ohmyzsh/ohmyzsh path:plugins/vscode` | VS Code aliases (vsc, vsca, vscd ...) |
| ~~`sobolevn/wakatime-zsh-plugin`~~ *(disabled)* | WakaTime time tracking for the shell |
| `MichaelAquilina/zsh-you-should-use` | Reminds you when an alias exists for a typed command |
| `modem7/zsh-insulter` | Insults you when a command fails |
| `belak/zsh-utils path:completion` | Additional completion utilities |
| `belak/zsh-utils path:prompt` | Prompt helper utilities |
| `belak/zsh-utils path:utility` | General shell utility functions |
| `zsh-users/zsh-autosuggestions` | Fish-style inline command suggestions |
| `zsh-users/zsh-completions` | Extended completion definitions not yet in zsh |
| `zsh-users/zsh-syntax-highlighting` | Real-time command syntax highlighting |
<!-- PLUGINS_END -->

## Aliases

These are in this repo's `.zshrc`. Entries marked *(commented)* are present but disabled.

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

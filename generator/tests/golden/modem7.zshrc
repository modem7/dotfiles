# zshgen: v1.0.0 answers={"aliases":{"custom":{},"groups":["zsh","docker"]},"desc":"modem7's own setup: p10k, docker/systemd tooling, 100k shared history","env":{"DC_PROJECT_DIR":"/mnt/docker/HDA"},"name":"modem7","options":{"completion":"styled","extras":["pipx","no-pager","pip-break-system","pyup","dc-compose","bwu","mkcd","bak","gsync","zshcheck","zshup"],"highlight":"dim","history":"multi-session","keys":"terminfo","shell":["autocd","correct"]},"plugins":["docker-completion","omz-ansible","omz-command-not-found","omz-extract","omz-git","omz-gitfast","omz-history","omz-pip","omz-safe-paste","omz-ssh","omz-sudo","omz-systemd","omz-tmux","omz-ubuntu","omz-vscode","you-should-use","zsh-insulter","zsh-utils-completion","zsh-utils-prompt","zsh-utils-utility","zsh-autosuggestions","zsh-completions","zsh-syntax-highlighting"],"schema":1,"theme":{"id":"p10k","p10k_config":"repo"}}

# Enable Powerlevel10k instant prompt. Should stay close to the top of ~/.zshrc.
# Initialization code that may require console input (password prompts, [y/n]
# confirmations, etc.) must go above this block; everything else may go below.
if [[ -r "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh" ]]; then
  source "${XDG_CACHE_HOME:-$HOME/.cache}/p10k-instant-prompt-${(%):-%n}.zsh"
fi

typeset -U PATH path
export PATH="$HOME/bin:$HOME/.local/bin:$PATH"
export DC_PROJECT_DIR=${DC_PROJECT_DIR:-/mnt/docker/HDA}
[[ -f ~/.zshenv.local ]] && source ~/.zshenv.local

# Clone antidote if necessary.
[[ -e ${ZDOTDIR:-~}/.antidote ]] ||
  git clone --depth=1 --quiet https://github.com/mattmc3/antidote.git ${ZDOTDIR:-~}/.antidote

# Set the path to the static plugins file and the generated bundle file.
zsh_plugins=${ZDOTDIR:-~}/.zsh_plugins
zsh_plugins_txt=${zsh_plugins}.txt
zsh_plugins_zsh=${zsh_plugins}.zsh

# Regenerate static bundle only when .zsh_plugins.txt is newer than the bundle.
source ${ZDOTDIR:-~}/.antidote/antidote.zsh
if [[ ! "$zsh_plugins_zsh" -nt "$zsh_plugins_txt" ]]; then
  antidote bundle <"$zsh_plugins_txt" >"$zsh_plugins_zsh"
fi
source "$zsh_plugins_zsh"

## History command configuration
HISTSIZE=100000               # How many lines of history to keep in memory
HISTFILE=~/.zsh_history       # Where to save history to disk
SAVEHIST=100000               # Number of history entries to save to disk

setopt BANG_HIST              # Treat the '!' character specially during expansion.
setopt EXTENDED_HISTORY       # Write the history file in the ':start:elapsed;command' format.
setopt HIST_EXPIRE_DUPS_FIRST # Delete duplicates first when HISTFILE size exceeds HISTSIZE.
setopt HIST_FCNTL_LOCK        # Use file locking to prevent history corruption across sessions.
setopt HIST_FIND_NO_DUPS      # Do not display a line previously found.
setopt HIST_IGNORE_ALL_DUPS   # Remove older duplicate entries anywhere in history.
setopt HIST_IGNORE_SPACE      # Ignore commands that start with space.
setopt HIST_REDUCE_BLANKS     # Remove superfluous blanks before recording entry.
setopt HIST_SAVE_NO_DUPS      # Don't write duplicate entries in the history file.
setopt HIST_VERIFY            # Show command with history expansion to user before running it.
setopt INC_APPEND_HISTORY     # Write to the history file immediately, not when the shell exits.
setopt SHARE_HISTORY          # Share history across sessions (implies incremental append).
unsetopt HIST_BEEP            # Don't beep when hitting the end of history.

setopt AUTO_CD                # cd by typing a directory name without cd.

setopt CORRECT                # Suggest corrections for mistyped commands.

# Completion styling
zstyle ':completion:*' list-colors ${(s.:.)LS_COLORS}
zstyle ':completion:*:descriptions' format '[%d]'
zstyle ':completion:*' menu select
# Exclude .. and . from completion
zstyle ':completion:*' special-dirs false
# Show hidden files in completion without glob_dots risk
zstyle ':completion:*' file-patterns '%p:globbed-files *(D):all-files'

# Completion initialisation — regenerate cache once per day
autoload -Uz compinit
if [[ -n ~/.zcompdump(#qN.mh+24) ]]; then
  compinit
else
  compinit -C
fi

# pipx completions
if command -v pipx &>/dev/null; then
  autoload -U bashcompinit
  bashcompinit
  eval "$(register-python-argcomplete pipx)"
fi

# Print CLI output straight to the terminal instead of a pager
export GLAB_PAGER=cat
export GIT_PAGER=cat

pyup() {
  # Upgrade uv itself, then all Python CLI tools managed by uv and/or pipx
  local rc=0
  local found=0

  # uv itself (standalone install only)
  if (( $+commands[uv] )); then
    found=1
    echo "==> uv self update"
    uv self update || echo "uv self update skipped (not a standalone install)"

    echo "==> uv tool upgrade --all"
    uv tool upgrade --all || rc=1
  fi

  # pipx tools
  if (( $+commands[pipx] )); then
    found=1
    echo "==> pipx upgrade-all"
    pipx upgrade-all || rc=1
  fi

  # Fail if neither is installed
  if (( ! found )); then
    echo "Neither uv nor pipx found in PATH"
    return 1
  fi

  return $rc
}

# Let pip install into a distro-managed (PEP 668) Python
export PIP_BREAK_SYSTEM_PACKAGES=1

# Docker Compose helpers (stack/service names are optional arguments)
dcup() { docker compose --project-directory "${DC_PROJECT_DIR}" up -d --remove-orphans "$@"; }
dcdown() { docker compose --project-directory "${DC_PROJECT_DIR}" down "$@"; }
dcpull() { docker compose --project-directory "${DC_PROJECT_DIR}" pull "$@"; }
dclogs() { docker compose --project-directory "${DC_PROJECT_DIR}" logs -f --tail=100 "$@"; }

# Unlock Bitwarden, export the session for this shell and sync
bwu() {
  local session
  session=$(bw unlock --raw) || return 1
  export BW_SESSION="$session"
  bw sync -f
}

# Make a directory (and parents) then cd into it
mkcd() {
  [[ -n "$1" ]] || { echo "usage: mkcd <dir>"; return 1; }
  mkdir -p -- "$1" || return
  cd -- "$1" || return
}

# Copy a file or directory to <name>.bak-YYYYMMDD
bak() {
  [[ -e "$1" ]] || { echo "usage: bak <file-or-dir>"; return 1; }
  cp -a -- "$1" "${1%/}.bak-$(date +%Y%m%d)"
}

# Switch to the default branch, pull, and delete local branches already merged into it
gsync() {
  local def branch
  git rev-parse --git-dir &>/dev/null || { echo "not a git repository"; return 1; }
  def=$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null) || {
    echo "origin/HEAD is not set (try: git remote set-head origin -a)"
    return 1
  }
  def=${def#origin/}
  git checkout "$def" && git pull --ff-only --prune || return 1
  for branch in ${(f)"$(git branch --merged "$def" --format='%(refname:short)')"}; do
    [[ "$branch" == "$def" ]] || git branch -d "$branch"
  done
}

# Check what needs updating and print one summary line (-v lists the items; -r refreshes the apt index with sudo first)
# Checks apt, antidote plugins, uv tools and pipx tools. Exit status is 1 when anything needs updating.
zshcheck() {
  emulate -L zsh
  setopt no_monitor no_notify
  local verbose=0 refresh=0 opt
  for opt in "$@"; do
    case "$opt" in
      -v|--verbose) verbose=1 ;;
      -r|--refresh) refresh=1 ;;
      *) echo "usage: zshcheck [-v] [-r]"; return 2 ;;
    esac
  done

  local -a needs details items
  local line dir name

  # apt: uses the cached package index unless -r is given
  if (( $+commands[apt] )); then
    (( refresh )) && sudo apt update -qq # noka: ZC1047
    items=( ${(f)"$(apt list --upgradable 2>/dev/null | tail -n +2)"} )
    if (( ${#items} )); then
      needs+=("Apt (${#items})")
      details+=("Apt: ${#items} upgradable (${(j: :)${(@)items%%/*}})")
    fi
  fi

  # antidote: fetch every plugin clone in parallel, then compare HEAD with its upstream
  if (( $+functions[antidote] )); then
    local -a repos stale
    repos=( ${$(antidote home 2>/dev/null)}/*/*/*(/N) )
    for dir in $repos; do
      [[ -e "$dir/.git" ]] && git -C "$dir" fetch -q --depth=1 &>/dev/null &
    done
    wait
    for dir in $repos; do
      [[ -e "$dir/.git" ]] || continue
      [[ "$(git -C "$dir" rev-parse HEAD 2>/dev/null)" == "$(git -C "$dir" rev-parse '@{u}' 2>/dev/null || git -C "$dir" rev-parse HEAD)" ]] ||
        stale+=("${dir:h:t}/${dir:t}")
    done
    if (( ${#stale} )); then
      needs+=("Antidote (${#stale})")
      details+=("Antidote: ${#stale} plugin(s) behind (${stale[*]})")
    fi
  fi

  # uv tools
  if (( $+commands[uv] )); then
    items=( ${(f)"$(uv tool list --outdated 2>/dev/null | grep -v '^-')"} )
    if (( ${#items} )); then
      needs+=("uv (${#items})")
      details+=("uv: ${#items} tool(s) outdated (${(j: :)${(@)items%% *}})")
    fi
  fi

  # pipx tools: pipx has no "outdated" command, so ask pip inside each tool's venv
  if (( $+commands[pipx] )); then
    local -a stale_pipx
    for line in ${(f)"$(pipx list --short 2>/dev/null)"}; do
      name=${line%% *}
      pipx runpip "$name" list --outdated 2>/dev/null |
        awk -v n="$name" 'NR > 2 && tolower($1) == tolower(n) { f = 1 } END { exit !f }' &&
        stale_pipx+=("$name")
    done
    if (( ${#stale_pipx} )); then
      needs+=("pipx (${#stale_pipx})")
      details+=("pipx: ${#stale_pipx} tool(s) outdated (${stale_pipx[*]})")
    fi
  fi

  if (( ${#needs} == 0 )); then
    echo "Everything is up to date"
    return 0
  fi
  echo "Updates required on: ${(j:, :)needs}"
  (( verbose )) && printf '  %s\n' "${details[@]}"
  return 1
}

# Update everything in one go: zsh plugins, uv/pipx tools (if pyup is loaded), system packages
# With aptitude installed it runs update + safe-upgrade -y; otherwise apt update and list what is upgradable
zshup() {
  echo "==> antidote update"
  antidote update
  if (( $+functions[pyup] )); then
    pyup
  fi
  if (( $+commands[aptitude] )); then
    echo "==> aptitude update && safe-upgrade"
    sudo aptitude update && sudo aptitude safe-upgrade -y # noka: ZC1047
  else
    echo "==> apt update"
    sudo apt update && apt list --upgradable 2>/dev/null # noka: ZC1047
  fi
}

typeset -gA ZSH_HIGHLIGHT_STYLES
ZSH_HIGHLIGHT_HIGHLIGHTERS=(main brackets cursor root line)
ZSH_HIGHLIGHT_STYLES[cursor]='bg=#4e4e4e'
ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE="fg=#4e4e4e"

# create a zkbd compatible hash;
# to add other keys to this hash, see: man 5 terminfo
typeset -g -A key

key[Home]="${terminfo[khome]}"
key[End]="${terminfo[kend]}"
key[Insert]="${terminfo[kich1]}"
key[Backspace]="${terminfo[kbs]}"
key[Delete]="${terminfo[kdch1]}"
key[Up]="${terminfo[kcuu1]}"
key[Down]="${terminfo[kcud1]}"
key[Left]="${terminfo[kcub1]}"
key[Right]="${terminfo[kcuf1]}"
key[PageUp]="${terminfo[kpp]}"
key[PageDown]="${terminfo[knp]}"
key[Shift-Tab]="${terminfo[kcbt]}"

# Setup key bindings accordingly
[[ -n "${key[Home]}"      ]] && bindkey -- "${key[Home]}"       beginning-of-line
[[ -n "${key[End]}"       ]] && bindkey -- "${key[End]}"        end-of-line
[[ -n "${key[Insert]}"    ]] && bindkey -- "${key[Insert]}"     overwrite-mode
[[ -n "${key[Backspace]}" ]] && bindkey -- "${key[Backspace]}"  backward-delete-char
[[ -n "${key[Delete]}"    ]] && bindkey -- "${key[Delete]}"     delete-char
[[ -n "${key[Up]}"        ]] && bindkey -- "${key[Up]}"         up-line-or-history
[[ -n "${key[Down]}"      ]] && bindkey -- "${key[Down]}"       down-line-or-history
[[ -n "${key[Left]}"      ]] && bindkey -- "${key[Left]}"       backward-char
[[ -n "${key[Right]}"     ]] && bindkey -- "${key[Right]}"      forward-char
[[ -n "${key[PageUp]}"    ]] && bindkey -- "${key[PageUp]}"     beginning-of-buffer-or-history
[[ -n "${key[PageDown]}"  ]] && bindkey -- "${key[PageDown]}"   end-of-buffer-or-history
[[ -n "${key[Shift-Tab]}" ]] && bindkey -- "${key[Shift-Tab]}"  reverse-menu-complete

# Finally, make sure the terminal is in application mode, when zle is
# active. Only then are the values from $terminfo valid.
if (( ${+terminfo[smkx]} && ${+terminfo[rmkx]} )); then
  autoload -Uz add-zle-hook-widget
  zle_application_mode_start() { echoti smkx }
  zle_application_mode_stop() { echoti rmkx }
  add-zle-hook-widget -Uz zle-line-init zle_application_mode_start
  add-zle-hook-widget -Uz zle-line-finish zle_application_mode_stop
fi

# Aliases
alias zshconfig='${EDITOR:-nano} ~/.zshrc'
alias zshupdate='antidote update'
alias dcprune='docker system prune -af --volumes'
alias dive='docker run -it --rm -v /var/run/docker.sock:/var/run/docker.sock wagoodman/dive'

[[ ! -f ~/.p10k.zsh ]] || source ~/.p10k.zsh

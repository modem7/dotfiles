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

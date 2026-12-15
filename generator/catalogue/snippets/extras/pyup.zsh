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

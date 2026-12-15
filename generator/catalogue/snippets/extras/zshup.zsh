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

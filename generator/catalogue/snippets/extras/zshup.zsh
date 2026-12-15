# Update everything in one go: zsh plugins, uv/pipx tools (if pyup is loaded), apt index
zshup() {
  echo "==> antidote update"
  antidote update
  if (( $+functions[pyup] )); then
    pyup
  fi
  echo "==> apt update"
  sudo apt update && apt list --upgradable 2>/dev/null # noka: ZC1047
}

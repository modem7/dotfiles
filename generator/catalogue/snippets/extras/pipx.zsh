# pipx completions
if command -v pipx &>/dev/null; then
  autoload -U bashcompinit
  bashcompinit
  eval "$(register-python-argcomplete pipx)"
fi

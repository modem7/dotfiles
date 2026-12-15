# pipx completions (deferred until after the first prompt when zsh-defer is loaded)
_pipx_completions() {
  command -v pipx &>/dev/null || return 0
  autoload -U bashcompinit
  bashcompinit
  eval "$(register-python-argcomplete pipx)"
}
if (( $+functions[zsh-defer] )); then zsh-defer _pipx_completions; else _pipx_completions; fi

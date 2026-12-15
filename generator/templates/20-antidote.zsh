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

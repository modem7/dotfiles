# zshgen: v1.0.0 answers={"aliases":{"custom":{},"groups":["zsh"]},"desc":"Small and fast: Oh My Zsh default theme plus autosuggestions, completions, highlighting","env":{},"name":"minimal","options":{"completion":"basic","extras":[],"highlight":"dim","history":"basic","keys":"terminfo","shell":[]},"plugins":["zsh-autosuggestions","zsh-completions","zsh-syntax-highlighting"],"schema":1,"theme":{"id":"robbyrussell"}}

typeset -U PATH path
export PATH="$HOME/bin:$HOME/.local/bin:$PATH"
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

HISTSIZE=10000
SAVEHIST=10000
HISTFILE=~/.zsh_history
setopt SHARE_HISTORY
setopt HIST_IGNORE_DUPS
setopt HIST_IGNORE_SPACE

zstyle ':completion:*' menu select
autoload -Uz compinit
compinit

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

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

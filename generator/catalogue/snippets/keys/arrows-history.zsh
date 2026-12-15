# Plain Up/Down history cycling (overrides OMZ's prefix-search bindings)
bindkey -- "${terminfo[kcuu1]}" up-line-or-history
bindkey -- "${terminfo[kcud1]}" down-line-or-history
bindkey -- '^[[A' up-line-or-history
bindkey -- '^[[B' down-line-or-history

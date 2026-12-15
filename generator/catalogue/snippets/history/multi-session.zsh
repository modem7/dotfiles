## History command configuration
HISTSIZE=100000               # How many lines of history to keep in memory
HISTFILE=~/.zsh_history       # Where to save history to disk
SAVEHIST=100000               # Number of history entries to save to disk

setopt BANG_HIST              # Treat the '!' character specially during expansion.
setopt EXTENDED_HISTORY       # Write the history file in the ':start:elapsed;command' format.
setopt HIST_EXPIRE_DUPS_FIRST # Delete duplicates first when HISTFILE size exceeds HISTSIZE.
setopt HIST_FCNTL_LOCK        # Use file locking to prevent history corruption across sessions.
setopt HIST_FIND_NO_DUPS      # Do not display a line previously found.
setopt HIST_IGNORE_ALL_DUPS   # Remove older duplicate entries anywhere in history.
setopt HIST_IGNORE_SPACE      # Ignore commands that start with space.
setopt HIST_REDUCE_BLANKS     # Remove superfluous blanks before recording entry.
setopt HIST_SAVE_NO_DUPS      # Don't write duplicate entries in the history file.
setopt HIST_VERIFY            # Show command with history expansion to user before running it.
setopt INC_APPEND_HISTORY     # Write to the history file immediately, not when the shell exits.
setopt SHARE_HISTORY          # Share history across sessions (implies incremental append).
unsetopt HIST_BEEP            # Don't beep when hitting the end of history.

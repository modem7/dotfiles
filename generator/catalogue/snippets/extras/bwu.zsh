# Unlock Bitwarden, export the session for this shell and sync
bwu() {
  local session
  session=$(bw unlock --raw) || return 1
  export BW_SESSION="$session"
  bw sync -f
}

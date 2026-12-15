# Make a directory (and parents) then cd into it
mkcd() {
  [[ -n "$1" ]] || { echo "usage: mkcd <dir>"; return 1; }
  mkdir -p -- "$1" || return
  cd -- "$1" || return
}

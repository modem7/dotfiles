# Copy a file or directory to <name>.bak-YYYYMMDD
bak() {
  [[ -e "$1" ]] || { echo "usage: bak <file-or-dir>"; return 1; }
  cp -a -- "$1" "${1%/}.bak-$(date +%Y%m%d)"
}

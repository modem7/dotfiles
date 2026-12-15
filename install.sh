#!/bin/sh
# zshgen installer stub: downloads a pinned release of the generator and runs it.
#   sh -c "$(wget -qO- https://raw.githubusercontent.com/modem7/dotfiles/v1.0.0/install.sh)"
# Extra arguments are passed to zshgen (for example: --preset minimal --yes).
set -eu

ZSHGEN_REPO="${ZSHGEN_REPO:-modem7/dotfiles}"
ZSHGEN_REF="${ZSHGEN_REF:-v1.0.0}"

die() {
  printf 'zshgen: %s\n' "$*" >&2
  exit 1
}

[ "$(uname -s)" = "Linux" ] || die "Linux only."
command -v python3 >/dev/null 2>&1 || die "python3 is required (e.g. sudo apt-get install -y python3)."
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || die "python3 3.9 or newer is required."
command -v tar >/dev/null 2>&1 || die "tar is required."

if command -v wget >/dev/null 2>&1; then
  fetch() { wget -q -O - "$1"; }
elif command -v curl >/dev/null 2>&1; then
  fetch() { curl -fsSL "$1"; }
else
  die "wget or curl is required."
fi

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT INT TERM

url="https://github.com/${ZSHGEN_REPO}/archive/${ZSHGEN_REF}.tar.gz"
fetch "$url" | tar -xz -C "$tmp" --strip-components=1 || die "download failed: $url"
[ -f "$tmp/generator/zshgen.py" ] || die "archive ${ZSHGEN_REF} does not contain the generator."

# When piped (curl | sh) stdin is not a terminal; reconnect it so the wizard can prompt.
if [ ! -t 0 ] && (: </dev/tty) 2>/dev/null; then
  exec </dev/tty
fi

python3 "$tmp/generator/zshgen.py" "$@"

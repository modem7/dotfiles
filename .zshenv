# One-shot bootstrap — runs once on first zsh login, then self-disables.
# Usage: drop this file as ~/.zshenv on a new machine (after installing zsh).
# It generates .zshrc, .zsh_plugins.txt and .p10k.zsh with zshgen (the modem7
# preset, plus the WakaTime plugin), installs WakaTime, merges bash history,
# then leaves a sentinel so it never runs again. To build your own config,
# run install.sh without --yes instead (see README: "Generate your own").
#
# Existing ~/.zshrc etc. that zshgen did not create are NOT replaced; re-run
# with ZSHGEN_FORCE=1 to back them up and replace them.
#
# NOTE: WakaTime API key is NOT included here — set it manually in ~/.wakatime.cfg
# after first login.

_BOOTSTRAP_SENTINEL="$HOME/.zshenv_bootstrapped"

# .zshenv is read by EVERY zsh, including `ssh host command`, scripts and
# forced-command workers. Only bootstrap in a real interactive terminal so
# non-interactive use stays silent and never blocks on a prompt.
if [[ -o interactive && -t 0 && -t 1 && ! -f "$_BOOTSTRAP_SENTINEL" ]]; then
  echo "=== Bootstrap: starting zsh setup ==="

  # 0. Check prerequisites
  echo ">>> Checking prerequisites..."
  _missing=()
  for _cmd in zsh git python3 wget; do
    if ! command -v "$_cmd" &>/dev/null; then
      _missing+=("$_cmd")
    fi
  done
  if [[ ${#_missing[@]} -gt 0 ]]; then
    echo ">>> Missing required packages: ${_missing[*]}"
    if command -v apt-get &>/dev/null; then
      if read -q "?>>> Install them now with sudo apt-get? [y/N] "; then
        echo
        # noka: ZC1047 — intentional interactive sudo for this opt-in prereq install prompt
        if sudo apt-get update && sudo apt-get install -y "${_missing[@]}"; then
          echo ">>> Installed missing packages."
        else
          echo "ERROR: Failed to install missing packages automatically."
          echo "       Install manually: sudo apt-get install -y ${_missing[*]}"
          return 1
        fi
      else
        echo
        echo "ERROR: Missing required packages: ${_missing[*]}"
        echo "       Install manually: sudo apt-get install -y ${_missing[*]}"
        return 1
      fi
    else
      echo "ERROR: Missing required packages: ${_missing[*]}"
      echo "       Please install them and try again:"
      echo "       sudo apt-get install -y ${_missing[*]}"
      return 1
    fi
  fi
  echo ">>> Prerequisites OK"

  # 1. Generate dotfiles with zshgen (backs up anything it replaces)
  echo ">>> Generating dotfiles..."
  _zshgen_ref="${ZSHGEN_REF:-v1.0.0}"
  _zshgen_sh="$(mktemp)"
  if ! wget -q -O "$_zshgen_sh" "https://raw.githubusercontent.com/modem7/dotfiles/${_zshgen_ref}/install.sh" || [[ ! -s "$_zshgen_sh" ]]; then
    echo "ERROR: Failed to download install.sh (${_zshgen_ref}) — aborting bootstrap"
    rm -f "$_zshgen_sh"  # noka: ZC1059 — mktemp result, set just above
    return 1
  fi
  if ! ZSHGEN_REF="$_zshgen_ref" sh "$_zshgen_sh" --preset modem7 --add-plugin wakatime --yes ${ZSHGEN_FORCE:+--force}; then
    echo "ERROR: zshgen failed — aborting bootstrap (safe to retry)"
    rm -f "$_zshgen_sh"  # noka: ZC1059 — mktemp result, set just above
    return 1
  fi
  rm -f "$_zshgen_sh"  # noka: ZC1059 — mktemp result, set just above

  # 2. Install WakaTime CLI
  echo ">>> Installing WakaTime..."
  python3 -c "$(wget -q -O - https://raw.githubusercontent.com/wakatime/vim-wakatime/master/scripts/install_cli.py)"

  # 3. Merge bash history into zsh history
  echo ">>> Merging bash history..."
  if [[ -f ~/.bash_history ]]; then
    sort ~/.bash_history | uniq | awk '{print ": :0:;"$0}' >> ~/.zsh_history
  fi

  # 4. Set zsh as default shell
  # Compare the account's login shell (not $SHELL) by real path, so /bin/zsh
  # and /usr/bin/zsh count as the same. Accounts made with a locked password
  # (key-only login, passwordless sudo) cannot answer chsh's password prompt,
  # so use sudo when it needs no password, and plain chsh only otherwise.
  echo ">>> Setting zsh as default shell..."
  _zsh_path="$(command -v zsh)"
  _login_shell="$(getent passwd "$USER" 2>/dev/null | cut -d: -f7)"
  : "${_login_shell:=$SHELL}"
  if [[ "${_login_shell:A}" == "${_zsh_path:A}" ]]; then
    echo "    zsh is already the default shell."
  else
    # noka: ZC1047 — sudo -n never prompts; it is only used when it needs no password
    if sudo -n true 2>/dev/null; then
      # noka: ZC1047 — same non-interactive sudo as the check above
      sudo -n chsh -s "$_zsh_path" "$USER"
    else
      chsh -s "$_zsh_path"
    fi
    if (( $? == 0 )); then
      echo "    Default shell changed to zsh — takes effect on next login."
    else
      echo "    Could not change shell automatically."
      echo "    Run manually: sudo chsh -s $_zsh_path $USER"
    fi
  fi

  # 5. Mark bootstrap as complete
  touch "$_BOOTSTRAP_SENTINEL"
  echo "=== Bootstrap complete! ==="
  echo "    Remember to add your WakaTime API key to ~/.wakatime.cfg"
  echo "    Log off and back on (or run: exec zsh) to load your new config."
fi

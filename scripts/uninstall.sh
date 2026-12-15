#!/usr/bin/env bash
# Remove hermes-remote and restore a plain local `hermes`. Configuration is left in place.
set -euo pipefail

share="${HERMES_REMOTE_HOME:-$HOME/.local/share/hermes-remote}"
rm -f "$HOME/.local/bin/hermes-remote"
# shellcheck disable=SC2016 # the written script must keep $HOME literal
printf '#!/bin/sh\nexec "$HOME/.hermes/hermes-agent/.hermes/bin/hermes" "$@"\n' >"$HOME/.local/bin/hermes"
chmod +x "$HOME/.local/bin/hermes"
if [ -f "$HOME/.zshenv" ]; then
  grep -vF "# hermes-remote" "$HOME/.zshenv" >"$HOME/.zshenv.tmp" || true
  mv "$HOME/.zshenv.tmp" "$HOME/.zshenv"
fi
rm -rf "$share"
echo "Uninstalled. Configuration kept in ${XDG_CONFIG_HOME:-$HOME/.config}/hermes-remote"

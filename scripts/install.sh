#!/usr/bin/env bash
# Idempotent installer: copies the project to ~/.local/share/hermes-remote and activates the wrapper.
set -euo pipefail

src="$(cd "$(dirname "$0")/.." && pwd)"
share="${HERMES_REMOTE_HOME:-$HOME/.local/share/hermes-remote}"
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/hermes-remote"
config="$config_dir/config.env"
target="$HOME/.local/bin/hermes"
marker="hermes-remote-wrapper"

mkdir -p "$share" "$config_dir" "$HOME/.local/bin"
if [ ! -f "$config" ]; then
  cp "$src/examples/config.env" "$config"
  echo "Created $config: edit it, then run the installer again."
fi

# Keep the real local hermes before replacing it.
if [ -e "$target" ] && ! grep -q "$marker" "$target"; then
  cp "$target" "$share/hermes.real"
fi

rm -rf "${share:?}/bin" "${share:?}/lib" "${share:?}/src"
cp -R "$src/bin" "$src/lib" "$src/src" "$src/VERSION" "$share/"
chmod +x "$share"/bin/*
cp "$share/bin/hermes" "$target"
chmod +x "$target"
ln -sf "$share/bin/hermes-remote" "$HOME/.local/bin/hermes-remote"

# Survive `hermes update`: our bin directory goes first in zsh's PATH (also non-interactive shells).
# shellcheck disable=SC2016 # the line must stay literal; it is expanded by the user's shell
line='export PATH="$HOME/.local/share/hermes-remote/bin:$PATH" # hermes-remote'
grep -qF "# hermes-remote" "$HOME/.zshenv" 2>/dev/null || printf '\n%s\n' "$line" >>"$HOME/.zshenv"

echo "Installed hermes-remote $(cat "$share/VERSION"). Verify with: hermes-remote check"

# shellcheck shell=bash
# Shared helpers for the hermes-remote scripts. Sourced, never executed.

readonly HERMES_REMOTE_MARKER="hermes-remote-wrapper"
HERMES_REMOTE_HOME="${HERMES_REMOTE_HOME:-$HOME/.local/share/hermes-remote}"
HERMES_REMOTE_CONFIG="${HERMES_REMOTE_CONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/hermes-remote/config.env}"

# shellcheck disable=SC1090
[ -f "$HERMES_REMOTE_CONFIG" ] && . "$HERMES_REMOTE_CONFIG"

: "${HERMES_REMOTE_AGENT:=default}"
: "${HERMES_REMOTE_CONNECTION_ID:=}"
: "${HERMES_REMOTE_HOST:=}"
: "${HERMES_REMOTE_DEVICE:=off}"
export HERMES_REMOTE_AGENT HERMES_REMOTE_CONNECTION_ID HERMES_REMOTE_HOST HERMES_REMOTE_DEVICE

die() {
  echo "hermes-remote: $*" >&2
  exit 1
}

# Print the real (local) Hermes binary: the first candidate that is not one of our wrappers.
real_hermes() {
  local candidate
  for candidate in \
    "${HERMES_REMOTE_REAL:-}" \
    "$HOME/.hermes/hermes-agent/.hermes/bin/hermes" \
    "$HERMES_REMOTE_HOME/hermes.real"; do
    if [ -n "$candidate" ] && [ -x "$candidate" ] && ! grep -q "$HERMES_REMOTE_MARKER" "$candidate" 2>/dev/null; then
      echo "$candidate"
      return 0
    fi
  done
  die "cannot find the real local hermes (set HERMES_REMOTE_REAL)"
}

# Print a Python from Hermes' own environments that has the proxy's dependencies.
hermes_python() {
  local candidate
  for candidate in "$HOME"/.hermes/installs/*/environments/*/venv/bin/python3; do
    if [ -x "$candidate" ] && "$candidate" -c "import httpx, websockets" 2>/dev/null; then
      echo "$candidate"
      return 0
    fi
  done
  die "cannot find Hermes' Python environment (needs httpx and websockets)"
}

# Run a hermes_remote subcommand with Hermes' Python.
run_module() {
  local py
  py="$(hermes_python)" || exit 1
  PYTHONPATH="$HERMES_REMOTE_HOME/src${PYTHONPATH:+:$PYTHONPATH}" \
    "$py" -m hermes_remote "$@"
}

#!/usr/bin/env bash
# Routing tests for bin/hermes using stub binaries in a throwaway HOME.
set -uo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

export HOME="$tmp/home"
export HERMES_REMOTE_HOME="$tmp/share"
export HERMES_REMOTE_CONFIG="$tmp/none.env"
mkdir -p "$HOME" "$HERMES_REMOTE_HOME/bin" "$HERMES_REMOTE_HOME/lib"
cp "$root/lib/common.sh" "$HERMES_REMOTE_HOME/lib/"

printf '#!/bin/sh\necho "REAL $*"\n' >"$tmp/real"
printf '#!/bin/sh\necho "BRIDGE"\n' >"$HERMES_REMOTE_HOME/bin/hermes-acp-bridge"
chmod +x "$tmp/real" "$HERMES_REMOTE_HOME/bin/hermes-acp-bridge"
export HERMES_REMOTE_REAL="$tmp/real"

failures=0
expect() { # description, expected, actual
  if [ "$2" = "$3" ]; then echo "ok   $1"; else
    echo "FAIL $1: expected '$2', got '$3'"
    failures=$((failures + 1))
  fi
}

wrapper="$root/bin/hermes"
expect "management commands go to the real hermes" "REAL config show" "$("$wrapper" config show)"
expect "update goes to the real hermes" "REAL update" "$("$wrapper" update)"
expect "acp goes to the ACP bridge" "BRIDGE" "$("$wrapper" acp)"
expect "acp after global flags goes to the bridge" "BRIDGE" "$("$wrapper" --yolo acp)"
expect "HERMES_REMOTE_LOCAL forces the real hermes" "REAL chat -q hi" "$(HERMES_REMOTE_LOCAL=1 "$wrapper" chat -q hi)"
out="$("$wrapper" chat 2>&1)"
case "$out" in
  *"not configured"*) echo "ok   chat without configuration fails clearly" ;;
  *) echo "FAIL chat without configuration: $out"; failures=$((failures + 1)) ;;
esac

[ "$failures" -eq 0 ] || { echo "$failures failure(s)"; exit 1; }
echo "all wrapper tests passed"

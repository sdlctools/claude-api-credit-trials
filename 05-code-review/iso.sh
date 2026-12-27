#!/bin/sh
# Runs a command with dream pointed away from the human's real settings, archive, sessions and claude,
# the way tests/conftest.py does. Copied into the throwaway checkout as ./iso for the verification run.
T="${ISO_DIR:-/tmp/dream-verify-env}"
mkdir -p "$T/config" "$T/data" "$T/claude" "$T/home"
export XDG_CONFIG_HOME="$T/config" XDG_DATA_HOME="$T/data" CLAUDE_CONFIG_DIR="$T/claude" HOME="$T/home" \
       DREAM_CLAUDE="$T/no-claude" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 TZ=UTC
exec "$@"

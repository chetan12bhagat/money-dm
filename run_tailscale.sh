#!/bin/bash
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export HOME="${HOME:-/Users/chetanbhagat}"

TAILSCALE_BIN="/opt/homebrew/opt/tailscale/bin/tailscale"
TAILSCALED_BIN="/opt/homebrew/opt/tailscale/bin/tailscaled"
STATEDIR="$HOME/.tailscale-data"
SOCKET="$HOME/.tailscaled.socket"
EXPECTED_HOST="chetans-air"

mkdir -p "$STATEDIR"

# exec replaces this shell with tailscaled, preserving $$ as tailscaled's PID
TAILSCALED_PID=$$

# Background watchdog: once tailscaled is connected, pin hostname to chetans-air
# and ensure Funnel stays enabled for port 5001. Exits automatically if tailscaled stops.
(
  sleep 4
  while kill -0 "$TAILSCALED_PID" 2>/dev/null; do
    if "$TAILSCALE_BIN" --socket="$SOCKET" status >/dev/null 2>&1; then
      CURRENT_STATUS="$("$TAILSCALE_BIN" --socket="$SOCKET" status 2>/dev/null | head -n 1)"
      if ! echo "$CURRENT_STATUS" | grep -q "$EXPECTED_HOST"; then
        "$TAILSCALE_BIN" --socket="$SOCKET" set --hostname="$EXPECTED_HOST" >/dev/null 2>&1 || true
      fi
      FUNNEL_OUT="$("$TAILSCALE_BIN" --socket="$SOCKET" funnel status 2>/dev/null)"
      if ! echo "$FUNNEL_OUT" | grep -q "https://${EXPECTED_HOST}.*ts.net" || ! echo "$FUNNEL_OUT" | grep -q "127.0.0.1:5001"; then
        "$TAILSCALE_BIN" --socket="$SOCKET" funnel --bg 5001 >/dev/null 2>&1 || true
      fi
    fi
    for _ in 1 2 3 4 5 6; do
      kill -0 "$TAILSCALED_PID" 2>/dev/null || exit 0
      sleep 10
    done
  done
) &

exec "$TAILSCALED_BIN" -statedir "$STATEDIR" -socket "$SOCKET" -tun userspace-networking

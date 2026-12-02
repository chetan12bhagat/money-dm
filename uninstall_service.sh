#!/bin/bash
set -e
PLIST_NAME="com.linkedin-automator.plist"
TARGET_PLIST="$HOME/Library/LaunchAgents/$PLIST_NAME"
TS_PLIST_NAME="com.linkedin-automator.tailscale.plist"
TS_TARGET_PLIST="$HOME/Library/LaunchAgents/$TS_PLIST_NAME"

echo "🛑 Uninstalling LinkedIn Automator launchd services..."

if [ -f "$TARGET_PLIST" ]; then
    launchctl bootout "gui/$(id -u)/com.linkedin-automator" 2>/dev/null || launchctl unload "$TARGET_PLIST" 2>/dev/null || true
    rm -f "$TARGET_PLIST"
    echo "✅ Backend service uninstalled."
else
    echo "⚠️ Backend service plist not found at $TARGET_PLIST"
fi

if [ -f "$TS_TARGET_PLIST" ]; then
    launchctl bootout "gui/$(id -u)/com.linkedin-automator.tailscale" 2>/dev/null || launchctl unload "$TS_TARGET_PLIST" 2>/dev/null || true
    rm -f "$TS_TARGET_PLIST"
    echo "✅ Tailscale service uninstalled."
else
    echo "⚠️ Tailscale service plist not found at $TS_TARGET_PLIST"
fi

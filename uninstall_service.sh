#!/bin/bash
set -e
PLIST_NAME="com.linkedin-automator.plist"
TARGET_PLIST="$HOME/Library/LaunchAgents/$PLIST_NAME"

echo "🛑 Uninstalling LinkedIn Automator launchd service..."
if [ -f "$TARGET_PLIST" ]; then
    launchctl unload "$TARGET_PLIST" 2>/dev/null || true
    rm -f "$TARGET_PLIST"
    echo "✅ Service uninstalled and removed from LaunchAgents."
else
    echo "⚠️ Service plist not found at $TARGET_PLIST"
fi

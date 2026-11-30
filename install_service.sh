#!/bin/bash
set -e
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

PLIST_NAME="com.linkedin-automator.plist"
PLIST_SRC="$DIR/$PLIST_NAME"
TARGET_DIR="$HOME/Library/LaunchAgents"
TARGET_PLIST="$TARGET_DIR/$PLIST_NAME"

echo "📦 Installing LinkedIn Automator launchd service..."

mkdir -p "$TARGET_DIR"
chmod +x "$DIR/run_backend.sh"

# Update paths in plist dynamically
cat <<EOF > "$PLIST_SRC"
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.linkedin-automator</string>
    <key>ProgramArguments</key>
    <array>
        <string>/bin/bash</string>
        <string>$DIR/run_backend.sh</string>
    </array>
    <key>WorkingDirectory</key>
    <string>$DIR</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>$DIR/backend_service.log</string>
    <key>StandardErrorPath</key>
    <string>$DIR/backend_service.log</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    </dict>
</dict>
</plist>
EOF

# Unload previous service if loaded
launchctl bootout "gui/$(id -u)/com.linkedin-automator" 2>/dev/null || launchctl unload "$TARGET_PLIST" 2>/dev/null || true

# Copy plist to LaunchAgents
cp "$PLIST_SRC" "$TARGET_PLIST"

# Load the service
launchctl bootstrap "gui/$(id -u)" "$TARGET_PLIST" 2>/dev/null || launchctl load "$TARGET_PLIST" 2>/dev/null || true

echo "✅ Service com.linkedin-automator installed at $TARGET_PLIST"
echo "📄 Logs: $DIR/backend_service.log"

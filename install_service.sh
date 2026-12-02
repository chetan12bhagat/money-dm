#!/bin/bash
set -e
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

PLIST_NAME="com.linkedin-automator.plist"
PLIST_SRC="$DIR/$PLIST_NAME"
TS_PLIST_NAME="com.linkedin-automator.tailscale.plist"
TS_PLIST_SRC="$DIR/$TS_PLIST_NAME"

TARGET_DIR="$HOME/Library/LaunchAgents"
TARGET_PLIST="$TARGET_DIR/$PLIST_NAME"
TS_TARGET_PLIST="$TARGET_DIR/$TS_PLIST_NAME"
TS_DATA_DIR="$HOME/.tailscale-data"

echo "📦 Installing LinkedIn Automator launchd services..."

mkdir -p "$TARGET_DIR" "$TS_DATA_DIR"
chmod +x "$DIR/run_backend.sh" "$DIR/run_tailscale.sh"
cp "$DIR/run_tailscale.sh" "$TS_DATA_DIR/run_tailscale.sh"
chmod +x "$TS_DATA_DIR/run_tailscale.sh"

# Update paths in backend plist dynamically
cat <<EOF > "$PLIST_SRC"
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.linkedin-automator</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/osascript</string>
        <string>-e</string>
        <string>do shell script "/bin/bash $DIR/run_backend.sh &gt;&gt; $DIR/backend_service.log 2&gt;&amp;1"</string>
    </array>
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
        <key>HOME</key>
        <string>$HOME</string>
        <key>PATH</key>
        <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
        <key>CHROMEDRIVER_PATH</key>
        <string>/Users/chetanbhagat/.cache/selenium/chromedriver/mac-arm64/158.0.8127.88/chromedriver</string>
    </dict>
</dict>
</plist>
EOF

# Update paths in tailscale plist dynamically
cat <<EOF > "$TS_PLIST_SRC"
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.linkedin-automator.tailscale</string>
    <key>ProgramArguments</key>
    <array>
        <string>/bin/bash</string>
        <string>$TS_DATA_DIR/run_tailscale.sh</string>
    </array>
    <key>WorkingDirectory</key>
    <string>$HOME</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>$TS_DATA_DIR/tailscaled.log</string>
    <key>StandardErrorPath</key>
    <string>$TS_DATA_DIR/tailscaled.log</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>HOME</key>
        <string>$HOME</string>
        <key>PATH</key>
        <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    </dict>
</dict>
</plist>
EOF

# Unload previous services if loaded
launchctl bootout "gui/$(id -u)/com.linkedin-automator" 2>/dev/null || launchctl unload "$TARGET_PLIST" 2>/dev/null || true
launchctl bootout "gui/$(id -u)/com.linkedin-automator.tailscale" 2>/dev/null || launchctl unload "$TS_TARGET_PLIST" 2>/dev/null || true

# Copy plists to LaunchAgents
cp "$PLIST_SRC" "$TARGET_PLIST"
cp "$TS_PLIST_SRC" "$TS_TARGET_PLIST"

# Load the services
launchctl bootstrap "gui/$(id -u)" "$TARGET_PLIST" 2>/dev/null || launchctl load "$TARGET_PLIST" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$TS_TARGET_PLIST" 2>/dev/null || launchctl load "$TS_TARGET_PLIST" 2>/dev/null || true

echo "✅ Services installed:"
echo "   - $TARGET_PLIST (logs: $DIR/backend_service.log)"
echo "   - $TS_TARGET_PLIST (logs: $TS_DATA_DIR/tailscaled.log)"

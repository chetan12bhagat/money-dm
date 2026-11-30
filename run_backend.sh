#!/bin/bash
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
export HOME="/Users/chetanbhagat"
export CHROMEDRIVER_PATH="/Users/chetanbhagat/.cache/selenium/chromedriver/mac-arm64/158.0.8127.88/chromedriver"

exec /usr/bin/caffeinate -i .venv/bin/python3 server.py

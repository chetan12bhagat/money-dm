#!/bin/bash
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

if [ -f ".env" ]; then
    set -a
    source .env
    set +a
fi

exec /usr/bin/caffeinate -i .venv/bin/python3 server.py

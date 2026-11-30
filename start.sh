#!/bin/bash
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

echo "============================================"
echo " Starting LinkedIn Automation Bot System..."
echo "============================================"

# Ensure node is in PATH if present in user home
if [ -d "$HOME/.nodejs/bin" ]; then
    export PATH="$HOME/.nodejs/bin:$PATH"
fi

# Ensure venv exists
if [ ! -d ".venv" ]; then
    echo "[1/3] Creating virtualenv..."
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
fi

# Ensure ui is built
if [ ! -d "ui/dist" ]; then
    echo "[2/3] Building UI..."
    cd ui && npm run build && cd ..
fi

echo "[3/3] Launching Backend and Frontend..."
.venv/bin/python3 server.py &
BACKEND_PID=$!

cd ui && npm run dev &
FRONTEND_PID=$!
cd ..

cleanup() {
    echo "Stopping servers..."
    kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
}
trap cleanup EXIT INT TERM

sleep 2

# Open in browser
if which open >/dev/null 2>&1; then
    open "http://localhost:5173"
elif which xdg-open >/dev/null 2>&1; then
    xdg-open "http://localhost:5173"
fi

echo "Bot Web Interface is running at http://localhost:5173 (and http://localhost:5001)"
echo "Press Ctrl+C to stop."
wait

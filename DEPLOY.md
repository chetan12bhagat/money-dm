# Deployment & Operations Guide: LinkedIn Automator

## 1. System Architecture

```mermaid
flowchart LR
    User[User Browser] -->|HTTPS| Vercel[Vercel Frontend\n(linkedin-automator-phi.vercel.app)]
    Vercel -->|HTTPS API Requests\n(X-API-Key)| Funnel[Tailscale Funnel\n(chetans-air.tailb131b2.ts.net)]
    Funnel -->|Proxy to Port 5001| Backend[Flask API Server\n(caffeinate -i .venv/bin/python3 server.py)]
    Backend -->|Selenium WebDriver| Chrome[Visible Chrome\n(LinkedIn Automator)]
```

- **Frontend**: Vite + React Single-Page Application deployed to Vercel at `https://linkedin-automator-phi.vercel.app`. Connected directly to the GitHub repository for continuous deployment on push.
- **Backend API**: Flask API running on macOS (port 5001), kept awake via `caffeinate -i` and managed by a launchd agent.
- **Public Tunnel**: Tailscale Funnel securely exposing local port 5001 over free public HTTPS (`https://chetans-air.tailb131b2.ts.net`) with an automatic Let's Encrypt TLS certificate.
- **Security**: Protected with mandatory `X-API-Key` headers on all `/api/*` endpoints, masked profile passwords (`••••••••`), and strict CORS origin validation.

---

## 2. Live URLs & Credentials

| Component | URL / Value |
|---|---|
| **Vercel Frontend** | [https://linkedin-automator-phi.vercel.app](https://linkedin-automator-phi.vercel.app) |
| **Backend Public API (Tailscale Funnel)** | `https://chetans-air.tailb131b2.ts.net` |
| **Local Backend API** | `http://127.0.0.1:5001` |
| **GitHub Private Repository** | [https://github.com/chetan12bhagat/linkedin-automator](https://github.com/chetan12bhagat/linkedin-automator) |
| **Backend API Key** | `V0xvFtCz3vSmgcRGIAWnrr7BXGnZtr06maAP4d-koD4` |

---

## 3. How to Update

### Frontend Updates
Frontend deploys are fully automated via GitHub:
1. Make your changes in `ui/src/` (or run `npm run build` to verify locally).
2. Commit and push:
   ```bash
   git add -A
   git commit -m "update frontend UI"
   git push origin main
   ```
3. Vercel automatically detects the push and deploys the new version within 20 seconds.

### Backend Updates
1. Pull the latest code on your Mac:
   ```bash
   git pull origin main
   ```
2. If dependencies changed:
   ```bash
   .venv/bin/pip install -r requirements.txt
   ```
3. Restart the backend service:
   ```bash
   ./run_backend.sh
   ```

---

## 4. How to Manage the Service & View Logs

### Viewing Logs
- **Backend Service Output**:
  ```bash
  tail -f backend_service.log
  ```
- **Bot Automation Detailed Log**:
  ```bash
  tail -f linkedin_bot.log
  ```
- **Tailscale Daemon Log**:
  ```bash
  tail -f ~/.tailscale-data/tailscaled.log
  ```

### Checking Service Health
- **Local Health Check**:
  ```bash
  curl http://127.0.0.1:5001/health
  ```
- **Public Funnel Health Check**:
  ```bash
  curl https://chetans-air.tailb131b2.ts.net/health
  ```
- **Authorized Test Request**:
  ```bash
  curl -H "X-API-Key: V0xvFtCz3vSmgcRGIAWnrr7BXGnZtr06maAP4d-koD4" https://chetans-air.tailb131b2.ts.net/api/profiles
  ```

### Restarting Tailscale Funnel (e.g., after system reboot)
1. Ensure the userspace daemon is running:
   ```bash
   /opt/homebrew/opt/tailscale/bin/tailscaled -statedir $HOME/.tailscale-data -socket $HOME/.tailscaled.socket -tun userspace-networking &
   ```
2. Enable the funnel proxy:
   ```bash
   tailscale --socket=$HOME/.tailscaled.socket funnel --bg 5001
   ```
3. Check status:
   ```bash
   tailscale --socket=$HOME/.tailscaled.socket status
   ```

---

## 5. How to Change or Reset the PIN

If you ever need to change your application PIN:
1. Run the secure PIN setup script on your Mac:
   ```bash
   .venv/bin/python3 set_pin.py
   ```
2. Enter your new 5-digit PIN when prompted (input is hidden).
3. The script securely salts and hashes the PIN using PBKDF2-HMAC-SHA256 (250,000 iterations) and updates `APP_PIN_HASH` and `APP_SECRET` in `.env`.
4. Restart the backend service on your Mac (`./run_backend.sh`).
5. Open the frontend and log in with your new PIN.

---

## 6. Troubleshooting

### 1. Mac Goes to Sleep
- Ensure you set macOS settings:
  - **System Settings → Displays → Advanced...**: Turn ON **Prevent automatic sleeping on power adapter when the display is off**.
  - **System Settings → Energy Saver**: Turn ON **Wake for network access**.
- The backend runner script uses `caffeinate -i` which asserts power assertion to prevent idle system sleep while the server process runs.

### 2. "Backend Communication Error" or Connection Refused
- Check if the backend is running locally: `curl http://127.0.0.1:5001/health`.
- If not running, start it: `./run_backend.sh`.
- Check if Tailscale Funnel is active: `tailscale --socket=$HOME/.tailscaled.socket status`.

### 3. "Authentication Error (401)" or "Invalid PIN"
- Ensure you entered the correct 5-digit PIN configured in `.env`.
- If you were locked out due to 5 consecutive failed attempts, wait for the lockout countdown (starts at 15 minutes) or reset rate limiting by restarting the backend.

### 4. CORS Error in Browser Console
- Check `.env` on your Mac: `ALLOWED_ORIGINS` must include `https://linkedin-automator-phi.vercel.app`.
- If you access via a custom domain or preview URL, add that URL to `ALLOWED_ORIGINS` in `.env` and restart the backend.

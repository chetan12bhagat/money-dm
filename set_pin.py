#!/usr/bin/env python3
"""
Secure PIN Setter for LinkedIn Automator.
Generates a salted PBKDF2-HMAC-SHA256 hash (250,000 iterations)
and writes APP_PIN_HASH and APP_SECRET to .env.
Never prints or logs the raw PIN.
"""

import os
import sys
import getpass
import hashlib
import secrets
import argparse

ITERATIONS = 250000

def hash_pin(pin: str) -> str:
    if not (pin.isdigit() and len(pin) == 5):
        raise ValueError("PIN must be exactly 5 digits.")
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt.encode("utf-8"), ITERATIONS)
    return f"pbkdf2:sha256:{ITERATIONS}${salt}${dk.hex()}"

def update_env_file(env_path: str, pin_hash: str, secret: str):
    env_vars = {}
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line_strip = line.strip()
                if line_strip and not line_strip.startswith("#") and "=" in line_strip:
                    k, v = line_strip.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip("'\"")
                    env_vars[k] = v

    env_vars["APP_PIN_HASH"] = pin_hash
    if "APP_SECRET" not in env_vars or not env_vars["APP_SECRET"]:
        env_vars["APP_SECRET"] = secret

    # Rewrite .env
    lines = []
    lines.append("# Local Environment Configuration (Ignored by git)")
    for k, v in env_vars.items():
        if "$" in v or " " in v:
            lines.append(f"{k}='{v}'")
        else:
            lines.append(f"{k}={v}")
    lines.append("")

    with open(env_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

def main():
    parser = argparse.ArgumentParser(description="Set application PIN.")
    parser.add_argument("--pin", help="5-digit PIN (optional, will prompt securely if omitted)")
    args = parser.parse_args()

    if args.pin:
        pin = args.pin.strip()
    elif not sys.stdin.isatty():
        pin = sys.stdin.read().strip()
    else:
        pin = getpass.getpass("Enter 5-digit PIN (hidden): ").strip()

    if not (pin.isdigit() and len(pin) == 5):
        print("❌ Error: PIN must be exactly 5 digits (0-9).", file=sys.stderr)
        sys.exit(1)

    pin_hash = hash_pin(pin)
    secret = secrets.token_urlsafe(32)
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    update_env_file(env_path, pin_hash, secret)
    print("✅ PIN hash and APP_SECRET successfully configured in .env.")

if __name__ == "__main__":
    main()

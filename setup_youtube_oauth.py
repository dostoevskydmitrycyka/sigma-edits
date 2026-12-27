#!/usr/bin/env python3
"""
setup_youtube_oauth.py - One-time helper to generate YOUTUBE_REFRESH_TOKEN for GitHub Secrets.

Usage:
  1. In Google Cloud Console, enable "YouTube Data API v3".
  2. Create an OAuth 2.0 Client ID of type "Desktop app".
  3. Run:
       YOUTUBE_CLIENT_ID="..." YOUTUBE_CLIENT_SECRET="..." python3 setup_youtube_oauth.py
  4. Approve in your browser.
  5. Copy the printed YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, and YOUTUBE_REFRESH_TOKEN
     into your GitHub repo -> Settings -> Secrets and variables -> Actions.
"""

import http.server
import os
import secrets
import sys
import urllib.parse
import webbrowser

import requests

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPES = "https://www.googleapis.com/auth/youtube.upload"
PORT = 8765
REDIRECT_URI = f"http://127.0.0.1:{PORT}/callback"


def main():
    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    if not client_id:
        client_id = input("Enter YOUTUBE_CLIENT_ID: ").strip()
    if not client_secret:
        client_secret = input("Enter YOUTUBE_CLIENT_SECRET: ").strip()
    if not (client_id and client_secret):
        sys.exit("Both YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET are required.")

    state = secrets.token_urlsafe(16)
    params = {
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    url = f"{AUTH_URL}?{urllib.parse.urlencode(params)}"
    captured = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if qs.get("state", [""])[0] != state:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"Invalid OAuth state.")
                return
            captured["code"] = qs.get("code", [""])[0]
            captured["error"] = qs.get("error", [""])[0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Authorization received! You can close this tab.")

        def log_message(self, format, *args):
            return

    server = http.server.HTTPServer(("127.0.0.1", PORT), Handler)
    print(f"\nOpening browser for Google YouTube authorization...\nIf it does not open, visit:\n{url}\n")
    webbrowser.open(url)
    server.handle_request()
    server.server_close()

    if captured.get("error"):
        sys.exit(f"OAuth error: {captured['error']}")
    code = captured.get("code")
    if not code:
        sys.exit("No authorization code received.")

    resp = requests.post(
        TOKEN_URL,
        data={
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": REDIRECT_URI,
            "grant_type": "authorization_code",
        },
        timeout=30,
    )
    if resp.status_code != 200:
        sys.exit(f"Token exchange failed ({resp.status_code}): {resp.text}")
    tokens = resp.json()
    refresh_token = tokens.get("refresh_token")
    if not refresh_token:
        sys.exit("No refresh_token returned. Revoke app access in Google Account and re-run with prompt=consent.")

    print("\n=== Add these 3 secrets in GitHub Repo -> Settings -> Secrets and variables -> Actions ===")
    print(f"YOUTUBE_CLIENT_ID     = {client_id}")
    print(f"YOUTUBE_CLIENT_SECRET = {client_secret}")
    print(f"YOUTUBE_REFRESH_TOKEN = {refresh_token}")
    print("=======================================================================================\n")


if __name__ == "__main__":
    main()

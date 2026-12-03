"""Run this ONCE on your laptop to get a Gmail refresh token for sending OTP emails
through the Gmail API (HTTPS). Render's free plan blocks SMTP, but not HTTPS.

    py get_gmail_token.py

It asks for the OAuth Client ID and Client Secret (Google Cloud > APIs & Services >
Credentials > OAuth client ID > Desktop app), opens your browser, and after you allow
access it prints GMAIL_REFRESH_TOKEN. Paste the three values into Render's
Environment settings (and your .env if you want to test locally).
"""
import json
import secrets
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 8765
REDIRECT = f"http://localhost:{PORT}"
SCOPE = "https://www.googleapis.com/auth/gmail.send"


def main():
    client_id = input("GMAIL_CLIENT_ID: ").strip()
    client_secret = input("GMAIL_CLIENT_SECRET: ").strip()
    state = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": REDIRECT, "response_type": "code",
        "scope": SCOPE, "access_type": "offline", "prompt": "consent", "state": state,
    })
    result = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            result.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h2>Done. You can close this tab and go back to the terminal.</h2>")

        def log_message(self, *args):
            pass

    print("\nOpening your browser. Sign in with the Gmail account that will send the OTPs.")
    print("If it does not open, copy this link into the browser:\n" + url + "\n")
    webbrowser.open(url)
    HTTPServer(("localhost", PORT), Handler).handle_request()

    if result.get("state") != state or "code" not in result:
        raise SystemExit(f"Sign-in failed: {result.get('error', 'no code received')}")

    data = urllib.parse.urlencode({
        "code": result["code"], "client_id": client_id, "client_secret": client_secret,
        "redirect_uri": REDIRECT, "grant_type": "authorization_code",
    }).encode()
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", data=data, timeout=20) as r:
        tokens = json.loads(r.read())
    if "refresh_token" not in tokens:
        raise SystemExit("No refresh token returned. Remove the app's access at "
                         "https://myaccount.google.com/permissions and run this again.")
    print("\nAdd these to Render > Environment (keep them secret, never commit them):\n")
    print(f"GMAIL_CLIENT_ID={client_id}")
    print(f"GMAIL_CLIENT_SECRET={client_secret}")
    print(f"GMAIL_REFRESH_TOKEN={tokens['refresh_token']}")


if __name__ == "__main__":
    main()

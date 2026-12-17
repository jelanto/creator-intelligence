"""One-time Gmail setup for the OTP emails. Run it on your laptop:

    py setup_gmail.py                      full setup (sign in, test email, save to .env)
    py setup_gmail.py --test you@mail.com  only send a test email with the values already in .env

Full setup:
  1. Reads the OAuth client file you downloaded from Google Cloud (client_secret_....json,
     type "Desktop app"). Put it in this folder, or pass its path: py setup_gmail.py path\\to\\file.json
  2. Opens your browser so you can sign in with the Gmail account that will send the codes.
  3. Sends a test email to that account, so you know it works before deploying.
  4. Writes GMAIL_SENDER, GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET and GMAIL_REFRESH_TOKEN into .env.
Then copy those four lines from .env into Render > Environment. Never paste them into a chat.
"""
import base64
import glob
import json
import os
import secrets
import socket
import sys
import urllib.parse
import webbrowser
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, HTTPServer

from ci import mailer

HERE = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(HERE, ".env")
SCOPES = "openid email https://www.googleapis.com/auth/gmail.send"
KEYS = ("GMAIL_SENDER", "GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN")


def fail(message):
    print("\nSETUP STOPPED: " + message + "\n")
    sys.exit(1)


def find_client_file():
    if len(sys.argv) > 1 and sys.argv[1].endswith(".json"):
        return sys.argv[1]
    candidates = glob.glob(os.path.join(HERE, "client_secret*.json"))
    candidates += glob.glob(os.path.join(os.path.expanduser("~"), "Downloads", "client_secret*.json"))
    if not candidates:
        fail("No client_secret*.json found. Download it from Google Cloud > Google Auth Platform > "
             "Clients (type 'Desktop app') and put it in this folder.")
    newest = max(candidates, key=os.path.getmtime)
    print(f"Using OAuth client file: {newest}")
    return newest


def read_client(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if "installed" not in data:
        fail("This client is not a 'Desktop app'. Create a new OAuth client of type Desktop app and download it.")
    return data["installed"]["client_id"], data["installed"]["client_secret"]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def sign_in(client_id, client_secret):
    port = free_port()
    redirect = f"http://127.0.0.1:{port}"
    state = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": redirect, "response_type": "code", "scope": SCOPES,
        "access_type": "offline", "prompt": "consent", "state": state,
    })
    result = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            result.update({k: v[0] for k, v in query.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h2>Done. Go back to the terminal.</h2>")

        def log_message(self, *args):
            pass

    print("\nOpening your browser. Sign in with the Gmail account that should SEND the codes.")
    print("If Google says the app is not verified: click Advanced, then Go to ... (it is your own app).")
    print("Tick the permission to send email, then Continue.\n")
    print("If the browser does not open, paste this link into it:\n" + url + "\n")
    webbrowser.open(url)
    server = HTTPServer(("127.0.0.1", port), Handler)
    while "code" not in result and "error" not in result:
        server.handle_request()  # ignore favicon and other stray requests

    if result.get("error"):
        fail(f"Google returned '{result['error']}'. Run the script again and allow access.")
    if result.get("state") != state:
        fail("Security check failed (state mismatch). Run the script again.")

    data = urllib.parse.urlencode({
        "code": result["code"], "client_id": client_id, "client_secret": client_secret,
        "redirect_uri": redirect, "grant_type": "authorization_code",
    }).encode()
    try:
        tokens = mailer._request(mailer.TOKEN_URL, data)
    except mailer.MailError as err:
        fail(str(err))
    if "gmail.send" not in tokens.get("scope", ""):
        fail("The 'send email' permission was not ticked. Run the script again and tick it.")
    if "refresh_token" not in tokens:
        fail("Google did not return a refresh token. Remove this app at "
             "https://myaccount.google.com/permissions and run the script again.")
    payload = tokens["id_token"].split(".")[1]
    email = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))["email"]
    return email, tokens["refresh_token"]


def send_test(config, to_email):
    msg = EmailMessage()
    msg["Subject"] = "Creator Intelligence: email is working"
    msg["From"] = config["GMAIL_SENDER"]
    msg["To"] = to_email
    msg.set_content("This test email was sent through the Gmail API. OTP emails will work.")
    mailer._token_cache["key"] = None
    mailer.send_message(config, msg)


def save_env(values):
    lines = open(ENV_PATH, encoding="utf-8").read().splitlines() if os.path.exists(ENV_PATH) else []
    old_keys = {"MAIL_USER", "MAIL_APP_PASSWORD", "BREVO_API_KEY", "MAIL_SENDER_EMAIL", "DEMO_SHOW_OTP"}
    kept = [l for l in lines if l.split("=", 1)[0].strip() not in set(KEYS) | old_keys]
    kept += [f"{k}={values[k]}" for k in KEYS]
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(kept) + "\n")


def test_only(to_email):
    from config import Config
    config = {k: getattr(Config, k, "") for k in KEYS}
    if not mailer.is_configured(config):
        fail("Gmail values are missing in .env. Run 'py setup_gmail.py' first.")
    try:
        send_test(config, to_email)
    except mailer.MailError as err:
        fail(str(err))
    print(f"\nTest email sent from {mailer.clean(config['GMAIL_SENDER'])} to {to_email}. Check the inbox (and Spam).\n")


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--test":
        return test_only(sys.argv[2])
    client_id, client_secret = read_client(find_client_file())
    email, refresh_token = sign_in(client_id, client_secret)
    values = {"GMAIL_SENDER": email, "GMAIL_CLIENT_ID": client_id,
              "GMAIL_CLIENT_SECRET": client_secret, "GMAIL_REFRESH_TOKEN": refresh_token}
    print(f"Signed in as {email}. Sending a test email to that address...")
    try:
        send_test(values, email)
    except mailer.MailError as err:
        fail(str(err))
    save_env(values)
    print(f"\nSUCCESS. Test email sent to {email} and the 4 Gmail values were saved in .env.")
    print("Next: open .env, copy the 4 lines starting with GMAIL_ into Render > Environment, and save.\n")


if __name__ == "__main__":
    main()

"""setup_email.py - connect your Gmail so the site can send the 6-digit codes.

Run it from the project folder:   python setup_email.py

It asks for the Gmail address and its App password, checks them with Gmail,
sends you a test email, and saves them in the .env file. The password is typed
hidden and is only ever stored in .env (which is never uploaded to GitHub).
"""

import getpass
import os
import re
import secrets

HERE = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(HERE, ".env")

print("""
Caspian Wings - email setup
---------------------------
You need a Gmail App password (16 letters). Your normal Gmail password will NOT work.
  1. Open https://myaccount.google.com/security and turn on 2-Step Verification.
  2. Open https://myaccount.google.com/apppasswords
  3. Type a name (e.g. Caspian Wings), click Create, and copy the 16 letters.
""")

address = input("Gmail address: ").strip()
if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", address):
    raise SystemExit("That doesn't look like an email address. Run the script again.")

password = getpass.getpass("App password (hidden while you type, then press Enter): ").replace(" ", "").strip()
if not re.fullmatch(r"[A-Za-z]{16}", password):
    print("Note: App passwords are usually 16 letters. Trying anyway...")

# Use these settings for the checks below
os.environ["MAIL_USERNAME"] = address
os.environ["MAIL_PASSWORD"] = password
from mailer import check_gmail_login, send_email  # noqa: E402  (reads the settings above)

print("\nChecking with Gmail...")
ok, problem = check_gmail_login()
if not ok:
    raise SystemExit("Not saved. " + problem)

print("Gmail accepted the App password. Sending you a test email...")
if not send_email(address, "Caspian Wings: email works", "Your site can now send emails.\n\nYou can delete this message."):
    raise SystemExit("Logged in, but the test email failed. Read the message above and try again.")

# Save to .env: keep every other line, replace the two mail lines, add a secret key if missing
lines = []
if os.path.exists(ENV_FILE):
    with open(ENV_FILE, encoding="utf-8") as file:
        lines = [line.rstrip("\n") for line in file
                 if not line.startswith(("MAIL_USERNAME=", "MAIL_PASSWORD="))]
lines += [f"MAIL_USERNAME={address}", f"MAIL_PASSWORD={password}"]
if not any(line.startswith("SECRET_KEY=") and "change-this" not in line for line in lines):
    lines = [line for line in lines if not line.startswith("SECRET_KEY=")]
    lines.append(f"SECRET_KEY={secrets.token_hex(32)}")
with open(ENV_FILE, "w", encoding="utf-8") as file:
    file.write("\n".join(lines) + "\n")

print(f"""
Done! Saved in .env. Check {address} for the test email (look in spam too).
Restart the site (Ctrl + C, then python app.py) and the codes will arrive by email.
On PythonAnywhere: upload this .env file into the airline folder and click Reload.
""")

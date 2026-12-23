"""test_email.py - check that Gmail sending works.

Run:  python test_email.py youremail@gmail.com
(To connect Gmail in the first place, run:  python setup_email.py)
"""

import sys

from envfile import load_env_file

load_env_file()
from mailer import check_gmail_login, mail_settings, send_email  # noqa: E402

if len(sys.argv) != 2:
    print("Usage: python test_email.py youremail@gmail.com")
    sys.exit(1)

ok, problem = check_gmail_login()
if not ok:
    print(problem)
    sys.exit(1)

print(f"Gmail login OK. Sending a test email from {mail_settings()[0]} to {sys.argv[1]} ...")
if send_email(sys.argv[1], "Caspian Wings test", "It works! Your site can send emails."):
    print("Sent! Check the inbox (and the spam folder).")
else:
    print("Not sent. Read the message above.")

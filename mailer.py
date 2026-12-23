"""mailer.py - sends emails (6-digit codes, booking confirmations) through Gmail.

The Gmail address and its App password are read from the .env file
(MAIL_USERNAME and MAIL_PASSWORD). The easiest way to make that file is:

    python setup_email.py

If email isn't set up, codes are shown on screen only while you run the site on
your own computer (python app.py). On the real server they are never shown.
"""

import os
import smtplib
import ssl
from email.message import EmailMessage
from html import escape

GMAIL_HOST = "smtp.gmail.com"


def mail_settings():
    """(Gmail address, App password) from the settings. Spaces in the password are removed,
    because Google shows App passwords in groups of four ("abcd efgh ijkl mnop")."""
    return (os.environ.get("MAIL_USERNAME", "").strip(),
            os.environ.get("MAIL_PASSWORD", "").replace(" ", "").strip())


def email_is_configured():
    username, password = mail_settings()
    return bool(username and password) and "yourproject" not in username


def _connect():
    """Open a logged-in connection to Gmail.
    Tries port 465 (SSL) first; some school and office networks block it, so then 587 (STARTTLS)."""
    username, password = mail_settings()
    context = ssl.create_default_context()
    try:
        server = smtplib.SMTP_SSL(GMAIL_HOST, 465, timeout=15, context=context)
    except (OSError, smtplib.SMTPException):
        server = smtplib.SMTP(GMAIL_HOST, 587, timeout=15)
        server.starttls(context=context)
    server.login(username, password)
    return server


def check_gmail_login():
    """Try to log in to Gmail. Returns (True, "") or (False, a plain explanation)."""
    if not email_is_configured():
        return False, "No Gmail settings found. Run: python setup_email.py"
    try:
        server = _connect()
        server.quit()
        return True, ""
    except smtplib.SMTPAuthenticationError:
        return False, ("Gmail refused the login. Use a 16-letter App password, not your normal Gmail "
                       "password. Turn on 2-Step Verification first, then make one at "
                       "https://myaccount.google.com/apppasswords")
    except (OSError, smtplib.SMTPException) as error:
        return False, (f"Could not reach Gmail ({error}). Check the internet connection; some school "
                       "or office networks block email. Try another network or a phone hotspot.")


def _html(text):
    """A simple branded version of the email: black, ivory and gold, like the site."""
    paragraphs = "".join(
        f'<p style="margin:0 0 14px;line-height:1.6">{escape(part).replace(chr(10), "<br>")}</p>'
        for part in text.split("\n\n"))
    return f"""<!doctype html><html><body style="margin:0;background:#f7f4ee;padding:32px 12px;
font-family:Helvetica,Arial,sans-serif;color:#0e0e10">
<table role="presentation" width="100%" style="max-width:520px;margin:0 auto;background:#fffdf9;
border:1px solid #e6e0d4"><tr><td style="padding:28px 32px;border-bottom:1px solid #e6e0d4">
<span style="font-family:Georgia,serif;font-size:22px">Caspian <i>Wings</i></span></td></tr>
<tr><td style="padding:28px 32px;font-size:15px">{paragraphs}</td></tr>
<tr><td style="padding:16px 32px;border-top:1px solid #e6e0d4;font-size:12px;color:#66666b">
A fictional airline created for a university project.</td></tr></table></body></html>"""


def send_email(to, subject, text):
    """Send one email through Gmail. Returns True if it was sent, False if not.
    Problems are printed in the terminal, never shown to visitors."""
    if not email_is_configured():
        return False
    username, _ = mail_settings()
    message = EmailMessage()
    message["From"] = f"Caspian Wings <{username}>"
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    message.add_alternative(_html(text), subtype="html")
    try:
        server = _connect()
        server.send_message(message)
        server.quit()
        return True
    except smtplib.SMTPAuthenticationError:
        print("Email not sent: Gmail refused the login. Run: python setup_email.py")
        return False
    except (OSError, smtplib.SMTPException) as error:
        print("Email not sent:", error)
        return False

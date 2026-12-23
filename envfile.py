"""envfile.py - reads private settings from a file called ".env" next to app.py.

Example .env (see .env.example):
    MAIL_USERNAME=yourproject@gmail.com
    MAIL_PASSWORD=abcd efgh ijkl mnop
    SECRET_KEY=any-long-random-sentence
The .env file must never be uploaded to GitHub (it's in .gitignore).
"""

import os

ENV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


def load_env_file():
    """Copy each NAME=value line into the settings (os.environ).
    Settings that are already set (e.g. on the server) are not replaced."""
    if not os.path.exists(ENV_FILE):
        return
    with open(ENV_FILE, encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))

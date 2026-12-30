#!/usr/bin/python3
"""Install the launcher for the current desktop user. Leave vault data alone."""

import os
import shutil
import sys
from pathlib import Path

from vault import BASE, CHROME, ENGINE

SOURCE = Path(__file__).resolve().parent


def install():
    if os.getuid() == 0:
        sys.exit("Run the installer as your desktop user without sudo.")
    if any(c in str(BASE) for c in ('"', "\\", "$", "%", "`", "\n", "\r")):
        sys.exit("This home directory cannot be used safely in the desktop launcher.")
    required = [
        CHROME,
        ENGINE,
        "/usr/bin/zenity",
        "/usr/bin/fusermount3",
        "/usr/bin/notify-send",
        "/usr/bin/python3",
    ]
    missing = [str(path) for path in required if not os.access(path, os.X_OK)]
    if missing:
        sys.exit(
            "Missing dependencies. See README.md. Missing paths: " + ", ".join(missing)
        )
    if not os.access("/dev/fuse", os.R_OK | os.W_OK):
        sys.exit("This account needs access to /dev/fuse.")
    apps = (
        Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
        / "applications"
    )
    apps.mkdir(parents=True, exist_ok=True)
    BASE.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name in ("vault.py", "vault.svg"):
        shutil.copyfile(SOURCE / name, BASE / name)
    template = (SOURCE / "chrome-vault.desktop.in").read_text()
    entry = apps / "chrome-vault.desktop"
    entry.write_text(template.replace("@BASE@", str(BASE)))
    print(f"Installed {entry}. Open Chrome Vault from your applications menu.")


if __name__ == "__main__":
    install()

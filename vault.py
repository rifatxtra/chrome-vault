#!/usr/bin/python3
"""Single-session launcher for a dedicated Chrome profile on gocryptfs."""

import ctypes
import fcntl
import os
import resource
import signal
import subprocess as sp
import time
from pathlib import Path

BASE = Path.home() / ".local/share/chrome-vault"
ENGINE = Path("/usr/bin/gocryptfs")
if not ENGINE.is_file():
    ENGINE = BASE / "bin/gocryptfs"
DATA = BASE / "encrypted"
RUN = Path("/run/user") / str(os.getuid()) / "chrome-vault"
MOUNT = RUN / "open"
CHROME = "/usr/bin/google-chrome"
SILENT = {"stdout": sp.DEVNULL, "stderr": sp.DEVNULL}


def dialog(kind, message):
    return sp.run(
        [
            "/usr/bin/zenity",
            "--" + kind,
            "--title=Chrome Vault",
            "--width=430",
            "--no-markup",
            "--text=" + message,
        ],
        check=False,
    ).returncode


def password(title):
    result = sp.run(
        ["/usr/bin/zenity", "--password", "--title=" + title],
        stdout=sp.PIPE,
        check=False,
    )
    if result.returncode:
        raise SystemExit
    return result.stdout.removesuffix(b"\n")


def get_key(new):
    if new and dialog(
        "question",
        "Create a new, empty personal Chrome profile?\n\n"
        "Choose a unique passphrase of at least 16 characters. There is no reset. "
        "Store it somewhere safe. Existing profiles and downloads stay outside this vault.",
    ):
        raise SystemExit
    while True:
        key = password(
            "Chrome Vault  •  "
            + ("Create passphrase" if new else "Unlock personal Chrome")
        )
        if (
            not key
            or len(key) > 1024
            or b"\n" in key
            or (new and len(key.decode().strip()) < 16)
        ):
            dialog(
                "warning",
                "Enter a valid passphrase. New passphrases need at least 16 characters.",
            )
        elif new and password("Chrome Vault  •  Confirm passphrase") != key:
            dialog("warning", "Passphrases did not match. Try again.")
        else:
            return key + b"\n"


def mounted():
    # Works even if the FUSE process died and stat() returns ENOTCONN.
    with open("/proc/self/mountinfo") as info:
        return any(line.split()[4] == str(MOUNT) for line in info)


def unmount():
    for _ in range(30):
        if not mounted():
            return True
        sp.run(["/usr/bin/fusermount3", "-u", MOUNT], check=False, **SILENT)
        if not mounted():
            return True
        time.sleep(0.2)
    return False


def encrypt_init(key):
    if any(DATA.iterdir()):
        raise RuntimeError(
            "The encrypted directory is not empty. Setup stopped to protect existing data."
        )
    result = sp.run(
        [ENGINE, "-init", "-quiet", "-passfile", "/dev/stdin", DATA],
        input=key,
        check=False,
        **SILENT,
    )
    if result.returncode:
        raise RuntimeError(
            "Could not initialize encrypted storage. Check available space and permissions."
        )


def start_mount(key):
    # Fail closed if the supervisor is killed. An orphaned FUSE mount then
    # becomes inaccessible and is cleaned up by the next launch.
    parent = os.getpid()
    libc = ctypes.CDLL(None)

    def bind_lifetime():
        if libc.prctl(1, signal.SIGKILL, 0, 0, 0) or os.getppid() != parent:
            os._exit(1)

    process = sp.Popen(
        [ENGINE, "-fg", "-quiet", "-passfile", "/dev/stdin", DATA, MOUNT],
        stdin=sp.PIPE,
        preexec_fn=bind_lifetime,  # noqa: PLW1509 - single-threaded launcher
        **SILENT,
    )
    try:
        with process.stdin:
            process.stdin.write(key)
    except BrokenPipeError:
        pass
    return process


def wait_ready(process):
    for _ in range(300):
        if process.poll() is not None:
            break
        if mounted() and os.access(MOUNT, os.W_OK):
            return
        time.sleep(0.05)
    raise RuntimeError(
        "Could not unlock Chrome Vault. Check your passphrase and FUSE installation."
    )


def browser_args():
    return [
        CHROME,
        "--user-data-dir=" + str(MOUNT / "profile"),
        "--disk-cache-dir=" + str(MOUNT / "cache"),
        "--class=ChromeVault",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-mode",
    ]


def finish(process):
    if not unmount():
        # Do not leave a readable, busy mount behind on abnormal exit.
        process.kill()
        process.wait()
        unmount()
        raise RuntimeError(
            "The vault was busy. Encrypted storage was disconnected. "
            "Close any remaining personal Chrome processes before reopening."
        )
    try:
        process.wait(timeout=3)
    except sp.TimeoutExpired:
        process.kill()
        process.wait()


def session():
    if mounted() and not unmount():
        raise RuntimeError(
            "An earlier vault mount is busy. Close applications using it and try again."
        )
    MOUNT.mkdir(exist_ok=True, mode=0o700)
    if any(MOUNT.iterdir()):
        raise RuntimeError(
            "Unexpected files in the mount directory. Chrome was not started."
        )
    DATA.mkdir(mode=0o700, exist_ok=True)
    new = not (DATA / "gocryptfs.conf").is_file()
    key = get_key(new)
    if new:
        encrypt_init(key)
    process = start_mount(key)
    del key
    try:
        wait_ready(process)
        if sp.run(browser_args(), check=False, **SILENT).returncode:
            raise RuntimeError(
                "Personal Chrome exited unexpectedly. Try opening Chrome Vault again."
            )
    finally:
        finish(process)


def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    RUN.mkdir(exist_ok=True, mode=0o700)
    with (RUN / "session.lock").open("a") as guard:
        try:
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            dialog(
                "info",
                "Chrome Vault is already running. Switch to the personal Chrome window. "
                "Close all its windows to lock the vault.",
            )
            return
        session()
    sp.run(
        ["/usr/bin/notify-send", "Chrome Vault", "Personal profile locked."],
        check=False,
        **SILENT,
    )


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError) as exc:
        dialog("error", str(exc))
        raise SystemExit(1)

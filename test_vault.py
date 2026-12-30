import secrets
import subprocess as sp
import tempfile
from pathlib import Path

import vault as v

with tempfile.TemporaryDirectory(dir="/run/user/" + str(v.os.getuid())) as tmp:
    v.RUN = Path(tmp)
    v.DATA = v.RUN / "encrypted"
    v.MOUNT = v.RUN / "open"
    v.DATA.mkdir()
    v.MOUNT.mkdir()
    key = secrets.token_hex(24).encode() + b"\n"
    v.encrypt_init(key)

    def unlock():
        proc = v.start_mount(key)
        v.wait_ready(proc)
        return proc

    proc = unlock()
    marker = secrets.token_hex(32).encode()
    try:
        (v.MOUNT / "private-marker").write_bytes(marker)
        result = sp.run(
            v.browser_args()
            + [
                "--headless=new",
                "--disable-background-networking",
                "--dump-dom",
                "data:text/html,<p>vault-test</p>",
            ],
            capture_output=True,
            check=True,
            timeout=40,
        )
        assert b"vault-test" in result.stdout, result.stderr[:800]
        assert (v.MOUNT / "profile/Default/Preferences").is_file()
        print("Chrome launched in vault")
    finally:
        v.finish(proc)
    assert not v.mounted() and not any(v.MOUNT.iterdir())
    assert not any(marker in f.read_bytes() for f in v.DATA.rglob("*") if f.is_file())
    wrong = v.start_mount(b"wrong\n")
    assert wrong.wait(timeout=10) != 0 and not v.mounted()
    print("Locked and incorrect passphrase rejected")
    proc = unlock()
    try:
        assert (v.MOUNT / "private-marker").read_bytes() == marker
        assert (v.MOUNT / "profile/Default/Preferences").is_file()
        print("Persistent profile verified")
    finally:
        v.finish(proc)

# Exercise the launcher with a temporary vault and no real user input.
with tempfile.TemporaryDirectory(dir="/run/user/" + str(v.os.getuid())) as tmp:
    v.RUN = Path(tmp)
    v.DATA = v.RUN / "data"
    v.MOUNT = v.RUN / "mounted"
    original_args = v.browser_args
    v.browser_args = lambda: (
        original_args()
        + [
            "--headless=new",
            "--disable-background-networking",
            "--dump-dom",
            "about:blank",
        ]
    )
    prompts = []
    v.dialog = lambda kind, message: 0 if kind == "question" else 1

    def password(title):
        prompts.append(title)
        return key.rstrip()

    v.password = password
    for i in range(2):
        v.session()
        assert not v.mounted() and not any(v.MOUNT.iterdir())
    assert len(prompts) == 3
    print("Setup, close, relaunch and automatic lock passed")

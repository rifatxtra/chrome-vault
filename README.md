<img src="vault.svg" width="80" alt="Chrome Vault lock icon">

# Chrome Vault

Open a separate Google Chrome profile with a passphrase. Chrome Vault uses [gocryptfs](https://github.com/rfjakob/gocryptfs) to encrypt the profile and disk cache on Linux. It unmounts the vault when the separate Chrome process exits. You can keep your regular Chrome windows open.

**Tested on Ubuntu 24.04** with Google Chrome, Python 3 and FUSE 3. No browser extension or second Chrome installation is required.

## Install

Install [Google Chrome](https://www.google.com/chrome/) first. The launcher expects the regular Linux package at `/usr/bin/google-chrome`. Then run these commands in your desktop session.

```bash
sudo apt install git python3 gocryptfs fuse3 zenity libnotify-bin
git clone https://github.com/rifatxtra/chrome-vault.git
cd chrome-vault
python3 install.py
```

Run the installer as your normal user. It installs a launcher in the applications menu and copies the program into `~/.local/share/chrome-vault/`. To update, close the vault, pull the latest code and run the installer again.

## Use the vault

1. Open **Chrome Vault** from your applications menu. Choose a unique passphrase of at least 16 characters. **There is no password reset.**
2. Sign in to the sites you need in the new window. A distinct Chrome theme can help you recognize the vault. Existing profiles and sign-ins stay where they are.
3. Close all Vault windows and wait for the lock notification. Minimizing the window or locking the desktop leaves the vault open. Background processes can delay locking.

To check the mount, run the following command. No output means the vault is unmounted.

```bash
findmnt --mountpoint "/run/user/$(id -u)/chrome-vault/open"
```

## Privacy limits

The profile, including local cookies, history and bookmarks, is encrypted on disk. While mounted, the files are accessible to processes running as your user. Someone with control of your account or administrator privileges could modify the launcher or monitor the session.

Ordinary downloads, Git repositories, SSH keys, the system keyring and synced copies are outside the vault. Links opened from another application may use regular Chrome.

## Backup and removal

With the vault closed, back up the entire `~/.local/share/chrome-vault/encrypted/` directory, including `gocryptfs.conf`. Keep the backup and passphrase safe.

To uninstall while keeping your profile, remove the Chrome Vault menu entry from `~/.local/share/applications/` (or your custom XDG applications directory) and remove only `vault.py` and `vault.svg` from the installation directory. Deleting the encrypted directory destroys the local profile.

## Integration tests

Run `python3 -B test_vault.py` from the checkout with the dependencies installed. Tests use a temporary vault, generated passphrases and headless Chrome. They check setup, wrong-passphrase rejection, profile persistence, automatic unmount and reopening.

#!/usr/bin/python3
"""Local account setup on tty1. No shipped password, remote login or autologin."""
from __future__ import annotations

import grp
import json
import os
from pathlib import Path
import pwd
import re
import subprocess
import sys
import tempfile

STATE = Path("/var/lib/offlinewerk")
PENDING = STATE / "firstboot-user.json"
COMPLETE = STATE / "firstboot-complete"
USERNAME = re.compile(r"[a-z][a-z0-9_-]{0,30}\Z")
GROUPS = ("sudo", "audio", "video", "render", "input", "plugdev", "netdev", "dialout")


def valid_username(name):
    return bool(USERNAME.fullmatch(name)) and name not in {"root", "nobody"}


def atomic_text(path, text, mode=0o600):
    fd, pending = tempfile.mkstemp(prefix=".firstboot-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fchmod(handle.fileno(), mode)
            os.fsync(handle.fileno())
        os.replace(pending, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(pending):
            os.unlink(pending)


def password_is_set(name, shadow=Path("/etc/shadow")):
    for line in shadow.read_text(encoding="utf-8").splitlines():
        fields = line.split(":")
        if len(fields) >= 2 and fields[0] == name:
            return bool(fields[1]) and not fields[1].startswith(("!", "*"))
    return False


def choose_username():
    if PENDING.exists():
        data = json.loads(PENDING.read_text(encoding="utf-8"))
        name = data["username"]
        if not valid_username(name):
            raise ValueError("Ungültiger vorgemerkter Benutzer")
        collision = False
        try:
            pwd.getpwnam(name)
        except KeyError:
            try:
                grp.getgrnam(name)
            except KeyError:
                pass
            else:
                collision = True
        if not collision:
            print(f"Unterbrochene Einrichtung für {name} wird fortgesetzt.")
            return name
        # useradd may have created only the group before a power loss. Its
        # provenance is uncertain, so preserve it and let the user choose a new
        # name instead of repeatedly failing or deleting an unrelated group.
        PENDING.unlink()
        print(f"Der vorgemerkte Name {name} ist bereits für eine Gruppe vergeben. Bitte wähle einen anderen Namen.")
    while True:
        name = input("Neuer Benutzername (kleine Buchstaben, Zahlen, - oder _): ").strip()
        if not valid_username(name):
            print("Bitte einen gültigen Namen mit einem kleinen Buchstaben am Anfang eingeben.")
            continue
        try:
            pwd.getpwnam(name)
        except KeyError:
            try:
                grp.getgrnam(name)
            except KeyError:
                break
        print("Dieser Name ist bereits für ein Konto oder eine Gruppe vergeben.")
    # Persist only a name that is free in both account and group namespaces.
    atomic_text(PENDING, json.dumps({"username": name}) + "\n")
    return name


def main():
    if os.getuid() != 0 or not sys.stdin.isatty():
        raise ValueError("Die Ersteinrichtung benötigt die lokale Systemkonsole")
    STATE.mkdir(mode=0o755, parents=True, exist_ok=True)
    if STATE.is_symlink() or PENDING.is_symlink() or COMPLETE.is_symlink():
        raise ValueError("Unsicherer Ersteinrichtungspfad")
    if COMPLETE.exists():
        return 0
    print("\nOfflineWerk OS – erste Anmeldung\n")
    print("Lege jetzt deinen lokalen Benutzer und ein eigenes Kennwort an.")
    print("Die Einrichtung funktioniert ohne Netzwerk. SSH ist ausgeschaltet.\n")
    name = choose_username()
    try:
        account = pwd.getpwnam(name)
        if not 1000 <= account.pw_uid < 60000 or account.pw_dir != f"/home/{name}":
            raise ValueError("Vorgemerktes Konto ist kein regulärer lokaler Benutzer")
    except KeyError:
        groups = []
        for group in GROUPS:
            try:
                grp.getgrnam(group)
            except KeyError:
                continue
            groups.append(group)
        if "sudo" not in groups:
            raise ValueError("Die Administratorgruppe sudo fehlt")
        subprocess.run(["/usr/sbin/useradd", "--create-home", "--user-group", "--shell", "/bin/bash",
                        "--groups", ",".join(groups), name], check=True)
    while True:
        print("\nWähle jetzt dein Kennwort. Bei der Eingabe erscheinen keine Zeichen.")
        result = subprocess.run(["/usr/bin/passwd", name], check=False)
        if result.returncode == 0 and password_is_set(name):
            break
        print("Es wurde noch kein gültiges Kennwort gesetzt; bitte erneut versuchen.")
    account = pwd.getpwnam(name)
    desktop = Path(account.pw_dir) / ".dmrc"
    atomic_text(desktop, "[Desktop]\nSession=xfce\n", mode=0o600)
    os.chown(desktop, account.pw_uid, account.pw_gid)
    atomic_text(COMPLETE, f"username={name}\n", mode=0o644)
    PENDING.unlink(missing_ok=True)
    print("\nFertig. Melde dich auf der nun startenden Xfce-Oberfläche mit deinem neuen Konto an.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, EOFError, KeyboardInterrupt, subprocess.SubprocessError) as exc:
        print(f"Die lokale Einrichtung ist noch nicht abgeschlossen: {exc}", file=sys.stderr)
        raise SystemExit(1)

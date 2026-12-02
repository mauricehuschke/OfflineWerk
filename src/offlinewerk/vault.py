"""Portable authenticated credential vault with short, memory-only sessions."""
from __future__ import annotations

import base64
import contextlib
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import subprocess
import tempfile
import threading
import time

from .errors import OfflineError
from .storage import identifier

VAULT_PATH = "security/vault/credentials.json"
MAX_BYTES = 2 * 1024 * 1024
SESSION_SECONDS = 15 * 60
KDF = {"name": "scrypt", "n": 32768, "r": 8, "p": 1, "length": 32}


def _crypto():
    try:
        from cryptography.exceptions import InvalidTag
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
        return AESGCM, Scrypt, InvalidTag
    except ImportError as exc:
        raise OfflineError("python3-cryptography fehlt für den verschlüsselten Tresor.", "crypto_unavailable") from exc


def _encode(value):
    return base64.b64encode(value).decode("ascii")


def _decode(value, length=None):
    try:
        decoded = base64.b64decode(value, validate=True)
        if length is not None and len(decoded) != length:
            raise ValueError("length")
        return decoded
    except (ValueError, TypeError) as exc:
        raise OfflineError("Tresorformat ist beschädigt.", "vault_corrupt") from exc


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _password(value):
    if not isinstance(value, str) or not 12 <= len(value) <= 1024:
        raise OfflineError("Die Tresorpassphrase muss 12 bis 1024 Zeichen lang sein.", "invalid_passphrase")
    return value.encode("utf-8")


def _runtime_root():
    path = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    if not path.is_absolute() or path != path.resolve() or not path.is_dir():
        raise OfflineError("Ein privates RAM-Laufzeitverzeichnis fehlt.", "runtime_unavailable")
    info = path.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise OfflineError("Das RAM-Laufzeitverzeichnis ist nicht privat.", "runtime_permissions")
    try:
        result = subprocess.run(["findmnt", "--noheadings", "--output", "FSTYPE", "--target", str(path)],
                                check=True, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError) as exc:
        raise OfflineError("RAM-Dateisystem konnte nicht geprüft werden.", "runtime_unavailable") from exc
    if result.stdout.strip() != "tmpfs":
        raise OfflineError("Unverschlüsselte Zugangsdaten dürfen nur im RAM-Dateisystem liegen.", "runtime_not_memory")
    return path


class CredentialVault:
    def __init__(self, storage, *, clock=None, runtime_root=None):
        self.storage = storage
        self.clock = clock or time.monotonic
        self.runtime_root = runtime_root or _runtime_root
        self._key = None
        self._header = None
        self._secrets = {}
        self._loaded_digest = None
        self._until = 0
        self._leases = 0
        self._mutex = threading.RLock()

    def lock(self):
        with self._mutex:
            if self._key is not None:
                self._key[:] = b"\0" * len(self._key)
            self._key = None
            self._header = None
            self._secrets.clear()
            self._loaded_digest = None
            self._until = 0
        return {"ok": True, "unlocked": False}

    def _validate(self):
        try:
            self.storage.validate()
        except (OfflineError, OSError):
            self.lock()
            raise

    def _require_unlocked(self):
        self._private_memory()
        self._validate()
        if self._key is None or (self.clock() >= self._until and self._leases == 0):
            self.lock()
            raise OfflineError("Tresor ist gesperrt; erneut entsperren.", "vault_locked")

    def _private_memory(self):
        from .memory_policy import require_private_memory
        try:
            require_private_memory()
        except OfflineError:
            self.lock()
            raise

    def _read(self):
        self._validate()
        path = self.storage.safe_path(VAULT_PATH)
        if not path.is_file() or path.stat().st_size > MAX_BYTES * 2:
            raise OfflineError("Tresor fehlt oder ist zu groß.", "vault_missing")
        raw = path.read_bytes()
        try:
            value = json.loads(raw)
            if not isinstance(value, dict) or set(value) != {"header", "nonce", "ciphertext"}:
                raise ValueError("shape")
            header = value["header"]
            if (not isinstance(header, dict) or set(header) != {"schema_version", "algorithm", "kdf", "salt", "vault_id", "volume_id"}
                    or header["schema_version"] != 1 or header["algorithm"] != "AES-256-GCM"
                    or header["kdf"] != KDF or header["volume_id"] != self.storage.volume_id
                    or not isinstance(header["vault_id"], str) or len(header["vault_id"]) != 32):
                raise ValueError("header")
            _decode(header["salt"], 16)
            _decode(value["nonce"], 12)
            _decode(value["ciphertext"])
        except (ValueError, TypeError, KeyError) as exc:
            raise OfflineError("Tresorformat oder Bibliothekszuordnung stimmt nicht.", "vault_corrupt") from exc
        return value, hashlib.sha256(raw).hexdigest()

    def status(self):
        with self._mutex:
            self._validate()
            if self._key is not None and (self.clock() >= self._until and self._leases == 0):
                self.lock()
            return {"present": self.storage.safe_path(VAULT_PATH).is_file(), "unlocked": self._key is not None,
                    "expires_in_seconds": max(0, int(self._until - self.clock())) if self._key else 0,
                    "secret_count": len(self._secrets) if self._key else None}

    def create(self, passphrase):
        self._private_memory()
        password = _password(passphrase)
        AESGCM, Scrypt, _ = _crypto()
        with self._mutex, self.storage.lock():
            if self.storage.safe_path(VAULT_PATH).exists():
                raise OfflineError("Ein Tresor ist bereits vorhanden.", "vault_exists")
            salt = os.urandom(16)
            key = Scrypt(salt=salt, length=32, n=KDF["n"], r=KDF["r"], p=KDF["p"]).derive(password)
            self._header = {"schema_version": 1, "algorithm": "AES-256-GCM", "kdf": dict(KDF),
                            "salt": _encode(salt), "vault_id": secrets.token_hex(16), "volume_id": self.storage.volume_id}
            self._key = bytearray(key)
            self._secrets = {}
            self._until = self.clock() + SESSION_SECONDS
            self._loaded_digest = None
            try:
                self._save_locked()
            except Exception:
                self.lock()
                raise
        return self.status()

    def unlock(self, passphrase):
        self._private_memory()
        password = _password(passphrase)
        AESGCM, Scrypt, InvalidTag = _crypto()
        with self._mutex:
            self.lock()
            value, digest = self._read()
            header = value["header"]
            key = Scrypt(salt=_decode(header["salt"], 16), length=32, n=KDF["n"], r=KDF["r"], p=KDF["p"]).derive(password)
            try:
                clear = AESGCM(key).decrypt(_decode(value["nonce"], 12), _decode(value["ciphertext"]), _canonical(header))
                if len(clear) > MAX_BYTES:
                    raise ValueError("size")
                records = json.loads(clear)
                if not isinstance(records, dict) or len(records) > 256:
                    raise ValueError("shape")
                for name, secret in records.items():
                    identifier(name)
                    if not isinstance(secret, str):
                        raise ValueError("record")
            except (InvalidTag, ValueError, UnicodeDecodeError, OfflineError) as exc:
                raise OfflineError("Tresor konnte nicht entschlüsselt werden; Passphrase oder Integrität prüfen.", "vault_unlock_failed") from exc
            self._key = bytearray(key)
            self._header = header
            self._secrets = records
            self._loaded_digest = digest
            self._until = self.clock() + SESSION_SECONDS
        return self.status()

    def _save_locked(self):
        self._require_unlocked()
        path = self.storage.safe_path(VAULT_PATH)
        if self._loaded_digest is not None:
            _, current = self._read()
            if current != self._loaded_digest:
                self.lock()
                raise OfflineError("Der Tresor wurde anderweitig verändert; erneut entsperren.", "vault_conflict")
        data = _canonical(self._secrets)
        if len(data) > MAX_BYTES:
            raise OfflineError("Tresorgrößenlimit erreicht.", "vault_full")
        AESGCM, _, _ = _crypto()
        nonce = os.urandom(12)
        encrypted = AESGCM(bytes(self._key)).encrypt(nonce, data, _canonical(self._header))
        self.storage.atomic_json(path, {"header": self._header, "nonce": _encode(nonce), "ciphertext": _encode(encrypted)})
        os.chmod(path, 0o600)
        self._loaded_digest = hashlib.sha256(path.read_bytes()).hexdigest()

    def get(self, name):
        identifier(name)
        with self._mutex:
            self._require_unlocked()
            if name not in self._secrets:
                raise OfflineError("Zugangsdaten fehlen im Tresor.", "secret_missing")
            return self._secrets[name]

    def put(self, name, value):
        identifier(name)
        if not isinstance(value, str) or len(value.encode("utf-8")) > MAX_BYTES // 2:
            raise OfflineError("Ungültige Zugangsdaten.", "invalid_secret")
        with self._mutex, self.storage.lock():
            self._require_unlocked()
            if name not in self._secrets and len(self._secrets) >= 256:
                raise OfflineError("Tresor enthält zu viele Einträge.", "vault_full")
            previous = dict(self._secrets)
            self._secrets[name] = value
            try:
                self._save_locked()
            except Exception:
                if self._key is not None:
                    self._secrets = previous
                raise
        return {"ok": True, "name": name}

    def delete(self, name):
        identifier(name)
        with self._mutex, self.storage.lock():
            self._require_unlocked()
            previous = dict(self._secrets)
            self._secrets.pop(name, None)
            try:
                self._save_locked()
            except Exception:
                if self._key is not None:
                    self._secrets = previous
                raise
        return {"ok": True}

    def change_passphrase(self, old_passphrase, new_passphrase):
        self.unlock(old_passphrase)
        password = _password(new_passphrase)
        _, Scrypt, _ = _crypto()
        with self._mutex, self.storage.lock():
            self._require_unlocked()
            salt = os.urandom(16)
            key = Scrypt(salt=salt, length=32, n=KDF["n"], r=KDF["r"], p=KDF["p"]).derive(password)
            self._key[:] = b"\0" * len(self._key)
            self._key = bytearray(key)
            self._header = {**self._header, "salt": _encode(salt)}
            try:
                self._save_locked()
            except Exception:
                self.lock()
                raise
        return self.status()

    @contextlib.contextmanager
    def secret_file(self, name, *, persist_changes=True):
        """Yield a private tmpfs path; supports tools that atomically refresh tokens.

        The caller must stop its child on disk loss/lock and never log this file's
        contents. Nothing falls back to /tmp or a persistent data filesystem.
        """
        value = self.get(name)
        runtime = self.runtime_root()
        with self._mutex:
            self._leases += 1
        try:
            with self._secret_file(name, value, runtime, persist_changes) as path:
                yield path
        finally:
            with self._mutex:
                self._leases -= 1
                if self._key is not None:
                    self._until = self.clock() + SESSION_SECONDS

    @contextlib.contextmanager
    def _secret_file(self, name, value, runtime, persist_changes):
        with tempfile.TemporaryDirectory(prefix="offlinewerk-secret-", dir=runtime) as directory:
            path = Path(directory) / "credentials"
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(value)
            try:
                yield path
                if persist_changes:
                    self._require_unlocked()
                    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES // 2:
                        raise OfflineError("Temporäre Zugangsdaten sind ungültig.", "invalid_secret")
                    changed = path.read_text(encoding="utf-8")
                    if changed != value:
                        self.put(name, changed)
            finally:
                # unlink private RAM files; Python cannot promise perfect erasure
                # of every interpreter/OpenSSL copy or protection from root.
                value = None

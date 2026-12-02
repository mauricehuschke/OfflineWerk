"""Real AEAD/KDF round trips; persistent ciphertext and RAM-file lifecycle."""
import json
import os
from pathlib import Path
from unittest import mock

from offlinewerk.vault import CredentialVault, VAULT_PATH, SESSION_SECONDS, _runtime_root
from test_storage import VolumeFixture

PASSWORD='a long unique passphrase'


class VaultTests(VolumeFixture):
    def setUp(self):
        super().setUp()
        self.clock=10.0
        self.runtime=self.base/'private-runtime'
        self.runtime.mkdir(mode=0o700)
        self.vault=CredentialVault(self.storage,clock=lambda:self.clock,runtime_root=lambda:self.runtime)

    def test_ciphertext_roundtrip_wrong_key_and_tamper(self):
        self.vault.create(PASSWORD)
        self.vault.put('rclone-config','private-token-ABC')
        raw=self.storage.safe_path(VAULT_PATH).read_bytes()
        self.assertNotIn(b'private-token',raw)
        self.assertNotIn(PASSWORD.encode(),raw)
        self.assertEqual(self.storage.safe_path(VAULT_PATH).stat().st_mode & 0o777,0o600)
        self.vault.lock()
        self.assert_code('vault_locked',self.vault.get,'rclone-config')
        self.assert_code('vault_unlock_failed',self.vault.unlock,'incorrect long passphrase')
        self.vault.unlock(PASSWORD)
        self.assertEqual(self.vault.get('rclone-config'),'private-token-ABC')
        content=json.loads(raw)
        content['ciphertext']='AAAA'+content['ciphertext'][4:]
        self.storage.safe_path(VAULT_PATH).write_text(json.dumps(content))
        self.assert_code('vault_unlock_failed',self.vault.unlock,PASSWORD)
        self.assertFalse(self.vault.status()['unlocked'])

    def test_nonce_uniqueness_and_concurrent_writer_conflict(self):
        self.vault.create(PASSWORD)
        first=json.loads(self.storage.safe_path(VAULT_PATH).read_text())['nonce']
        other=CredentialVault(self.storage)
        other.unlock(PASSWORD)
        self.vault.put('token','first')
        second=json.loads(self.storage.safe_path(VAULT_PATH).read_text())['nonce']
        self.assertNotEqual(first,second)
        self.assert_code('vault_conflict',other.put,'token','lost update')
        self.assertFalse(other.status()['unlocked'])
        self.assertEqual(self.vault.get('token'),'first')

    def test_missing_disk_and_idle_timeout_clear_session(self):
        self.vault.create(PASSWORD)
        self.vault.put('token','secret')
        self.clock+=SESSION_SECONDS+1
        self.assert_code('vault_locked',self.vault.get,'token')
        self.vault.unlock(PASSWORD)
        self.missing=True
        self.assert_code('volume_missing',self.vault.get,'token')
        self.missing=False
        self.assertFalse(self.vault.status()['unlocked'])

    def test_private_runtime_file_refresh_and_cleanup(self):
        self.vault.create(PASSWORD)
        self.vault.put('rclone-config','old token')
        with self.vault.secret_file('rclone-config') as path:
            self.assertEqual(path.read_text(),'old token')
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            temporary=path.with_name('replacement')
            temporary.write_text('new token')
            os.replace(temporary,path)
            self.clock+=SESSION_SECONDS+1
        self.assertFalse(path.exists())
        self.assertEqual(list(self.runtime.iterdir()),[])
        self.assertEqual(self.vault.get('rclone-config'),'new token')
        self.assertNotIn(b'new token',self.storage.safe_path(VAULT_PATH).read_bytes())

    def test_exception_cleanup_and_locked_refresh(self):
        self.vault.create(PASSWORD)
        self.vault.put('token','keep')
        with self.assertRaises(RuntimeError):
            with self.vault.secret_file('token') as path:
                raise RuntimeError('failed child')
        self.assertFalse(path.exists())
        with self.assertRaises(Exception):
            with self.vault.secret_file('token') as path:
                self.vault.lock()
        self.assertFalse(path.exists())
        self.vault.unlock(PASSWORD)
        self.assertEqual(self.vault.get('token'),'keep')

    def test_password_change_and_untrusted_kdf_bounds(self):
        self.vault.create(PASSWORD)
        self.vault.put('token','keep')
        self.vault.change_passphrase(PASSWORD,'a different long passphrase')
        self.assert_code('vault_unlock_failed',self.vault.unlock,PASSWORD)
        self.vault.unlock('a different long passphrase')
        self.assertEqual(self.vault.get('token'),'keep')
        obj=json.loads(self.storage.safe_path(VAULT_PATH).read_text())
        obj['header']['kdf']['n']=2**40
        self.storage.safe_path(VAULT_PATH).write_text(json.dumps(obj))
        self.assert_code('vault_corrupt',self.vault.unlock,'a different long passphrase')

    def test_runtime_requires_private_tmpfs_without_disk_fallback(self):
        with mock.patch.dict(os.environ,{'XDG_RUNTIME_DIR':str(self.runtime)}),mock.patch('offlinewerk.vault.subprocess.run') as run:
            run.return_value.stdout='ext4\n'
            self.assert_code('runtime_not_memory',_runtime_root)
            run.return_value.stdout='tmpfs\n'
            self.assertEqual(_runtime_root(),self.runtime)
            self.runtime.chmod(0o755)
            self.assert_code('runtime_permissions',_runtime_root)

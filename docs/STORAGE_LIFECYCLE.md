# Your OfflineWerk data drive

English | [Deutsch](STORAGE_LIFECYCLE.de.md)

OfflineWerk keeps personal files, collections, application databases and its
credential vault on the registered data drive. The operating system and programs
remain on the system disk. A disconnected data drive blocks data work; it does
not redirect that work into an empty folder on the system disk.

## Choose the right setup path

| Your situation | Action | Existing files |
|---|---|---|
| An existing mounted, writable ext4 USB drive | Use the existing drive | Preserved |
| Files on an older drive or in another directory | Import a selected directory | Source preserved; a verified copy is created |
| An empty drive, or a drive whose contents you have already backed up | Prepare the selected drive | Every existing partition and its data are erased |

Use an independent second physical drive for backups. Two partitions on the same
physical disk do not protect you against that disk failing.

## Use an existing drive

1. Connect the drive and unlock it first if you already use disk encryption.
2. Mount its ext4 filesystem in the desktop file manager.
3. Select the matching mounted volume in OfflineWerk's storage setup. Check its
   displayed filesystem UUID and location before confirming.
4. Open a file from the library and check the available capacity.

The existing command-line binding remains available:

```bash
offlinewerk attach /media/your-user/YourDrive YOUR-FILESYSTEM-UUID
```

The path and UUID are examples; use the values for your selected drive. This
command does not format it. An existing OfflineWerk identity is preserved, which
allows the same drive to be rebound on a second compatible host. Simultaneous
writers from two hosts are not supported.

If an unregistered `offlinewerk` directory already contains files, setup refuses
to adopt it silently. Back it up and resolve that directory deliberately before
trying again. An ext4 mount must be writable by your desktop user.

## Import existing files

Choose the source directory and a new import name. OfflineWerk creates a fresh
collection below `library/imports/<import-id>/`, verifies the copied bytes and
keeps the original source. Empty directories are retained. The source and managed
library cannot overlap, and symbolic links and special device files are refused.

The import needs enough free space for the copy plus the library's free-space
reserve. It does not merge into an existing import with the same name or delete
the source. A source file that changes while being copied makes the operation
fail visibly. SQLite databases are copied through their backup interface;
associated live journal files are not transplanted into the copied database.

## Prepare a drive

**Preparation erases all data on the selected physical drive.** Confirm that your
independent backup can be opened before proceeding.

1. Close applications using the selected drive and unmount its partitions.
2. Open the preparation preview. Read the model, serial/WWN, capacity and
   partitions. The preview only reads information; it performs no formatting.
3. Enter the exact displayed confirmation, such as `ERASE 123456789abc`. It is
   bound to this device and expires after five minutes.
4. Complete the separate operating-system authorization prompt when requested.
5. Keep the drive connected until the new filesystem and write/read check have
   finished. Bind the resulting mounted volume and initialize the application
   layout in OfflineWerk.

Preparation creates GPT, one ext4 partition and the initial OfflineWerk data
identity. It does not securely erase every old sector and does not enable
whole-disk encryption. The credential vault described below protects credentials
separately.

Cancellation before execution performs no destructive operation. Once formatting
has started, cancellation cannot undo it. A failed operation consumes its plan;
OfflineWerk never automatically repeats the erase step. Inspect the remaining
disk state and create a new preview if you decide to try again.

System disks, active swap, mounted or read-only volumes, RAID/LVM members,
encrypted device stacks and ambiguous device identities are rejected. The
identity and connection generation are checked again before each destructive
stage. If a USB enclosure supplies no reliable identifier, preparation stays
blocked. Do not select a different disk merely to get past a refusal.

## Store credentials in the portable vault

Create a vault using a unique passphrase of at least 12 characters. Keep a
recoverable copy of that passphrase in your own safe place. There is no password
reset that can decrypt a forgotten passphrase.

The vault lives at `security/vault/credentials.json`. It uses authenticated
AES-256-GCM encryption with a salted scrypt-derived key. It travels with the drive
and its verified backups. Creating a vault does not encrypt media, documents or
an existing legacy `config/rclone.conf`; migrate those provider credentials using
the corresponding cloud setup before relying on vault storage.

Unlocking keeps the key in the current manager process, not in a configuration
file or command-line argument. An idle session locks after 15 minutes. An active
credential-file operation may finish before the idle timeout starts again. Disk
identity loss locks the session. A deliberate lock also prevents further access.

Tools that refresh tokens receive a private temporary file on the user's
verified RAM filesystem. Changed credentials are encrypted back into the vault,
and the temporary directory is removed afterward. If no private RAM filesystem
is available, this operation stops; it does not fall back to the SSD or HDD.
Stop active credential-using jobs before deliberately locking or ejecting.

A running process necessarily holds decrypted values in memory. This protects
credentials at rest, not against an administrator inspecting a running process.
Use the distribution's supported memory/swap policy; plaintext persistent swap
would undermine a promise that decrypted credentials remain only in RAM.

## Back up the library

1. Connect a second independent, mounted ext4 USB drive.
2. Choose a new backup directory on that drive. Existing backup directories are
   never overwritten by a new backup.
3. Stop other data-writing jobs and start the backup.
4. Wait for the complete file and database verification. Keep the resulting
   `manifest.json` and `data/` directory together.

The backup includes library files, layout and identity, application databases and
the encrypted vault. Database snapshots use SQLite's backup API and integrity
checks. Ordinary files are streamed in bounded chunks and checked for changes.
Hashes and lengths are verified before the completed backup is published.
A same-disk destination, changed device, insufficient space, symlink or busy data
operation blocks completion.

This implementation accepts an independent local ext4 USB drive as the backup
target. It does not yet qualify NAS backup destinations. Backups preserve the
existing encryption state: an encrypted vault remains encrypted, while ordinary
personal files are not encrypted by the backup operation. Hashes detect damage
relative to the saved manifest; the manifest is not a signed authenticity proof.

## Recover without losing newer work

A normal restore first creates a separately verified generation below
`recovery/restores/`. Your active files and later edits remain intact. Inspect or
export the recovered files before deciding what to replace.

To restore the whole library onto a replacement drive:

1. Register a fresh empty target volume. Do not add application data to it yet.
2. Verify and restore the backup onto that volume.
3. Check the source identity and empty target. Confirm the exact phrase
   `REPLACE EMPTY <target-volume-id>` shown for that target.
4. Activate the restore and bind the mounted volume again. Its restored library
   identity comes from the backup; its filesystem UUID belongs to the new drive.
5. Open representative files, check application state and unlock the restored
   vault with its original passphrase.

Activation refuses a target containing personal data. It uses an atomic Linux
exchange of the verified restore and empty library, and retains the previous
empty directory for inspection. It does not perform an automatic database
rollback over current edits. If atomic directory exchange is unavailable, the
activation stops.

## Safely remove the drive

Stop jobs and close native applications and browsers that use data-drive files.
Choose safe removal. OfflineWerk takes the data-operation lock, flushes writes
and asks UDisks for a nonforced unmount. An active job, reader or other open file
can keep the filesystem busy; close it and retry. The operation never forces an
unmount. Disconnect only after successful unmount is reported.

## Verification status and limits

The implementation is a development preview. Tests cover confirmation,
cancellation, expiry, changed device identity, protected devices, concurrent
operations, real vault encryption, SQLite snapshots, import validation and
atomic restore/rebind using isolated temporary files. Formatting calls are
replaced by test doubles; no real disk was formatted during these checks.

Real UDisks/polkit prompts, supported USB enclosures, interrupted power and
hotplug behavior still need acceptance on the target PC and Pi. The development
executor has no `/sys/dev/block`; its read-only device probe fails closed.

## Technical references

- [UDisks block formatting and authorization options](https://storaged.org/doc/udisks2-api/latest/gdbus-org.freedesktop.UDisks2.Block.html)
- [UDisks partition creation](https://storaged.org/doc/udisks2-api/latest/gdbus-org.freedesktop.UDisks2.PartitionTable.html)
- [UDisks mounting and nonforced unmounting](https://storaged.org/doc/udisks2-api/latest/gdbus-org.freedesktop.UDisks2.Filesystem.html)
- [Authenticated encryption](https://cryptography.io/en/latest/hazmat/primitives/aead/)
- [Key derivation](https://cryptography.io/en/latest/hazmat/primitives/key-derivation-functions/)
- [Python SQLite backup interface](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup)

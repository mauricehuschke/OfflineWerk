# Connect more cloud and NAS services

English | [Deutsch](NAS_PROVIDERS.de.md)

Use **Cloud2OfflineWerk** to keep selected folders from Nextcloud, WebDAV,
Dropbox, S3-compatible storage, SMB or SFTP on your data drive. Google Drive,
Google Docs, OneDrive and Synology HTTPS WebDAV are also available in the
connection assistant. For Google Photos, use the separate
[Takeout importer](PHOTO_IMPORT.md).

Each connection has its own files, import state and history. A run downloads new
or changed files. Remote deletions do not delete the local archive. Conflicting
local edits require a choice and both versions remain available in history.
Only the selected remote path is covered; a successful login does not establish
that the account or NAS has been fully archived.

## Set up and check a connection

1. Connect and register the data drive, and prepare the application data under
   **Data drive**. Follow [installation](INSTALL.md) if this is your first use.
2. Create or unlock the credential vault under **Data drive**. Keep the vault
   passphrase separately from the data drive. Credentials are encrypted on the
   data drive and unlocked for the current session.
3. Open **Cloud2OfflineWerk** and **Add a connection**. Select the service, enter
   a display name and connection ID, and choose the exact rclone `remote:path`
   you want to keep. For example, `homecloud:Documents` selects `Documents` in a
   remote named `homecloud`. A connection ID is a local identifier, not a login.
4. Leave **Enable scheduled imports** off until you have checked the first
   import. Save the connection, then choose **Open rclone setup assistant**.
   Create the matching remote using the service-specific instructions below.
   Provider authorization needs the relevant internet or LAN connection.
5. If you already have a compatible rclone configuration, you can instead use
   **Import an existing rclone configuration**. Only the selected remote is
   imported into the vault. The form contains secrets: do not paste it into
   screenshots, issues or shared notes. The assistant does not accept arbitrary
   backend options or shell commands.
6. Select **Import / check changes**. Review the job's final state, exceptions and
   conflicts. Open representative local documents, images and videos with the
   source unavailable. Check your most important files individually.
7. Enable the schedule once this works. Set a suitable interval and optional
   bandwidth limit. **Check after login and manual unlock** allows the startup
   check after the desktop session and vault are available. An unattended reboot
   does not unlock your credentials automatically.

The built-in setup assistant uses temporary protected credential files in RAM;
its accepted configuration is encrypted back into the vault. If you import an
older plaintext configuration, its original file is not removed for you. Check
the import and your recovery method before removing that older copy yourself.

New OAuth authorization, including Dropbox, follows the manual flow on a second
trusted computer with a browser and rclone. The OfflineWerk assistant does not
open the default browser. Follow [cloud authorization](CLOUD_CONNECTIONS.md)
and paste the returned token at the assistant's hidden prompt.

## Choose the correct provider

| Service | Connection details | What needs particular care |
| --- | --- | --- |
| Nextcloud | The HTTPS WebDAV URL from Nextcloud Files settings; WebDAV vendor `nextcloud`; username and app password. | The URL includes the correct account path. Shared folders depend on your account's actual permissions. |
| Generic WebDAV | Exact HTTPS endpoint; suitable vendor, or `other`; dedicated account or app password. | Generic servers may lack dependable modification times or hashes. Review coverage exceptions. |
| Dropbox | Browser authorization for the intended account; selected personal or team path. | The personal root does not imply access to every team folder. Check the namespace and actual listing. |
| S3-compatible storage | Provider, region, HTTPS endpoint where required, bucket and prefix; dedicated credentials. | Grant only the list/read permissions needed for the selected objects. Object versions and archived storage classes need separate consideration. |
| SMB NAS | NAS host, share, account, optional domain and port. | Use the trusted LAN or a separately secured connection. The NAS must be powered and reachable. |
| SFTP NAS/server | Host, port, account and supported password/key credentials; verified `known_hosts_file`. | Missing or changed host keys block the connection. Verify the fingerprint independently before trusting it. |

For all services, use an account limited to the folders you intend to archive
where the provider supports that restriction. OfflineWerk's import path does
not upload, mirror deletions or change remote files.

### Nextcloud and WebDAV

Copy the WebDAV address displayed in Nextcloud's Files settings. Do not guess it
from the browser address bar. Create an app password and select the `nextcloud`
vendor in the setup assistant. For another WebDAV service, use its documented
HTTPS address and matching vendor. HTTP endpoints are refused. See
[Nextcloud WebDAV access](https://docs.nextcloud.com/server/latest/user_manual/en/files/access_webdav.html)
and [rclone WebDAV](https://rclone.org/webdav/).

A local NAS can have a private hostname and still use HTTPS. Configure its
certificate and system trust correctly; disabling certificate checks is not an
accepted workaround. For Synology, the separate **Synology NAS — HTTPS WebDAV**
provider uses the NAS WebDAV service. SMB or SFTP are alternatives if those
services are enabled on your NAS.

### Dropbox

Authorize the correct account in the provider's browser sign-in. Check the
selected path carefully before a large first import. With Dropbox Business,
rclone's personal root and the team root differ; a leading `/` selects the team
root where your account is allowed to see it. See
[rclone Dropbox configuration](https://rclone.org/dropbox/).

Native documents such as Dropbox Paper may need a separate supported export.
An unresolved native document remains a coverage exception; do not assume that
a successful ordinary-file transfer made it readable offline.

### S3-compatible storage

Select the exact bucket and prefix you need. Use explicit credentials stored in
the vault; this integration refuses environment-based credential lookup. Avoid
write and delete permissions for a download connection. The import does not
automatically download every historical object version. Follow the provider's
instructions for retrieving objects from archive storage classes before
expecting a local copy. See [rclone S3](https://rclone.org/s3/).

An S3 ETag is not universally an MD5 checksum, especially for multipart or
certain encrypted objects. OfflineWerk must not treat an unsupported remote
hash as proof of matching file contents. See
[Amazon S3 object metadata](https://docs.aws.amazon.com/AmazonS3/latest/API/API_Object.html).

### SMB and SFTP

For SMB, create a NAS account with read permission for the chosen share and test
that account's actual folder access. An internet outage can leave the local
network and NAS working; a power failure or failed router may remove that
access. The already downloaded OfflineWerk files remain local. See
[rclone SMB](https://rclone.org/smb/).

For SFTP, verify the server's SSH fingerprint using an independent trusted
channel, such as the NAS console or an administrator you already trust. Store a
correct `known_hosts` file inside the registered data library and configure its
absolute path as `known_hosts_file`. It contains public host keys, not your
private login key. Merely fetching a key from the same unverified connection
does not establish the server's identity.

OfflineWerk requires host-key verification even though rclone's general SFTP
defaults can omit it. It also refuses custom shell or hashing commands in an
imported configuration. A host-key change needs investigation and a newly
verified entry. See [rclone SFTP](https://rclone.org/sftp/).

## Maintain the local archive

Review jobs after reconnecting to the internet or NAS. A locked vault, missing
drive, unreachable source, expired authorization or insufficient space can
block a scheduled import. Unlock or repair the relevant connection, then resume
or retry the job. The last checked date remains meaningful only together with
its selected scope and unresolved exceptions.

Keep the files, history and per-connection database together when backing up
the registered library to a second device. The archive is not an atomic
snapshot of a changing remote service. Test recovery and offline opening before
depending on it during an outage.

The provider declarations and local validation are included in OfflineWerk.
Automated archive-import checks do not prove a live Dropbox, NAS, Nextcloud or
S3 account has been tested. Your first import and representative offline-file
checks remain necessary on your actual accounts, server versions and hardware.

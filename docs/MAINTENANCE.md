# Keeping an installed OfflineWerk up to date

English | [Deutsch](MAINTENANCE.de.md)

Open **Updates** in the OfflineWerk dashboard. Compatible application, engine
and content updates do not require reinstalling the operating system. Your
personal records remain on the registered data drive. New installation images
are built separately for new computers.

## Applications and content from GitHub

The image publisher supplies an independently verified public signing policy
when building the image. An empty policy is shown as unconfigured; downloading
a file from GitHub alone does not make it an approved update. The private
signing key belongs only to the publisher. Normal updates do not require
entering the public key again on each computer.

Connect the registered data drive and open Updates:

1. Select the stable or preview channel. New configurations check the stable
   channel every 24 hours after desktop login while the drive is connected.
2. Select **Check for updates** to check immediately. The display shows newer
   compatible components and reasons why a component is blocked.
3. Use **Download updates**, or allow automatic download in the update settings.
4. Select **Install available updates**. Software changes request administrator
   authentication. Approved content can also be activated automatically when
   you select that mode.
5. If requested, use **Restart interface**. This starts the new program version;
   it does not reinstall the system or discard your application databases.

The updater verifies publisher signatures, artifact hashes and lengths,
architecture, dependencies, supported data formats and catalog sequence. The
cumulative channel includes required earlier updates for computers that skipped
releases. It does not silently install incompatible versions or downgrade a
component. Network failure leaves existing offline content usable; the scheduler
retries later. Downloads and installations are separate visible stages.

While executable files are being replaced, other application actions pause and
the credential vault locks. Keep the computer powered and the drive attached.
The privileged package operation runs separately from the dashboard process.
After interruption, inspect the displayed recovery state before repeating an
installation. Signatures protect authenticity; they do not prove a release is
bug-free or that instructional content has received professional review.

See [component updates](COMPONENT_UPDATES.md) for USB updates, recovery and the
boundaries of data-schema compatibility. A future incompatible major version
needs an explicitly supported migration; the updater refuses unknown migrations.

## Debian programs and CoMaps

The same Updates view has **System and native applications**. This covers
programs obtained through Debian, including VLC, Kiwix, the browser and rclone,
and the separately installed CoMaps application with its Flatpak runtimes.

Choose **Check system and CoMaps** and authenticate as an administrator. The
check refreshes signed Debian package indexes and records a plan that expires
after one hour. Review the listed package versions, then choose the relevant
installation button. Each plan is used once; check again before another native
operation.

Debian maintenance stays within the configured Debian 13 release and its
security/update pockets. It does not remove packages, change the Debian major
release or replace OfflineWerk packages through the Debian channel. The actual
installed versions are checked after installation. CoMaps uses the exact signed
app/runtime commits supplied by an installed maps component; it does not follow
an arbitrary Flatpak latest version. After installing a new OfflineWerk maps
component, check native applications to deploy its new runtime pin.

Native operations run in an administrator-owned system service so closing the
desktop session does not terminate package installation. The page shows failures
and whether the operating system requests a computer restart. Save your work and
restart from the desktop when necessary. There is no automatic computer reboot.
An incomplete dpkg transaction requires administrator recovery before another
native update; a successful process exit alone is not reported as proof that all
planned versions were installed.

## What is updated from where

| Item | Update route | Personal data |
| --- | --- | --- |
| OfflineWerk core, dashboard, apps and engines | Signed cumulative GitHub component channel | Existing HDD state retained; supported migrations use backups |
| Versioned guide/content packs | Signed content artifacts with their own versions | Notes and progress remain attached to their editions |
| Large map and knowledge archives | Their collection managers and verified source catalogs | Downloaded to the data drive |
| Cloud and NAS files | Configured provider jobs after manual vault unlock | Local changes, history and coverage exceptions remain visible |
| Debian programs and base packages | Signed Debian 13 maintenance | No data-drive formatting or replacement |
| CoMaps and Flatpak runtimes | Exact packaged maps profile, through native maintenance | Map collections remain on the data drive |

## Check an installed system

The [installation acceptance guide](maintainers/ACCEPTANCE.md) provides a
read-only report and a separate disposable package-update test. It distinguishes
failed, unavailable and unperformed checks. An installable PC image is an ISO;
the Raspberry Pi image is an `.img.xz` file. Hardware, real account imports and
independent clinical/source approvals cannot be inferred from package tests.

Choose **Check this installation → Create installation report** in Updates to
run the local observations and download their JSON report. No report is uploaded;
review the hardware/version information before sharing it.

The corresponding [publisher guide](maintainers/PUBLISHING.md) explains the
one-time signing setup and the gated release workflow. The repository does not
ship a production private key or claim that a public update feed is already
operational before the publisher has configured it.

# Checking an installation and its update path

English | [Deutsch](ACCEPTANCE.de.md)

OfflineWerk provides two different checks: a read-only observation of the
installed desktop, and a destructive package lifecycle test confined to a
disposable Docker container. Neither result grants hardware, medical-content or
public-release approval. The original [release gates](../RELEASE_GATES.md)
continue to apply.

## Observe an installed desktop

Open **Updates → Check this installation → Create installation report** in the
dashboard. The results appear locally and can be downloaded as JSON using your
browser's normal download location and permissions. No report is uploaded.
Finish running jobs before starting the report. The same read-only checks are
available from the command line below, which also supports a private output file.

Run the following as the desktop user after opening OfflineWerk and attaching
the registered data drive:

```bash
python3 -I /usr/share/offlinewerk/scripts/accept-installed.py
```

To retain a report, add `--output` with a new filename in an existing directory
on your data drive. The command refuses existing files and symbolic output
paths; it creates a private file with mode `0600`. `--config` selects another
host binding, and `--port` selects the local OfflineWerk interface port. Reports
are never sent to a server automatically.

The probe checks:

- Installed Debian component identities, versions and dependency availability,
  then hashes the actual packaged files under `/usr`. Administrator-edited
  `/etc` conffiles are excluded from byte equality; update trust is inspected
  separately.
- Debian's `dpkg --audit` result and the current process/host memory guard.
- Enrollment of non-revoked code and content signing roles. This check does not
  fetch a catalog or certify the enrolled publisher's identity.
- The registered external volume and application database integrity/schema.
  SQLite inspection uses immutable read-only connections; active journals or a
  changing database cause a failed observation instead of reading stale state.
- The active user manager service and authenticated loopback dashboard/status
  endpoints, including agreement between the running and installed core.

The JSON contains `checks` with `passed`, `failed`, `unavailable` or `not-run`
results. Each entry has bounded evidence or a diagnostic code. It omits access
tokens, account contents, personal filenames and database payloads. Version,
hardware model, memory capacity and a hash of the volume identity are included.
Review a report before sharing it.

Exit code `0` means all automated observations passed; `2` means at least one
did not pass; `1` means the report could not be produced. Even a result of `0`
keeps `acceptance_complete`, `hardware_execution_verified` and
`public_release_approved` false. Cold boots, physical disk/power faults, native
GPU/media behavior, real provider exports, clinical review and source/release
approval remain separate cases marked `not-run`. A source checkout does not
satisfy the installed-component check.

The probe does not install or remove packages, format/mount a drive, migrate a
database, change swap, unlock the credential vault, or restart a service. If a
database is busy, stop the relevant work normally and run the observation again.

## Test actual installed package updates in Docker

This test uses real APT/dpkg installation and the **installed** OfflineWerk
update engine. Supply a complete older package build and a newer signed
bundle containing a higher core version, at least one higher application and
engine version, and a content pack. For example, use the actual `0.2.0` package
set as a baseline for `0.2.1`. Building source twice with unchanged versions does
not exercise an upgrade.

See [component packages](COMPONENT_PACKAGES.md) and
[signed component updates](COMPONENT_UPDATES.md) for the package, catalog and
trust contracts. Select the public signing policy independently of the bundle;
the runner rejects a trust file supplied inside that bundle. Never include a
private signing key in the acceptance inputs.

Prepare the dedicated Debian 13 dependency image on a machine with local Docker
Engine or Docker Desktop's Linux engine:

```bash
docker build --tag offlinewerk-acceptance:local docker/acceptance
```

This preparation needs internet access to obtain Debian packages. For a pinned
builder, set `--build-arg DEBIAN_BASE=debian:13-slim@sha256:...` to an independently
verified image digest. The runner records and uses the resolved immutable Docker
image ID. Mutable base tags and refreshed Debian package indexes are not a claim
of reproducible operating-system builds.

Replace the example paths with your actual build, signed bundle, independently
selected public trust file and a **new** report directory:

```bash
python3 scripts/acceptance-docker.py \
  --baseline /srv/offlinewerk/packages-0.2.0 \
  --bundle /srv/offlinewerk/update-0.2.1 \
  --trust /srv/offlinewerk/publisher-public.json \
  --output /srv/offlinewerk/acceptance-0.2.0-to-0.2.1
```

The lifecycle container runs with `--network=none`. It receives read-only
artifact/trust inputs and a new writable report directory; it receives no host
device, Docker socket or existing personal library. Its temporary `/data` uses
an 8 GiB size limit, with only small synthetic records actually written. It has
a 3 GiB memory limit. A remote Docker daemon is rejected because local bind
paths would refer to another machine.

The runner performs these steps:

1. Verify the baseline package bytes against their build receipt; install all
   of them with actual APT, dependency checks and `--no-download`.
2. Verify actual installed manifests/dpkg versions and create synthetic records
   in every application database plus a personal-file sentinel.
3. Start the installed backend and check its actual HTTP version.
4. Apply the signed bundle using the baseline's installed update engine and the
   actual installed root helper. APT simulation, signature verification,
   package installation and version receipts execute normally.
5. Start a fresh backend process; check that it loads the new core version.
   Verify records and unchanged-schema personal database/file bytes, plus
   activated content pointers, versions and actual payload hashes.
6. Purge all installed OfflineWerk packages, audit dpkg and verify that personal database/file
   bytes remain intact.

The report explicitly identifies two test boundaries: physical ext4/USB mount
metadata is injected in the test runner, and the already-root container calls
the real privileged helper directly instead of exercising desktop polkit.
The backend is a subprocess, not a fully booted graphical systemd session.
Those substitutions exist only in the acceptance runner, not in production
configuration. The unchanged-schema byte check intentionally catches data
edits; a future approved schema-changing migration needs its own semantic
preservation case.

Output includes `runner.json`, `container.log` and, after container execution,
`lifecycle.json`. A run without Docker records `unavailable`. A bundle without
content records the content case as `not-run` and returns an incomplete/failed
overall result. A modeled orchestration unit test is not a container execution.
The controller returns `0` only for an actually successful complete container
run; otherwise it returns `2`. No package is installed on the caller's host.

## Current evidence and remaining work

The implementation was checked with real temporary SQLite files and a real
loopback HTTP server, plus isolated tests of command construction, read-only
mounts, missing Docker, remote-context refusal and output protection. The
development environment has no Docker daemon or populated Debian package
database suitable for this lifecycle, so the complete container run has **not**
been executed here. It must not be reported as a successful installed-system
upgrade until a retained `lifecycle.json` records that actual run.

This runner covers a split-package baseline. The older `0.1.x` monolithic
package-to-split transition needs a separate actual migration run. Full image
build/install, graphical polkit/systemd behavior, actual HDD failure/recovery,
X270/Pi boot/GPU qualification and independent medical/source review also
remain outside these checks. Use the resulting files as supporting evidence
for the [release-evidence workflow](RELEASE_EVIDENCE.md); the reporter cannot
sign off those independent gates.

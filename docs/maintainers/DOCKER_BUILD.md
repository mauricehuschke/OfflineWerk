# Build OfflineWerk with Docker

English | [Deutsch](DOCKER_BUILD.de.md)

This guide is for people building and validating OfflineWerk images. To install
an image that has already been published, use the [user guide](../INSTALL.md).
The [general build guide](BUILD.md) describes the output, source requirements,
and release limitations.

The repository includes a Debian 13 build environment with the required tools.
The launcher builds a container from it and runs the same distribution builder
used for a native Debian build. The result is a PC ISO or Pi image together with
a download directory. The container itself is not an OfflineWerk installation
medium.

**Validation status:** The Docker integration is a build recipe. No Docker Engine
was available in the development environment, so neither a complete container
run nor an image produced by it was tested there. The Compose configuration was
validated with Compose v2.39.4. Bash and PowerShell 7.6.10 were run on Linux with
plan invocations and tests of the arguments passed to Docker. Windows PowerShell
5.1 and Docker Desktop on Windows were not run. Details are recorded in the
[validation report](../VALIDATION.md). A successful tool check does not replace
an image build or a boot and installation test on the claimed device.

## Containers, virtual machines, and privileges

On a Linux build machine, the container uses that machine's kernel. Docker
Desktop on Windows provides a Linux VM in which Linux containers run. This
allows Debian to run inside the container without installing Debian separately
on the Windows machine. The Docker server's architecture and kernel
capabilities still determine what is possible. See
[Docker: platforms and architecture](https://docs.docker.com/build/building/multi-platform/)
and [Docker Desktop: WSL 2](https://docs.docker.com/desktop/features/wsl/).

The builder runs as root with `privileged: true`. This is required by the recipe
for mounts, chroot, loop devices, and the Pi builder's use of `systemd-nspawn`.
An ordinary application container is insufficient. **A privileged container is
not a security boundary against its Linux host.** Docker grants it broad device
and kernel privileges. On Docker Desktop, those privileges initially apply to
the Docker Linux VM. Use a dedicated build machine or Docker environment and
only reviewed source code. The
[Docker documentation for `--privileged`](https://docs.docker.com/reference/cli/docker/container/run/#privileged)
explains these privileges.

The supplied configuration mounts neither the Docker socket nor the host's root
filesystem. The source tree is mounted read-only. These restrictions limit the
recipe's normal file access; they do not remove the extensive privileges
conferred by `privileged`. No physical disk is selected as an installation
target: the distribution builder creates image files and does not accept target
devices such as `/dev/sda`. The device access made possible by `privileged`
nevertheless remains available.

Rootless Docker is not supported. It runs in a user namespace, and setting
`privileged` does not simply grant the rights required here. Being root inside
the container also does not necessarily mean that the Docker daemon is running
rootful. See [Docker Rootless Mode](https://docs.docker.com/engine/security/rootless/).
An engine restricted by organizational policy must allow the required
operations; the launcher does not bypass such policies.

## Suitable build machines

| Machine and Docker server | Target | Status |
| --- | --- | --- |
| Intel/AMD Linux, local rootful Linux Engine, `amd64` | `pc-amd64` | Intended native PC build path |
| Intel/AMD Windows, Docker Desktop with the WSL 2 backend and Linux Engine, `amd64` | `pc-amd64` | Intended Windows path; the container check tests the required kernel operations |
| ARM64 Linux, local rootful Linux Engine, `arm64` | `raspberrypi-arm64` | Intended native Pi build path; output targets Pi 4 Model B and Pi 5 |

The launcher checks the **server architecture**. An amd64 Docker server cannot
build Pi images with this recipe, and an arm64 server cannot build PC images.
These builds do not use QEMU or Docker Desktop's automatic emulation. The
platform setting selects the appropriate Debian container image; it does not
replace a native CPU. This is a limitation of this build recipe, not of Docker
in general. Windows on ARM, Apple Silicon, and other Docker Desktop backends
are therefore not claimed as validated build platforms.

The Docker server must be local. TCP and SSH contexts are rejected because the
source and output directories are mounted from the local machine. A bind mount
refers to the Docker daemon's machine; a remote daemon cannot read the local
checkout this way. See [Docker: bind mounts](https://docs.docker.com/engine/storage/bind-mounts/).

## Prepare Docker and disk space

Linux requires a running Docker Engine, the Compose plugin providing
`docker compose`, and Bash. The user must already have permission to operate
the local engine. Install Docker using the
[official instructions for your distribution](https://docs.docker.com/engine/install/).
The launchers do not change Docker access permissions on the host.

On Windows:

1. Install [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)
   and configure hardware virtualization and WSL 2.
2. Use the **WSL 2 backend** and **Linux containers** in Docker Desktop.
   The current Docker documentation requires WSL 2.1.5 or later and recommends
   an up-to-date WSL release.
3. Start Docker Desktop. Place the checkout in a local directory and run the
   PowerShell commands below from its root directory. Alternatively, use the
   Bash launcher in an integrated WSL 2 distribution.

The host machine should have at least **8 GB of RAM**; more is useful for this
substantial build. Windows and the Docker/WSL VM share that memory. RAM, CPU,
and swap limits for WSL 2 are set in WSL configuration, not through Docker
controls intended for other backends. See
[Docker Desktop: resources](https://docs.docker.com/desktop/settings-and-maintenance/settings/#resources)
and [WSL 2 recommendations](https://docs.docker.com/desktop/features/wsl/best-practices/).

Allow **at least 100 GiB of free space**, preferably **150–200 GiB**, for working
data and output. Unpacked operating systems, runtime files, and corresponding
package sources account for much of this requirement. The build checks the
space available in its environment. If the working volume and output are on
different filesystems, both must have enough space; the same free space must
not be counted twice as an independent reserve.

With Docker Desktop, both the underlying Windows drive and the Docker Linux
VM's storage must have room. Free space on another Windows drive does not
automatically enlarge the Docker volume. Earlier working directories are
retained and reduce the space available for subsequent runs.

## Where files are stored

| Path in the container | Storage | Contents |
| --- | --- | --- |
| `/source` | Host checkout, read-only | The source tree supplied for this run |
| `/work` | Named Docker volume for each target | Working copies, unpacked filesystems, and intermediate data |
| `/output` | `dist/docker` in the checkout, writable | Run logs and completed download directories |

The working volumes are named `offlinewerk-build-pc-amd64-work` and
`offlinewerk-build-raspberrypi-arm64-work`. Each invocation receives a new run ID
and its own directories. Separate invocations therefore do not share the same
working or output directory.

Before building, the container copies the approved project files to `/work`.
Text files with an interpreter directive on their first line receive the
required Linux execute permissions; Windows line endings in recognized text
files are normalized in the copy. The host checkout remains unchanged. The
source record documents this normalization and the checksums of the files
actually used.

The Linux filesystem is assembled inside the Docker volume. A Windows bind
mount is suitable for exchanging sources and completed files, but it does not
automatically provide every Linux filesystem property. Do not replace `/work`
with a directory on `C:` or `/mnt/c`. Docker manages the named volume separately
from the container's temporary filesystem, so it remains after the container
is removed. See [Docker: volumes](https://docs.docker.com/engine/storage/volumes/).

When using the Bash launcher in WSL, preferably keep the checkout in the WSL
distribution's Linux filesystem. Docker recommends this for better filesystem
performance. The PowerShell variant still uses the local Windows checkout;
its substantial Linux build operations also run in the named volume.

## Build a PC ISO

Run every example from the root of the checkout. `plan` only displays the
intended parameters: it neither invokes Docker nor writes files. It therefore
does not validate the installed engine.

### Linux or WSL with Bash

```bash
bash scripts/build-docker.sh --target pc-amd64 --plan
bash scripts/build-docker.sh --target pc-amd64 --check
bash scripts/build-docker.sh --target pc-amd64 --action build
```

### Windows with PowerShell

```powershell
.\scripts\Build-OfflineWerkDocker.ps1 -Target pc-amd64 -Plan
.\scripts\Build-OfflineWerkDocker.ps1 -Target pc-amd64 -Check
.\scripts\Build-OfflineWerkDocker.ps1 -Target pc-amd64 -Action build
```

For `check` and `build`, the launcher checks the local Linux Engine and its
architecture, then builds the builder image. `check` performs small, real tests
of the build prerequisites inside the container. These use a dedicated
128 MiB image file with test partitions; no physical disks are formatted.
The Pi target additionally tests a short `systemd-nspawn` invocation.
`build` also starts the complete distribution build. The first invocation needs
internet access for the Debian container image and build packages; building the
distribution downloads additional packages, sources, and runtimes.

The defaults are target `pc-amd64`, action `build`, and container base image
`debian:trixie-slim`. Set a different base image with `--debian-image` or
`-DebianImage`. A reviewed Debian 13 image digest can be specified this way for
a documented build series. Such a digest does not freeze packages subsequently
downloaded through APT and therefore does not provide complete bit-for-bit
reproducibility.

## Supply public update trust and corresponding sources

The host launchers can bind two explicit inputs read-only. Complete the
[publisher signing setup](PUBLISHING.md) once; provide its public policy, never
the private key. The optional runtime-source directory must contain the receipt
and exact archives described in [source intake](SOURCE_INTAKE.md).

```bash
bash scripts/build-docker.sh --target pc-amd64 \
  --update-trust /srv/offlinewerk/publisher-public.json \
  --runtime-sources /srv/offlinewerk/runtime-sources
```

```powershell
.\scripts\Build-OfflineWerkDocker.ps1 -Target pc-amd64 `
  -UpdateTrust 'D:\OfflineWerk\publisher-public.json' `
  -RuntimeSources 'D:\OfflineWerk\runtime-sources'
```

Both options also work with the Pi target on its native arm64 builder. `--plan`
or `-Plan` prints the planned read-only mounts without opening the optional
inputs or contacting Docker. Actual runs reject missing/nonregular inputs;
the Linux controller validates the public-policy schema before image work.
The copied image policy is checked again and recorded in the download metadata.
Omitting trust produces an explicitly unconfigured development image, not a
working authenticated update subscription.

## Build a Pi image

On a **native arm64 Linux Docker server**:

```bash
bash scripts/build-docker.sh --target raspberrypi-arm64 --plan
bash scripts/build-docker.sh --target raspberrypi-arm64 --check
bash scripts/build-docker.sh --target raspberrypi-arm64 --action build
```

This target creates an image based on Raspberry Pi OS 13 for Raspberry Pi 4
Model B and Raspberry Pi 5. The container additionally needs working loop
devices, partition discovery, and the kernel operations required by
`systemd-nspawn`. These include an available loop driver and a writable cgroup
v2 filesystem inside the container's private namespace. The dedicated container
check tests these prerequisites. The intended invocation needs neither a host
D-Bus nor an outer systemd running as PID 1, nor an additional bind mount of
host `/dev` or host cgroups. An arbitrary ARM container on an x86 machine is
insufficient. See [Raspberry Pi build](RASPBERRY_PI.md) for model-specific
limitations and first-boot behavior.

## Logs and output

The launcher displays the run ID and the running container's name,
`offlinewerk-build-<run_id>`. The output directory is:

```text
dist/docker/<run_id>/
  build.log
  run.json
  download/
```

The running builder container writes `build.log`. If building that container
or the preceding Docker check fails, use the error shown in the calling
terminal; a run log may not exist yet.

`run.json` records the target type, timings, checked resources, and actual
completion status. `check-passed` means that the container check succeeded;
`built` means that the distribution build was exported successfully; `failed`
records a caught error. A run still marked `checking` or `building` is not a
completed success, for example after an abrupt termination.

After a successful full run, `download/` contains the image, download page,
checksums, user guides, and collected sources. The default page is the English
`index.html`, with a German `index.de.html`; the guides are provided in both
languages as HTML and Markdown, alongside `SOURCES.md` and `SOURCES.de.md`.
The tool check does not create an installation image. An interrupted build can
leave incomplete files; the presence of a directory alone does not indicate
success. Successful process completion, the generated evidence, and the release
checks in the general build guide are what matter.

On Linux, the launcher passes the calling user's UID and GID so exported files
can belong to that user. PowerShell on Windows does not pass a Linux UID/GID;
permissions there follow those of the shared Windows output directory. The
named working volume remains Linux storage managed by the builder.

The launcher does not publish anything automatically. In particular, a Docker
build does not turn a development build into an approved distribution. The
known gap in corresponding Flatpak sources and the required hardware
validation still apply; see [Sources and publication](BUILD.md#sources-and-publication).

## Stop and clean up

While a build is running, stop its displayed container from a second terminal:

```text
docker stop offlinewerk-build-<run_id>
```

Replace `<run_id>` with the actual run ID shown by the launcher. Wait for the
container to exit before removing its working data. A new invocation starts
a new run; automatic resumption of an interrupted distribution build is not
promised.

The launchers delete neither earlier output nor the named working volume.
After reviewing its logs, you can remove an output directory that is no longer
needed from the host. To discard all intermediate working data for a target,
remove its named volume **only when no build for that target is running and all
needed results have been saved**:

```text
docker volume rm offlinewerk-build-pc-amd64-work
```

For the Pi, use `offlinewerk-build-raspberrypi-arm64-work` instead. This removes
all intermediate data for the target, not just the latest run. The next start
creates a new working volume. Removing this volume does not delete the host's
`dist/docker` directory.

## If the container check fails

| Message or observation | Recommended next step |
| --- | --- |
| Docker is missing or the engine does not respond | Install or start Docker and check the selected local context |
| Windows Engine instead of Linux Engine | Switch Docker Desktop to Linux containers with the WSL 2 backend |
| Wrong architecture | Use a native build server for the target; a platform setting or QEMU is not a substitute in this recipe |
| Rootless Engine or a denied mount/loop/namespace operation | Use a dedicated rootful build environment; on managed machines, arrange the required permissions with the administrator |
| Insufficient space despite free space on a Windows drive | Check Docker/WSL storage and the host output drive separately; selectively remove your own working data that is no longer needed |
| Build fails after a successful check | Read `build.log` for that run; the tool check cannot rule out network, package-source, or runtime errors |

The relevant repository files are `docker-compose.build.yml`,
`docker/builder/Dockerfile`, the container startup files in `docker/builder/`,
and the two host launchers in `scripts/`. Changes to these files belong in the
same review as changes to the native distribution builder.

# Hardware targets and acceptance evidence

English | [Deutsch](HARDWARE_ACCEPTANCE.de.md)

**All listed configurations are qualification candidates. None is hardware
qualified by this change.** The machine-readable register is
[hardware-targets.json](../../profiles/hardware-targets.json). Every entry has
`qualification_status: unqualified`, `hardware_validated: false`,
`artifact_sha256: null` and an empty evidence list. The register also states
`public_release_approved: false`.

These are deliberately different claims: a build recipe exists; an image was
built; an exact image boots; an installed configuration works offline; and a
public release is approved. A profile, package build, mock, fixture or source
test does not establish a later claim. The active behavior is defined in the
[implementation contract](../CONTRACT.md), with historical checks in the
[validation record](../VALIDATION.md).

## 1. Exact candidate matrix

| Candidate ID | Build target | Reference configuration | Qualification |
|---|---|---|---|
| `thinkpad-x270` | `pc-amd64`, `amd64` | Lenovo ThinkPad X270; user-specified 8 GB RAM, 128 GB SSD and 2 TB external HDD | No target-device inspection or accepted image evidence |
| `raspberry-pi-4b` | `raspberrypi-arm64`, `arm64` | Raspberry Pi 4 Model B; current recipe requires 4 GiB RAM, recommends 8 GiB; microSD minimum 32 GB, recommended 64 GB | No target-device inspection or accepted image evidence |
| `raspberry-pi-5` | `raspberrypi-arm64`, `arm64` | Raspberry Pi 5; same recipe memory/media requirements | No target-device inspection or accepted image evidence |

The X270 capacities are nominal values supplied for the project, not measured
free space or a universal minimum for every PC. Its CPU, GPU, firmware, USB
enclosure and GNSS receiver have not been inspected and remain unknown. Do not
infer an actual graphics configuration from the model name.

Pi requirements are taken from the existing
[Pi build profile](../../profiles/raspberrypi-arm64.json); they are build inputs,
not measured memory usage or proof that every listed configuration performs
adequately. Actual board revision, memory, firmware, graphics, power supply,
cooling, boot medium and HDD enclosure must be captured during acceptance.
Unknown CPU/GPU fields in the register describe the lack of an observed device
record; they do not claim that public model specifications are unavailable.

The PC recipe targets BIOS and UEFI paths separately. Secure Boot needs its own
evidence before it is advertised. The Pi recipe has a board-specific boot path;
there is no generic ARM image, approved 32-bit target or automatic support for
other Raspberry Pi models, Apple Silicon or arbitrary ARM boards. Alternative
Pi boot media need separate testing. See the [build guide](BUILD.md) and
[Pi integration guide](RASPBERRY_PI.md).

## 2. Evidence record for an exact configuration

Every acceptance record must identify:

- The tested image's exact filename, SHA-256, architecture, build target,
  source revision, package inventory and relevant runtime/profile versions.
- The actual device model/revision, RAM, CPU/GPU, firmware, boot mode, system
  medium, external drive/enclosure, display/input and network configuration.
- Test date, responsible tester, procedures, results, logs and remaining
  exceptions. Distinguish direct observations from specifications or injected
  test values.
- Each required gate and conditional feature, with `not-run`, `pass`, `fail` or
  justified `not-applicable`. A required feature cannot pass through an
  unsupported or unjustified exemption.
- The explicit reviewed scope of the qualification: which image, model,
  configuration, boot path and optional features it covers.

A record must be reproducible and usable offline. Preserve logs and screenshots
where they substantiate a result, but remove credentials, account names, personal
files and unnecessary serial numbers before publication. Keep private detailed
records separately when necessary. A bare boolean or a screenshot of the desktop
does not replace the record.

Changing the image or a material driver, bootloader, runtime, power or storage
component requires impact review and rerunning affected gates. Qualification of
one Pi model or an 8 GiB board does not qualify the other model or a 4 GiB
configuration. A different PC can become a new recorded candidate; the X270
result must not be generalized to all laptops.

## 3. Required baseline gates

Stable gate identifiers in the JSON register refer to the following procedures.
They describe acceptance work still to be performed, not test results.

| Gate | Procedure and required evidence |
|---|---|
| `artifact-identity` | Verify the actual bootable image and its hash; retain build inputs, installed-package and runtime inventories. A format fixture or source ZIP is not an installation image. |
| `boot-and-install` | Boot each intended path and install to the intended system medium; verify first reboot and preserved separation from the data HDD. Record BIOS/UEFI separately; use the actual Pi model's board boot. |
| `first-user-session` | Create the personal account without a shared default password; verify first login, OfflineWerk startup, menus, wallpaper, local help and relaunch. Check that later login preserves user choices. |
| `graphics-and-input` | Exercise display modes, keyboard, pointer/touch where claimed, browser, native applications, readability and accessibility on the actual driver stack. |
| `network-and-clock` | Check offline startup, later connectivity changes and a plausible clock; distinguish internet reachability from a LAN NAS. Do not bypass TLS or update verification to hide clock failures. |
| `external-volume-identity` | Bind the correct compatible volume; reject an incorrect identity and an empty internal mountpoint. Verify ownership and readable content after reconnecting. |
| `volume-failure-recovery` | On expendable storage, test unavailable, read-only and full volumes, removal and interrupted writes. Verify consistent recovery and truthful status; no substitute writes to the system disk. |
| `cold-offline-workflows` | Disconnect public internet and, separately, all networking; cold-boot and exercise actual installed maps, knowledge, files and media with no remote assets. Test reachable NAS use in a separate LAN-only scenario. |
| `data-placement` | Trace application profiles, personal files, caches, downloads, credentials, temporary data, logs and swap. Record any deliberate exception instead of silently claiming all personal data stay on the HDD. |
| `restore-on-second-host` | Restore a consistent independent backup onto another physical drive and rebind it on another supported host. Check identities, schemas, readable files and encryption recovery when applicable. |
| `power-and-suspend` | For the laptop, test battery reporting, low-power behavior and suspend/resume. For Pi, record supply/cooling and restart behavior; absent suspend support must not be advertised. Test interruption recovery only on expendable media. |

The storage tests do not authorize formatting a user's existing drive. The
current wizard still binds an already prepared volume. Any future destructive
provisioning implementation requires its own confirmed-device and system-disk
protection tests before use.

## 4. Conditional feature acceptance

**Secure Boot:** record the actual firmware mode and verified boot/install path.
Configuration in a recipe is not proof of working Secure Boot. An untested path
remains unclaimed even if ordinary UEFI boots successfully.

**Maps and positioning:** download the entire chosen approved world generation
and verify every file; exercise offline display, search and meaningful walking,
cycling and driving routes across representative regions. Check contour/elevation
features separately. Live positioning requires an actual GNSS fix, movement and
tested driver/application integration without Wi-Fi positioning. Record Linux
speech and text guidance separately. A complete provider archive does not prove
complete geography, current access restrictions or a globally complete official
topographic series. See [world archive acceptance](../RELEASE_GATES.md).

**Three.js and rich media:** before releasing these proposed features, measure the
actual renderer/browser/driver combination, resource use, loading and interaction.
Test context loss, unavailable WebGL, keyboard access and the essential 2D/text
fallback. Verify representative large videos, seeking, subtitles and native VLC
launch without loading whole media files into RAM. These features remain outside
the active platform contract until implemented and tested.

**Alternative Pi system media and unattended operation:** test the exact boot
firmware, medium, mounting, account and credential-unlock setup. Current
microSD/user-session behavior is not evidence for USB/NVMe boot or jobs before
login. Publicly claimed combinations need their own records.

**Encryption and cloud providers:** use an explicitly authorized fixture/account;
verify unlock, loss of authorization, readable exports, missed updates and
recovery. Merely copying an encrypted container or provider-specific backup file
does not demonstrate offline access to its contents.

## 5. Reporting and release decisions

Keep missing evidence as missing. Do not replace unknown values with expected
specifications, turn a successful test double into a physical-device result or
mark a target qualified because its profile passes structural checks. Machine
readability helps export the declared scope; it does not certify the declaration.

Changing a target's qualification requires a reviewed evidence record with the
tested artifact hash and all applicable gates. Update the JSON declaration and
both documentation languages together. The release builder must not infer
`public_release_approved` from profile existence or a source/package check.

Hardware acceptance is one release condition. Corresponding sources, licensing,
application/content compatibility and any required medical/editorial approvals
remain independent requirements. In particular, the existing
[build guide](BUILD.md) records the still-open corresponding-source requirement
for bundled Flatpak applications and runtimes. Neither this register nor a future
hardware pass closes that requirement.

The [inactive successor contract](PLATFORM_CONTRACT.md) defines proposed
application and data boundaries. This document contains the maintained technical
qualification criteria, not the separate operational milestone schedule.

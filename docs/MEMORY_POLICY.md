# Protecting private information in memory

English | [Deutsch](MEMORY_POLICY.de.md)

OfflineWerk checks the running computer before it unlocks credentials or starts managed processes that need private information. If that check fails, the operation stops with `memory_policy_unqualified`. An encrypted data drive alone does not make temporary memory safe: ordinary disk swap, hibernation and crash dumps can save memory to the system disk.

## What the check requires

The intended OfflineWerk image uses compressed RAM through **zram**, with no disk backing device. Having no swap is also accepted. An active disk swap partition, swap file or unverified swap device is blocked, including encrypted disk swap: this first policy deliberately supports only the configurations it can verify.

Hibernation, hybrid sleep and suspend-then-hibernate must be disabled. Normal suspend keeps memory powered and is a separate hardware acceptance check. The kernel must have no active resume target. Managed processes must have zero soft and hard core-dump limits, and system crash-dump storage and processing must be disabled.

The check reads the current kernel and effective configuration. A successful image build, a configuration receipt or an earlier successful check does not override the current result.

## During installation

On a PC, choose a partition layout **without a disk swap partition or swap file**. The live image includes the intended policy, but the installer can create new swap or resume configuration. Reboot into the installed system and check again.

The Pi image builder applies the same policy to the image. Neither a PC build receipt nor a Pi build receipt proves that the policy is active on your physical computer.

See [Installation](INSTALL.md) for the complete setup sequence.

## When an operation is blocked

The dashboard reports the failed checks. You can also open a terminal and run:

```bash
offlinewerk memory-policy
```

The report contains `qualified`, `active_swap` and a list of reasons. Exit code 0 means this process and running host passed the supported checks; exit code 1 means they did not.

Ask the administrator of an existing Debian installation to review the reported swap, resume and crash-dump settings. Back up the computer before changing its storage or boot configuration, make the necessary changes deliberately, and reboot before checking again. OfflineWerk does not automatically run `swapoff`, remove a swap partition or rewrite an existing host's boot settings. The image-construction script is for disposable build roots and refuses an ordinary running host.

If the policy changes after credentials were unlocked, private operations are blocked and the managed vault is locked. Correct the cause and unlock again; bypassing the check is not a supported configuration.

## Limits

This policy reduces accidental persistence of plaintext memory. It does not prevent an administrator, a compromised kernel, hostile hardware or physical memory extraction from accessing data. It also does not erase swap files or crash dumps created before the policy was enabled.

zram uses RAM and CPU time; it does not add physical memory. On an 8 GB laptop, run large applications selectively and keep an independent backup. The actual cold-boot, suspend and low-memory behaviour remains part of device acceptance.

Technical configuration and the image-only application path are described in [Component packages and images](maintainers/COMPONENT_PACKAGES.md).

## References

- [Debian 13 zram-generator configuration](https://manpages.debian.org/trixie/systemd-zram-generator/zram-generator.conf.5.en.html)
- [systemd sleep settings](https://www.freedesktop.org/software/systemd/man/257/systemd-sleep.conf.html)
- [systemd crash-dump storage and processing](https://www.freedesktop.org/software/systemd/man/257/coredump.conf.html)

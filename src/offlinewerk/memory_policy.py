"""Fail-closed checks before plaintext credentials enter managed processes.

This module reads the running kernel and the effective systemd configuration;
an image-build receipt is deliberately not accepted as runtime evidence. Tests
can inject a probe, but production has no environment/configuration bypass.
"""
from __future__ import annotations

import configparser
import ctypes
import os
from pathlib import Path
import re
import resource
import stat

from .errors import OfflineError

POLICY_VERSION = 1
CONFIG_ROOTS = ("/etc/systemd", "/run/systemd", "/usr/local/lib/systemd", "/usr/lib/systemd")
FALSE = {"no", "false", "off", "0"}


def harden_process():
    """Disable process core dumps, including direct CLI launches and children."""
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    # PR_SET_DUMPABLE also prevents ordinary same-user debugger attachment.
    # This is not a boundary against the administrator or a compromised kernel.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(4, 0, 0, 0, 0) != 0:
        raise OfflineError("The process memory policy could not be applied.", "memory_policy_unqualified")


def _read(path, maximum=1024 * 1024):
    with Path(path).open("r", encoding="utf-8", errors="strict") as stream:
        text = stream.read(maximum + 1)
    if len(text) > maximum:
        raise ValueError("Memory policy input is unexpectedly large.")
    return text


def effective_configuration(name, section, *, roots=CONFIG_ROOTS):
    """Implement systemd main-file and lexicographic drop-in precedence.

    A /dev/null symlink masks a lower-priority same-named drop-in. Other
    symlinks are resolved only for reading administrator-owned configuration.
    Unknown/invalid syntax fails closed; only relevant simple scalar settings
    are interpreted by the caller.
    """
    directories = [Path(root) for root in roots]
    selected = []
    for root in directories:
        candidate = root / name
        if candidate.exists() or candidate.is_symlink():
            selected.append(candidate)
            break
    dropins = {}
    for root in reversed(directories):
        directory = root / (name + ".d")
        if directory.is_dir():
            for path in directory.glob("*.conf"):
                dropins[path.name] = path
    selected.extend(dropins[name] for name in sorted(dropins))
    settings = {}
    for path in selected:
        if path.is_symlink() and path.resolve() == Path("/dev/null"):
            continue
        parser = configparser.ConfigParser(interpolation=None, strict=False,
                                           empty_lines_in_values=False)
        parser.read_string(_read(path))
        if parser.has_section(section):
            settings.update({key: value.strip().lower() for key, value in parser.items(section)})
    return settings


class LinuxMemoryProbe:
    def snapshot(self):
        values = {"errors": []}
        for key, path in (("swaps", "/proc/swaps"), ("cmdline", "/proc/cmdline"),
                          ("power_state", "/sys/power/state"),
                          ("core_pattern", "/proc/sys/kernel/core_pattern"),
                          ("suid_dumpable", "/proc/sys/fs/suid_dumpable")):
            try:
                values[key] = _read(path).strip()
            except (OSError, UnicodeError, ValueError):
                values["errors"].append(key)
        try:
            values["resume"] = _read("/sys/power/resume").strip()
        except FileNotFoundError:
            values["resume"] = None  # Only valid when this kernel has no hibernation.
        except (OSError, UnicodeError, ValueError):
            values["errors"].append("resume")
        try:
            values["fstab"] = _read("/etc/fstab")
        except FileNotFoundError:
            values["fstab"] = ""
        except (OSError, UnicodeError, ValueError):
            values["errors"].append("fstab")
        for key, name, section in (("sleep", "sleep.conf", "Sleep"),
                                    ("coredump", "coredump.conf", "Coredump")):
            try:
                values[key] = effective_configuration(name, section)
            except (OSError, ValueError, UnicodeError, configparser.Error):
                values["errors"].append(key)
        values["core_limit"] = resource.getrlimit(resource.RLIMIT_CORE)
        values["zram"] = {}
        for line in values.get("swaps", "").splitlines()[1:]:
            name = line.split()[0] if line.split() else ""
            if not re.fullmatch(r"/dev/zram[0-9]+", name):
                continue
            entry = {"verified_block_device": False, "backing_device": None}
            try:
                device = os.stat(name, follow_symlinks=False)
                expected = _read(Path("/sys/class/block") / Path(name).name / "dev").strip()
                actual = f"{os.major(device.st_rdev)}:{os.minor(device.st_rdev)}"
                entry["verified_block_device"] = stat.S_ISBLK(device.st_mode) and actual == expected
                entry["backing_device"] = _read(Path("/sys/block") / Path(name).name / "backing_dev").strip()
            except (OSError, UnicodeError, ValueError):
                pass
            values["zram"][name] = entry
        return values


def status(*, probe=None):
    """Return a JSON-safe, credential-free explanation of the current guard."""
    try:
        value = (probe or LinuxMemoryProbe()).snapshot()
    except Exception:
        value = {"errors": ["probe"]}
    reasons = []

    def block(code, message):
        if code not in {entry["code"] for entry in reasons}:
            reasons.append({"code": code, "message": message})

    if value.get("errors"):
        block("unreadable_policy", "The running memory policy could not be fully inspected.")
    swaps = value.get("swaps", "").splitlines()
    if not swaps or swaps[0].split() != ["Filename", "Type", "Size", "Used", "Priority"]:
        block("unreadable_swap", "The kernel swap inventory is unavailable or malformed.")
    active = []
    for line in swaps[1:]:
        fields = line.split()
        if len(fields) != 5 or not all(re.fullmatch(r"-?[0-9]+", x) for x in fields[2:]):
            block("unreadable_swap", "The kernel swap inventory is unavailable or malformed.")
            continue
        name = fields[0]
        active.append(name)
        if not re.fullmatch(r"/dev/zram[0-9]+", name):
            block("persistent_swap", "Persistent swap is active. Plaintext secrets may be written to disk.")
            continue
        zram = value.get("zram", {}).get(name, {})
        if zram.get("verified_block_device") is not True or zram.get("backing_device") != "none":
            block("unverified_zram", "A zram device is unverified or has persistent writeback enabled.")
    for line in value.get("fstab", "").splitlines():
        fields = line.strip().split()
        if len(fields) >= 3 and not fields[0].startswith("#") and fields[2] == "swap":
            if len(fields) < 4:
                block("configured_persistent_swap", "A configured swap entry is malformed.")
                continue
            if not re.fullmatch(r"/dev/zram[0-9]+", fields[0]) and "noauto" not in fields[3].split(","):
                block("configured_persistent_swap", "Persistent swap is configured to start automatically.")
    resume = value.get("resume")
    if resume != "0:0" and not (resume is None and "disk" not in value.get("power_state", "disk").split()):
        block("resume_enabled", "The kernel has an enabled or unverified hibernation resume target.")
    for argument in value.get("cmdline", "").split():
        if argument.startswith("resume=") and argument not in {"resume=none", "resume="}:
            block("resume_enabled", "The boot command line configures a hibernation resume target.")
    sleep = value.get("sleep", {})
    if not all(sleep.get(name) in FALSE for name in ("allowhibernation", "allowhybridsleep", "allowsuspendthenhibernate")):
        block("hibernation_allowed", "Hibernation, hybrid sleep and suspend-then-hibernate must be disabled.")
    if tuple(value.get("core_limit", (-1, -1))) != (0, 0):
        block("core_limit", "This process does not have a zero soft and hard core-dump limit.")
    coredump = value.get("coredump", {})
    if coredump.get("storage") != "none" or coredump.get("processsizemax") != "0":
        block("coredump_processing", "System crash dump storage and processing are not disabled.")
    pattern = value.get("core_pattern", "")
    if not pattern or (pattern.startswith("|") and pattern.strip() != "|/bin/false"
                       and not re.fullmatch(r"\|/?(?:usr/)?lib/systemd/systemd-coredump(?: .*)?", pattern)):
        block("unknown_core_handler", "The kernel core-dump handler is missing or not covered by this policy.")
    if value.get("suid_dumpable") != "0":
        block("privileged_core_dump", "Privileged process core dumps are not disabled.")
    return {"schema_version": POLICY_VERSION, "qualified": not reasons,
            "scope": "current-process-and-running-host", "active_swap": active,
            "reasons": reasons, "configuration_changes_applied": False,
            "administrator_memory_access_prevented": False}


def require_private_memory(*, probe=None):
    result = status(probe=probe)
    if not result["qualified"]:
        raise OfflineError("Private memory is not protected by the required swap, hibernation and crash-dump policy. "
                           "Open the memory-policy guide before unlocking credentials.", "memory_policy_unqualified")
    return result

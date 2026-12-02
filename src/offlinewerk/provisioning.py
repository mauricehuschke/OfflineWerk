"""Explicit data-disk preparation through UDisks; no privileged web process.

Preview performs read-only queries. A short-lived server-side plan is consumed
once, and its identity is checked again before each destructive UDisks call.
"""
from __future__ import annotations

import copy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import threading
import time

from .errors import OfflineError
from .storage import register_volume

UDISKS = "org.freedesktop.UDisks2"
BLOCK = UDISKS + ".Block"
DRIVE = UDISKS + ".Drive"
FILESYSTEM = UDISKS + ".Filesystem"
PARTITION = UDISKS + ".Partition"
PARTITION_TABLE = UDISKS + ".PartitionTable"
TTL_SECONDS = 300


def _json_command(arguments):
    try:
        result = subprocess.run(arguments, check=True, capture_output=True, text=True, timeout=15)
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise OfflineError("Datenträger konnten nicht sicher ermittelt werden.", "disk_probe_failed") from exc


def scan_devices():
    """Gather topology, kernel attachment identity, system ancestry and swaps."""
    raw = _json_command(["lsblk", "--json", "--bytes", "--paths", "--output",
                         "PATH,TYPE,SIZE,MODEL,SERIAL,WWN,MAJ:MIN,PKNAME,TRAN,RM,RO,FSTYPE,UUID,MOUNTPOINTS"])
    devices = []
    def visit(items, parent=None):
        for item in items:
            row = {key: item.get(key) for key in ("path", "type", "size", "model", "serial", "wwn", "maj:min", "tran", "rm", "ro", "fstype", "uuid")}
            row["parent"] = parent or item.get("pkname")
            row["mountpoints"] = [p for p in (item.get("mountpoints") or []) if p]
            sysdir = Path("/sys/dev/block") / str(item.get("maj:min", "invalid"))
            try:
                row["holders"] = sorted(p.name for p in (sysdir / "holders").iterdir())
                diskseq = sysdir / "diskseq"
                row["diskseq"] = diskseq.read_text().strip() if diskseq.is_file() else None
            except OSError:
                row["holders"] = ["unresolved"]
                row["diskseq"] = None
            devices.append(row)
            visit(item.get("children", []), row["path"])
    visit(raw.get("blockdevices", []))
    by_number = {row["maj:min"]: row["path"] for row in devices}
    system, resolved = set(), True
    for path in ("/", "/boot", "/usr", "/var", "/home"):
        if not Path(path).exists():
            continue
        mounts = _json_command(["findmnt", "--json", "--target", path, "--output", "MAJ:MIN,TARGET"])
        rows = mounts.get("filesystems", [])
        if len(rows) != 1 or rows[0].get("maj:min") not in by_number:
            resolved = False
        else:
            system.add(by_number[rows[0]["maj:min"]])
    swaps = _json_command(["swapon", "--show", "--json", "--output", "NAME"])
    swap_devices = []
    for swap in swaps.get("swapdevices", []):
        name = swap.get("name")
        if name in {row["path"] for row in devices}:
            swap_devices.append(name)
        else:
            rows = _json_command(["findmnt", "--json", "--target", str(name), "--output", "MAJ:MIN"]).get("filesystems", [])
            if len(rows) != 1 or rows[0].get("maj:min") not in by_number:
                resolved = False
            else:
                swap_devices.append(by_number[rows[0]["maj:min"]])
    return {"devices": devices, "system_devices": sorted(system), "swaps": swap_devices, "system_resolved": resolved}


def _identifier(row):
    return str(row.get("wwn") or row.get("serial") or "").strip()


def _physical(row):
    return {key: row.get(key) for key in ("path", "size", "model", "serial", "wwn", "maj:min", "tran", "diskseq")}


def _candidate(snapshot, device):
    if not isinstance(snapshot, dict) or snapshot.get("system_resolved") is not True:
        raise OfflineError("Die Systemdatenträger sind nicht eindeutig ermittelt; Vorbereitung gesperrt.", "system_disk_unresolved")
    rows = snapshot.get("devices", [])
    matches = [row for row in rows if row.get("path") == device]
    if len(matches) != 1 or len({row.get("path") for row in rows}) != len(rows):
        raise OfflineError("Die Gerätezuordnung ist mehrdeutig.", "ambiguous_device")
    row = matches[0]
    if row.get("type") != "disk" or row.get("parent") is not None or not isinstance(device, str) or not re.fullmatch(r"/dev/[a-zA-Z0-9_-]+", device):
        raise OfflineError("Nur ein ganzer, eindeutig erkannter Datenträger kann vorbereitet werden.", "unsupported_device")
    if row.get("tran") != "usb" and row.get("rm") not in (True, 1, "1"):
        raise OfflineError("Nur externe USB-/Wechseldatenträger werden vorbereitet.", "not_external")
    ident = _identifier(row)
    if len(ident) < 4 or re.fullmatch(r"(?:0+|unknown|none)", ident, re.I) or not row.get("diskseq"):
        raise OfflineError("Eine verlässliche Geräte- und Anschlusskennung fehlt.", "ambiguous_device")
    if sum(_identifier(other) == ident for other in rows if other.get("type") == "disk") != 1:
        raise OfflineError("Mehrere Datenträger haben dieselbe Gerätekennung.", "ambiguous_device")
    if not isinstance(row.get("size"), int) or row["size"] < 1024**3 or not re.fullmatch(r"\d+:\d+", str(row.get("maj:min"))):
        raise OfflineError("Ungültige Datenträgergröße oder Gerätenummer.", "unsupported_device")
    related = {device}
    while True:
        previous = len(related)
        related.update(item["path"] for item in rows if item.get("parent") in related)
        if len(related) == previous:
            break
    if related.intersection(snapshot.get("system_devices", [])) or related.intersection(snapshot.get("swaps", [])):
        raise OfflineError("System- und aktive Auslagerungsdatenträger sind geschützt.", "system_disk")
    topology = [item for item in rows if item["path"] in related]
    for item in topology:
        if item.get("type") not in ("disk", "part") or item.get("fstype") in ("LVM2_member", "linux_raid_member", "isw_raid_member", "crypto_LUKS"):
            raise OfflineError("RAID-, LVM- und verschlüsselte Verbünde werden nicht automatisch vorbereitet.", "layered_device")
        if item.get("mountpoints") or item.get("holders") or item.get("ro") in (True, 1, "1"):
            raise OfflineError("Datenträger ist eingehängt, beschäftigt oder schreibgeschützt.", "disk_busy")
    return row, sorted(topology, key=lambda item: item["path"])


class UDisksAdapter:
    """Fixed, typed operations; authorization belongs to UDisks/polkit."""
    def __init__(self):
        try:
            from gi.repository import Gio, GLib
            self.Gio, self.GLib = Gio, GLib
            self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        except Exception as exc:
            raise OfflineError("UDisks-Anbindung fehlt; python3-gi und udisks2 prüfen.", "udisks_unavailable") from exc

    def _call(self, path, interface, method, signature, values, *, interactive=False):
        try:
            flags = self.Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION if interactive else self.Gio.DBusCallFlags.NONE
            result = self.bus.call_sync(UDISKS, path, interface, method,
                                       self.GLib.Variant(signature, values), None, flags, 180000, None)
            return result.unpack()
        except Exception as exc:
            # Never include D-Bus messages containing caller data in UI/log output.
            raise OfflineError("UDisks konnte den Vorgang nicht ausführen; Berechtigung und Belegung prüfen.", "udisks_failed") from exc

    def objects(self):
        return self._call("/org/freedesktop/UDisks2", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects", "()", ())[0]

    def inspect_disk(self, device):
        objects = self.objects()
        matches = [(path, value) for path, value in objects.items()
                   if BLOCK in value and bytes(value[BLOCK].get("Device", b"")).rstrip(b"\0").decode() == device]
        if len(matches) != 1:
            raise OfflineError("UDisks-Gerät ist nicht eindeutig.", "ambiguous_device")
        path, value = matches[0]
        block = value[BLOCK]
        drive_path = block.get("Drive")
        drive = objects.get(drive_path, {}).get(DRIVE, {})
        if block.get("HintSystem", True) or block.get("HintIgnore", True) or block.get("ReadOnly", True):
            raise OfflineError("UDisks schützt diesen Datenträger.", "system_disk")
        if not drive or (drive.get("ConnectionBus") != "usb" and not drive.get("Removable", False)):
            raise OfflineError("UDisks bestätigt keinen externen Datenträger.", "not_external")
        if block.get("MDRaid", "/") != "/" or block.get("MDRaidMember", "/") != "/" or block.get("CryptoBackingDevice", "/") != "/":
            raise OfflineError("Verbundgeräte sind geschützt.", "layered_device")
        return {"object_path": path, "drive_path": drive_path, "device_number": block.get("DeviceNumber"),
                "size": block.get("Size"), "serial": drive.get("Serial"), "wwn": drive.get("WWN"), "drive_id": drive.get("Id")}

    def _options(self, **values):
        return {key: self.GLib.Variant("b" if isinstance(value, bool) else "s", value) for key, value in values.items()}

    def prepare(self, plan, revalidate):
        binding = plan["udisks_identity"]
        def guard():
            revalidate()
            if self.inspect_disk(plan["device"]["path"]) != binding:
                raise OfflineError("UDisks-Geräteidentität hat sich geändert.", "device_changed")
        guard()
        self._call(binding["object_path"], BLOCK, "Format", "(sa{sv})", ("gpt", {}), interactive=True)
        guard()
        partition_path = self._call(binding["object_path"], PARTITION_TABLE, "CreatePartitionAndFormat", "(ttssa{sv}sa{sv})",
                                    (1048576, 0, "", "OfflineWerk", {}, "ext4",
                                     self._options(label="OfflineWerk", **{"take-ownership": True, "update-partition-type": True})), interactive=True)[0]
        guard()
        objects = self.objects()
        partition = objects.get(partition_path, {})
        if partition.get(PARTITION, {}).get("Table") != binding["object_path"] or partition.get(BLOCK, {}).get("IdType") != "ext4":
            raise OfflineError("Erstellte Partition konnte nicht sicher zugeordnet werden.", "preparation_incomplete")
        filesystem_uuid = partition.get(BLOCK, {}).get("IdUUID")
        if not filesystem_uuid:
            raise OfflineError("Die neue Partition hat keine UUID.", "preparation_incomplete")
        mount_path = self._call(partition_path, FILESYSTEM, "Mount", "(a{sv})", ({},), interactive=True)[0]
        return {"mount_path": mount_path, "filesystem_uuid": filesystem_uuid, "partition_object": partition_path}

    def unmount(self, filesystem_uuid, mount_path):
        matches = []
        for path, value in self.objects().items():
            if value.get(BLOCK, {}).get("IdUUID") == filesystem_uuid and FILESYSTEM in value:
                points = [bytes(item).rstrip(b"\0").decode() for item in value[FILESYSTEM].get("MountPoints", [])]
                if points == [str(mount_path)]:
                    matches.append(path)
        if len(matches) != 1:
            raise OfflineError("Die eingehängte Partition ist nicht eindeutig.", "device_changed")
        self._call(matches[0], FILESYSTEM, "Unmount", "(a{sv})", (self._options(force=False),), interactive=True)


class DiskProvisioner:
    def __init__(self, *, scanner=None, adapter=None, clock=None, registrar=None):
        self.scanner = scanner or scan_devices
        self._adapter = adapter
        self.clock = clock or time.monotonic
        self.registrar = registrar or register_volume
        self._plans = {}
        self._guard = threading.Lock()
        self._execution_guard = threading.Lock()
        self._running = None

    @property
    def adapter(self):
        if self._adapter is None:
            self._adapter = UDisksAdapter()
        return self._adapter

    def discover(self):
        snapshot = self.scanner()
        result = []
        for row in snapshot.get("devices", []):
            if row.get("type") != "disk":
                continue
            item = {key: row.get(key) for key in ("path", "size", "model", "serial", "wwn", "tran")}
            try:
                _, children = _candidate(snapshot, row["path"])
                item.update(eligible=True, reason=None, partitions=children[1:] if children and children[0]["path"] == row["path"] else children)
            except OfflineError as exc:
                item.update(eligible=False, reason=str(exc), code=exc.code)
            result.append(item)
        return {"devices": result, "system_resolved": snapshot.get("system_resolved", False), "preview_is_read_only": True}

    def plan(self, device):
        snapshot = self.scanner()
        row, topology = _candidate(snapshot, device)
        binding = self.adapter.inspect_disk(device)
        major, minor = map(int, row["maj:min"].split(":"))
        if binding.get("device_number") != os.makedev(major, minor) or binding.get("size") != row["size"]:
            raise OfflineError("Kernel und UDisks widersprechen sich.", "device_changed")
        token = secrets.token_hex(16)
        identity = hashlib.sha256(json.dumps(_physical(row), sort_keys=True).encode()).hexdigest()
        plan = {"plan_id": token, "device": copy.deepcopy(row), "topology": copy.deepcopy(topology),
                "udisks_identity": binding, "identity_sha256": identity, "confirmation": "ERASE " + identity[:12],
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "expires_in_seconds": TTL_SECONDS,
                "steps": ["Erase the selected disk's partition table", "Create GPT and one ext4 partition", "Mount and verify the new filesystem", "Register the OfflineWerk data layout"],
                "erases_all_data": True, "encryption": "credential-vault-separate; whole-disk-encryption-not-enabled"}
        with self._guard:
            self._plans = {key: value for key, value in self._plans.items() if value[0] > self.clock()}
            if len(self._plans) >= 16:
                raise OfflineError("Zu viele offene Vorbereitungspläne.", "busy")
            self._plans[token] = (self.clock() + TTL_SECONDS, copy.deepcopy(plan))
        return plan

    def cancel(self, plan_id):
        with self._guard:
            if self._running == plan_id:
                raise OfflineError("Vorbereitung läuft bereits; ein Löschschritt kann nicht zurückgenommen werden.", "busy")
            existed = self._plans.pop(plan_id, None) is not None
        return {"ok": True, "cancelled": existed, "destructive_operations": 0}

    def execute(self, plan_id, confirmation):
        if not self._execution_guard.acquire(blocking=False):
            raise OfflineError("Eine Datenträgervorbereitung läuft bereits.", "busy")
        try:
            return self._execute(plan_id, confirmation)
        finally:
            with self._guard:
                self._running = None
            self._execution_guard.release()

    def _execute(self, plan_id, confirmation):
        with self._guard:
            record = self._plans.get(plan_id)
            if not record or record[0] <= self.clock():
                self._plans.pop(plan_id, None)
                raise OfflineError("Vorbereitungsplan fehlt oder ist abgelaufen.", "plan_expired")
            plan = record[1]
            if not isinstance(confirmation, str) or not secrets.compare_digest(confirmation, plan["confirmation"]):
                raise OfflineError("Die gerätegebundene Löschbestätigung stimmt nicht überein.", "confirmation_required")
            # Consume before mutation. Failure never retries wiping automatically.
            del self._plans[plan_id]
            self._running = plan_id
        row, topology = _candidate(self.scanner(), plan["device"]["path"])
        if topology != plan["topology"] or _physical(row) != _physical(plan["device"]):
            raise OfflineError("Datenträger oder Partitionen haben sich seit der Vorschau geändert.", "device_changed")
        def revalidate():
            row, _ = _candidate(self.scanner(), plan["device"]["path"])
            if _physical(row) != _physical(plan["device"]):
                raise OfflineError("Datenträger wurde während der Vorbereitung gewechselt.", "device_changed")
        result = self.adapter.prepare(plan, revalidate)
        store = self.registrar(result["mount_path"], result["filesystem_uuid"])
        store.validate()
        # Tiny verified write/read check, no synthetic success receipt.
        check = store.safe_path("state/preparation-check.json")
        value = {"plan_id": plan_id, "volume_id": store.volume_id, "nonce": secrets.token_hex(16)}
        store.atomic_json(check, value)
        if json.loads(check.read_text()) != value:
            raise OfflineError("Schreib-/Leseprüfung fehlgeschlagen.", "preparation_incomplete")
        store.validate()
        return {"ok": True, "mount_path": str(store.mount_path), "filesystem_uuid": store.filesystem_uuid,
                "volume_id": store.volume_id, "write_read_verified": True, "requires_host_binding": True}


class StorageLifecycle:
    def __init__(self, storage, *, adapter=None):
        self.storage = storage
        self.adapter = adapter

    def import_tree(self, source, import_id):
        from .recovery import import_tree
        return import_tree(self.storage, source, import_id)

    def eject(self):
        store = self.storage
        with store.lock():
            store.validate()
            try:
                subprocess.run(["sync", "-f", str(store.mount_path)], check=True, capture_output=True, timeout=30)
            except (OSError, subprocess.SubprocessError) as exc:
                raise OfflineError("Daten konnten nicht vollständig geschrieben werden.", "flush_failed") from exc
        # Open lock/database/browser files would make a nonforced unmount busy.
        # Release our lock FD, then let the kernel reject any newly active users.
        store.validate()
        (self.adapter or UDisksAdapter()).unmount(store.filesystem_uuid, store.mount_path)
        return {"ok": True, "unmounted": True, "filesystem_uuid": store.filesystem_uuid}

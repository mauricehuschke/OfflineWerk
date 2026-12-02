#!/usr/bin/env python3
"""Run native distribution builds in a disposable, privileged Docker container."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import uuid

SOURCE = Path("/source")
WORK = Path("/work")
OUTPUT = Path("/output")
IMAGE_INFO = Path("/usr/local/share/offlinewerk-builder/image.json")
RUN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
TEXT_SUFFIXES = {".py", ".sh", ".ps1", ".md", ".json", ".html", ".css", ".js", ".cjs",
                 ".yaml", ".yml", ".toml", ".txt", ".desktop", ".service", ".timer",
                 ".list", ".chroot", ".in", ".svg"}


class ContainerError(Exception):
    pass


def load_builder(source):
    path = Path(source) / "scripts/build-distribution.py"
    if path.is_symlink() or not path.is_file():
        raise ContainerError("Die OfflineWerk-Quellen fehlen unter /source.")
    spec = importlib.util.spec_from_file_location("offlinewerk_distribution", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def regular_directory(path, *, create=False):
    path = Path(path)
    if not path.is_absolute() or any(p.is_symlink() for p in (path, *path.parents)):
        raise ContainerError(f"Reguläres absolutes Verzeichnis ohne Symlink erforderlich: {path}")
    if create:
        path.mkdir(parents=True, exist_ok=True)
    if not path.is_dir():
        raise ContainerError(f"Verzeichnis fehlt: {path}")
    return path


def create_run(work, output, run_id):
    if not RUN_ID.fullmatch(run_id):
        raise ContainerError("Ungültige Run-ID; höchstens 64 Buchstaben, Ziffern, Punkt, Unterstrich oder Bindestrich.")
    regular_directory(work)
    regular_directory(output)
    runs = regular_directory(Path(work) / "runs", create=True)
    work_run = runs / run_id
    output_run = Path(output) / run_id
    if work_run.exists() or work_run.is_symlink() or output_run.exists() or output_run.is_symlink():
        raise ContainerError("Diese Run-ID existiert bereits; vorhandene Builds werden nicht überschrieben.")
    work_run.mkdir(mode=0o755)
    output_run.mkdir(mode=0o755)
    return work_run, output_run


def git_metadata(source):
    prefix = ["git", "-c", "safe.directory=" + str(source), "-c", "core.fsmonitor=false",
              "-c", "core.hooksPath=/dev/null", "-C", str(source)]
    try:
        commit = subprocess.check_output([*prefix, "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
        if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", commit):
            raise ValueError("unexpected git revision")
        dirty = bool(subprocess.check_output([*prefix, "status", "--porcelain"], text=True, stderr=subprocess.DEVNULL))
        return {"git_commit": commit, "working_tree_modified": dirty}
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"git_commit": None, "working_tree_modified": None}


def copy_source(source, destination, roots):
    """Use native Linux permissions/devices; never build a chroot on NTFS/9p."""
    source = regular_directory(source)
    destination.mkdir(mode=0o755)
    normalized = []
    for name in roots:
        base = source / name
        if base.is_symlink():
            raise ContainerError(f"Symlink in Buildquellen nicht zugelassen: {name}")
        if not base.exists():
            continue
        files = sorted(base.rglob("*")) if base.is_dir() else [base]
        for path in files:
            if path.is_symlink():
                raise ContainerError(f"Symlink in Buildquellen nicht zugelassen: {path.relative_to(source)}")
            if not path.is_file() or "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
                continue
            data = path.read_bytes()
            script = data.startswith(b"#!")
            if path.suffix in TEXT_SUFFIXES or script or path.name in {"Dockerfile", ".gitattributes", ".dockerignore", ".gitignore"}:
                if b"\r\n" in data:
                    data = data.replace(b"\r\n", b"\n")
                    normalized.append(path.relative_to(source).as_posix())
            target = destination / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o755 if script else 0o644)
    metadata = {"schema_version": 1, "origin": "docker-readonly-checkout",
                **git_metadata(source), "normalized_crlf_files": normalized}
    (destination / ".offlinewerk-snapshot.json").write_text(json.dumps(metadata, indent=2) + "\n")
    return metadata


def ownership_ids(env):
    uid, gid = env.get("OFFLINEWERK_HOST_UID", ""), env.get("OFFLINEWERK_HOST_GID", "")
    if not uid and not gid:
        return None
    if not re.fullmatch(r"[0-9]{1,10}", uid) or not re.fullmatch(r"[0-9]{1,10}", gid):
        raise ContainerError("Host-UID und Host-GID müssen beide numerisch sein.")
    result = int(uid), int(gid)
    if any(value >= 2**32 - 1 for value in result):
        raise ContainerError("Host-UID/GID liegen außerhalb des gültigen Bereichs.")
    return result


def set_output_owner(directory, owner):
    if owner is None:
        return
    # Never follow links out of this run, and never change the shared /output
    # directory or an existing build's ownership.
    for path in [*directory.rglob("*"), directory]:
        if not path.is_symlink():
            os.chown(path, *owner, follow_symlinks=False)


def write_status(path, report):
    pending = path.with_suffix(".json.part")
    pending.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    os.replace(pending, path)


class Tee:
    def __init__(self, screen, file):
        self.screen, self.file = screen, file

    def write(self, text):
        self.screen.write(text)
        self.file.write(text)
        self.flush()
        return len(text)

    def flush(self):
        self.screen.flush()
        self.file.flush()


def run_logged(command):
    print("+ " + " ".join(map(str, command)), flush=True)
    interrupted = []
    with subprocess.Popen(list(map(str, command)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          stdin=subprocess.DEVNULL, text=True, errors="replace", start_new_session=True) as process:
        def stop(signum, _frame):
            interrupted.append(signum)
            try:
                os.killpg(process.pid, signum)
            except ProcessLookupError:
                pass
        previous = {sig: signal.signal(sig, stop) for sig in (signal.SIGTERM, signal.SIGINT)}
        try:
            for line in process.stdout:
                print(line, end="", flush=True)
            code = process.wait()
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
    if interrupted:
        raise ContainerError("Build wurde gestoppt; Protokoll und Arbeitsverzeichnis bleiben erhalten.")
    if code:
        raise ContainerError(f"Buildschritt mit Exitcode {code} fehlgeschlagen.")


def environment_preflight(builder, target, work_run, output_run, image_info):
    if os.geteuid() != 0:
        raise ContainerError("Der Imagebuilder benötigt den vorgesehenen privilegierten root-Container.")
    info = json.loads(image_info.read_text())
    if info.get("target") != target or info.get("architecture") != builder.TARGETS[target]["architecture"]:
        raise ContainerError("Builder-Image und Ziel stimmen nicht überein; das passende Docker-Image neu bauen.")
    machine = os.uname().machine
    expected = {"amd64": {"x86_64", "amd64"}, "arm64": {"aarch64", "arm64"}}[info["architecture"]]
    if machine not in expected:
        raise ContainerError("Native Kernel-/Zielarchitektur erforderlich; dieser Ablauf bietet keinen Cross-Build.")
    fstype = subprocess.check_output(["findmnt", "--noheadings", "--output", "FSTYPE", "--target", str(work_run)], text=True).strip()
    if fstype not in {"ext4", "ext3", "xfs", "btrfs", "zfs"}:
        raise ContainerError(f"Arbeitsverzeichnis benötigt ein natives Linux-Dateisystem im Docker-Volume; erkannt: {fstype}")
    builder.host_preflight(target, work_run / "build", output_run / "download")
    builder.tool_preflight(target)
    usage = {"work_free_bytes": shutil.disk_usage(work_run).free,
             "output_free_bytes": shutil.disk_usage(output_run).free,
             "work_filesystem": fstype, "kernel_machine": machine}
    return info, usage


def execute(action, target, run_id, *, source=SOURCE, work=WORK, output=OUTPUT, image_info=IMAGE_INFO, runtime_sources=None, update_trust=None):
    builder = load_builder(source)
    if target not in builder.TARGETS:
        raise ContainerError("Unbekanntes Buildziel.")
    if action == "plan":
        print(json.dumps({"action": "plan", "target": target, "source": str(source),
                          "work_volume": str(work), "output_directory": str(output),
                          "native_architecture": builder.TARGETS[target]["architecture"],
                          "minimum_free_gib": builder.TARGETS[target]["minimum_free_gib"],
                          "privileged_container_required": True, "image_or_hardware_test": False}, indent=2))
        return 0
    if runtime_sources is not None:
        runtime_sources = regular_directory(Path(runtime_sources))
        receipt = runtime_sources / "receipt.json"
        if receipt.is_symlink() or not receipt.is_file():
            raise ContainerError("Das optionale Runtime-Quellverzeichnis benötigt eine reguläre receipt.json.")
    if update_trust is not None:
        update_trust = Path(update_trust).absolute()
        try:
            spec = importlib.util.spec_from_file_location("docker_update_trust", source / "scripts/apply-update-trust.py")
            trust_tool = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(trust_tool)
            trust_tool.load_policy(update_trust)
        except (OSError, ValueError, TypeError) as error:
            raise ContainerError("Die Update-Vertrauensrichtlinie muss eine gültige öffentliche Policy sein.") from error
    owner = ownership_ids(os.environ)
    work_run, output_run = create_run(work, output, run_id)
    report = {"schema_version": 1, "run_id": run_id, "action": action, "target": target,
              "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "status": "checking", "work_path": str(work_run), "output_path": str(output_run),
              "builder_image_id": os.environ.get("OFFLINEWERK_BUILDER_IMAGE_ID") or None,
              "distribution_built": False, "boot_validated": False, "hardware_validated": False}
    status = output_run / "run.json"
    write_status(status, report)
    exit_code = 1
    screen_out, screen_err = sys.stdout, sys.stderr
    with (output_run / "build.log").open("w") as log:
        sys.stdout, sys.stderr = Tee(screen_out, log), Tee(screen_err, log)
        try:
            print(f"OfflineWerk / {target} / {action} / {run_id}")
            info, usage = environment_preflight(builder, target, work_run, output_run, image_info)
            report.update(builder=info, resources=usage)
            copied = work_run / "source"
            report["source"] = copy_source(source, copied, builder.SOURCE_ROOTS)
            probe = Path(__file__).with_name("probe.py")
            run_logged(["unshare", "--mount", "--propagation", "private", sys.executable, probe,
                        "--source", copied, "--work", work_run / "probe", "--target", target])
            report["container_prerequisites"] = "passed"
            write_status(status, report)
            if action == "check":
                report["status"] = "check-passed"
                print("Containerprüfung bestanden. Es wurde kein Distributionsabbild gebaut.")
            else:
                report["status"] = "building"
                write_status(status, report)
                # The actual build runs in its own private mount namespace too.
                build_command = ["unshare", "--mount", "--propagation", "private", sys.executable,
                            copied / "scripts/build-distribution.py", "--target", target,
                            "--workdir", work_run / "build", "--output", output_run / "download"]
                if runtime_sources is not None:
                    build_command += ["--runtime-sources", runtime_sources]
                if update_trust is not None:
                    build_command += ["--update-trust", update_trust]
                run_logged(build_command)
                release_path = output_run / "download/release.json"
                if not release_path.is_file() or not (output_run / "download/SHA256SUMS").is_file():
                    raise ContainerError("Build meldete Erfolg, lieferte aber kein vollständiges Downloadpaket.")
                release = json.loads(release_path.read_text())
                image_name = release.get("image", {}).get("file", "")
                if (release.get("target") != target or not image_name or Path(image_name).name != image_name
                        or not (release_path.parent / image_name).is_file()):
                    raise ContainerError("Abbild oder Zielangabe im Downloadpaket fehlt.")
                report.update(status="built", distribution_built=True,
                              image="download/" + image_name,
                              public_release_ready=release.get("public_release_ready", False))
                print(f"Distributionsabbild gebaut: {output_run / 'download' / image_name}")
            exit_code = 0
        except Exception as exc:
            report.update(status="failed", error=str(exc))
            print(f"OfflineWerk-Build fehlgeschlagen: {exc}", file=sys.stderr)
        finally:
            report["finished_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            try:
                try:
                    write_status(status, report)
                except OSError as exc:
                    exit_code = 1
                    print(f"Buildstatus konnte nicht abschließend gespeichert werden: {exc}", file=sys.stderr)
                try:
                    set_output_owner(output_run, owner)
                except OSError as exc:
                    print(f"Ausgabe vorhanden, Dateieigentümer konnten nicht angepasst werden: {exc}", file=sys.stderr)
                print(f"Protokoll: {output_run / 'build.log'}")
                print(f"Buildstatus: {status}")
            finally:
                # Even a full output disk must not leave the caller writing to
                # a closed log stream while reporting the original failure.
                sys.stdout, sys.stderr = screen_out, screen_err
    return exit_code


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "check", "plan"], default="build", nargs="?")
    parser.add_argument("--runtime-sources", type=Path, help="read-only mounted corresponding-source input directory")
    parser.add_argument("--update-trust", type=Path, help="read-only mounted public update signing policy")
    args = parser.parse_args(argv)
    run_id = os.environ.get("OFFLINEWERK_RUN_ID") or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
    try:
        return execute(args.action, os.environ.get("OFFLINEWERK_TARGET", "pc-amd64"), run_id, runtime_sources=args.runtime_sources, update_trust=args.update_trust)
    except Exception as exc:
        print(f"Docker-Build nicht gestartet: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

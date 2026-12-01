#!/usr/bin/env python3
"""Bind supplied corresponding sources to exact installed Flatpak commits.

This verifies bytes, identities and declared coverage, not the legal or
semantic adequacy of the source. Independent release review remains required.
It never executes source archives or treats a source URL as collected source.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tarfile
import urllib.request
import zipfile

HASH = re.compile(r"[a-f0-9]{64}\Z")
FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,180}\Z")
MAX_SOURCE_BYTES = 64 * 1024**3


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for data in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            value.update(data)
    return value.hexdigest()


def read_json(path):
    path = Path(path).absolute()
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16 * 1024**2:
        raise ValueError("A bounded, regular JSON receipt is required.")
    return json.loads(path.read_text(encoding="utf-8"))


def identities(runtime):
    if runtime.get("signatures_verified") is not True or not HASH.fullmatch(runtime.get("ostree_commit", "")):
        raise ValueError("Use the real verified installation receipt from the built image.")
    components = [{"ref": runtime["ref"], "ostree_commit": runtime["ostree_commit"]}, *runtime.get("runtime_components", [])]
    values = {}
    for component in components:
        ref, commit = component.get("ref", ""), component.get("ostree_commit", "")
        if not re.fullmatch(r"(?:app|runtime)/[A-Za-z0-9._-]+/(?:x86_64|aarch64)/[A-Za-z0-9._-]+", ref) or not HASH.fullmatch(commit) or ref in values:
            raise ValueError("Invalid or duplicated pinned runtime identity.")
        values[ref] = commit
    if len(values) < 2:
        raise ValueError("The complete installed Flatpak dependency set is required.")
    return values


def template(runtime, provenance):
    return {"schema_version": 1, "status": "draft", "semantic_review_required": True,
            "runtime_sources": [{"ref": ref, "ostree_commit": commit,
                                 "coverage": "corresponding-source-and-build-instructions",
                                 "source_urls": [], "archives": [], "licenses": [], "build_instructions": []}
                                for ref, commit in identities(runtime).items()],
            "bundled_libraries": [{"id": "three", "version": provenance["version"],
                                   "archive": {"file": "three-" + provenance["version"] + ".tgz", "sha256": provenance["tarball_sha256"], "bytes": None}}]}


def checked_file(directory, entry):
    if not isinstance(entry, dict) or not FILENAME.fullmatch(entry.get("file", "")) or not HASH.fullmatch(entry.get("sha256", "")):
        raise ValueError("Each source artifact needs a safe filename and exact SHA-256.")
    size = entry.get("bytes")
    if type(size) is not int or not 1 <= size <= MAX_SOURCE_BYTES:
        raise ValueError("Each source artifact needs a positive bounded byte length.")
    path = directory / entry["file"]
    if path.is_symlink() or not path.is_file() or path.stat().st_size != size or digest(path) != entry["sha256"]:
        raise ValueError("A source artifact is missing or its bytes do not match: " + entry["file"])
    return path


def archive_members(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            files = [entry for entry in archive.infolist() if not entry.is_dir() and entry.file_size > 0]
    else:
        try:
            with tarfile.open(path, "r:*") as archive:
                names, files = [], []
                for entry in archive:
                    names.append(entry.name)
                    if entry.isfile() and entry.size:
                        files.append(entry.name)
                    if len(names) > 2000000:
                        raise ValueError("The source archive member count is excessive.")
        except tarfile.TarError as error:
            raise ValueError("A supplied source archive is not a readable tar/ZIP archive.") from error
    if not files or any(PurePosixPath(name).is_absolute() or ".." in PurePosixPath(name).parts or "\\" in name for name in names):
        raise ValueError("The source archive is empty or contains unsafe paths.")
    return names


def verify(receipt, directory, runtime, provenance):
    directory = Path(directory).absolute()
    if directory != directory.resolve() or not directory.is_dir():
        raise ValueError("Source bundle directory must be a regular, non-symlink path.")
    if receipt.get("schema_version") != 1 or receipt.get("status") != "ready-for-review" or receipt.get("semantic_review_required") is not True:
        raise ValueError("A completed ready-for-review source declaration is required; templates cannot pass.")
    expected, seen, artifacts = identities(runtime), set(), {}
    results = []
    entries = receipt.get("runtime_sources")
    if not isinstance(entries, list):
        raise ValueError("The runtime source declaration must be a list.")
    for entry in entries:
        ref = entry.get("ref")
        if ref not in expected or ref in seen or entry.get("ostree_commit") != expected[ref] or entry.get("coverage") != "corresponding-source-and-build-instructions":
            raise ValueError("A supplied source declaration does not match the exact installed runtime.")
        seen.add(ref)
        urls = entry.get("source_urls", [])
        if not urls or any(not isinstance(url, str) or not url.startswith("https://") or len(url) > 2048 or "@" in url.split("/", 3)[2] for url in urls):
            raise ValueError("Record upstream HTTPS source origins without embedded credentials.")
        collected = []
        for role in ("archives", "licenses", "build_instructions"):
            values = entry.get(role)
            if not isinstance(values, list) or not values:
                raise ValueError("Every exact runtime needs source archives, license notices and build instructions.")
            for value in values:
                path = checked_file(directory, value)
                if role == "archives":
                    archive_members(path)
                elif path.stat().st_size > 16 * 1024**2:
                    raise ValueError("License/build-instruction text is unexpectedly large.")
                else:
                    path.read_text(encoding="utf-8")
                if value["file"] in artifacts and artifacts[value["file"]] != value:
                    raise ValueError("Conflicting source artifact identities.")
                artifacts[value["file"]] = value
                collected.append({**value, "role": role})
        results.append({"id": ref, "ostree_commit": expected[ref], "status": "complete", "coverage": entry["coverage"],
                        "semantic_review_required": True, "artifacts": collected, "source_urls": urls})
    if seen != set(expected):
        raise ValueError("Sources for one or more exact installed runtime commits are missing.")
    libraries = receipt.get("bundled_libraries")
    if not isinstance(libraries, list) or len(libraries) != 1:
        raise ValueError("The pinned bundled Three.js source archive is required.")
    library = libraries[0]
    archive = library.get("archive", {})
    if library.get("id") != "three" or library.get("version") != provenance.get("version") or archive.get("sha256") != provenance.get("tarball_sha256"):
        raise ValueError("Three.js source does not match the packaged provenance pin.")
    path = checked_file(directory, archive)
    names = archive_members(path)
    if "package/src/Three.js" not in names or "package/LICENSE" not in names:
        raise ValueError("The pinned Three.js archive lacks source files or its license.")
    with tarfile.open(path, "r:*") as tar:
        for filename, pin in provenance["files"].items():
            member = tar.getmember("package/" + pin["upstream_path"])
            if not member.isfile() or member.size != pin["bytes"]:
                raise ValueError("Three.js source archive does not contain the deployed byte lengths.")
            source = tar.extractfile(member)
            if source is None or hashlib.sha256(source.read()).hexdigest() != pin["sha256"]:
                raise ValueError("Three.js source archive does not contain the deployed files.")
    artifacts[archive["file"]] = archive
    results.append({"id": "three", "version": library["version"], "status": "complete", "archive": archive,
                    "semantic_review_required": True})
    return {"schema_version": 1, "status": "complete", "verification": "exact-identities-and-artifact-bytes",
            "semantic_review_required": True, "third_party": results, "files": [artifacts[name] for name in sorted(artifacts)]}


def fetch_three(provenance, output):
    output = Path(output).absolute()
    if output.exists() or output.is_symlink() or output.parent != output.parent.resolve():
        raise ValueError("Use a new regular output path for the pinned Three.js source.")
    url = provenance.get("upstream_tarball", "")
    expected = "https://registry.npmjs.org/three/-/three-" + provenance["version"] + ".tgz"
    if url != expected or not HASH.fullmatch(provenance.get("tarball_sha256", "")):
        raise ValueError("Unsupported Three.js source origin or hash.")
    temporary = output.with_name(output.name + ".part")
    if temporary.exists():
        raise ValueError("A previous source download needs inspection; the partial file was preserved.")
    output.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with urllib.request.urlopen(url, timeout=30) as response, temporary.open("xb") as stream:
        if response.url != expected:
            raise ValueError("Unexpected source-download redirect.")
        while data := response.read(1024 * 1024):
            total += len(data)
            if total > 128 * 1024**2:
                raise ValueError("Pinned Three.js source download exceeds its size bound.")
            stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if digest(temporary) != provenance["tarball_sha256"]:
        raise ValueError("Downloaded source hash does not match the tracked provenance pin.")
    os.replace(temporary, output)
    return {"file": output.name, "sha256": digest(output), "bytes": output.stat().st_size}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("template", "verify"):
        command = commands.add_parser(action)
        command.add_argument("--runtime-receipt", type=Path, required=True)
        command.add_argument("--three-provenance", type=Path, required=True)
        if action == "template":
            command.add_argument("--output", type=Path, required=True)
        else:
            command.add_argument("--receipt", type=Path, required=True)
            command.add_argument("--source-dir", type=Path, required=True)
    fetch = commands.add_parser("fetch-three")
    fetch.add_argument("--three-provenance", type=Path, required=True)
    fetch.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        provenance = read_json(args.three_provenance)
        if args.action == "fetch-three":
            result = fetch_three(provenance, args.output)
        elif args.action == "template":
            result = template(read_json(args.runtime_receipt), provenance)
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
        else:
            result = verify(read_json(args.receipt), args.source_dir, read_json(args.runtime_receipt), provenance)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError, tarfile.TarError, zipfile.BadZipFile) as error:
        print("OfflineWerk runtime sources: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

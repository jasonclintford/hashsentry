from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterator, List, Set, Tuple


@dataclass(frozen=True)
class FileRecord:
    sha256: str
    size: int
    mtime: float

    def as_dict(self) -> Dict[str, object]:
        return {
            "sha256": self.sha256,
            "size": self.size,
            "mtime": self.mtime,
        }


def utc_now_iso() -> str:
    return datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def walk_files(root: Path, exclude_paths: Set[Path] | None = None) -> Iterator[Tuple[str, Path]]:
    root = root.resolve()
    excluded = {path.resolve() for path in (exclude_paths or set())}
    for current_root, dirs, files in os.walk(root):
        dirs.sort()
        files.sort()
        current_path = Path(current_root)
        for name in files:
            absolute = current_path / name
            if absolute.resolve() in excluded:
                continue
            if absolute.is_file() and not absolute.is_symlink():
                rel = absolute.relative_to(root).as_posix()
                yield rel, absolute


def capture_folder_state(root: Path, exclude_paths: Set[Path] | None = None) -> Dict[str, Dict[str, object]]:
    files: Dict[str, Dict[str, object]] = {}
    for rel, absolute in walk_files(root, exclude_paths=exclude_paths):
        stat = absolute.stat()
        record = FileRecord(
            sha256=sha256_file(absolute),
            size=stat.st_size,
            mtime=stat.st_mtime,
        )
        files[rel] = record.as_dict()
    return files


def build_snapshot(root: Path, exclude_paths: Set[Path] | None = None) -> Dict[str, object]:
    root = root.resolve()
    return {
        "schema_version": 1,
        "generated_at": utc_now_iso(),
        "root": str(root),
        "files": capture_folder_state(root, exclude_paths=exclude_paths),
    }


def save_snapshot(snapshot: Dict[str, object], output_path: Path, pretty: bool = True) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(snapshot, handle, indent=2 if pretty else None, sort_keys=True)
        handle.write("\n")


def load_snapshot(snapshot_path: Path) -> Dict[str, object]:
    with snapshot_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if "files" not in data or not isinstance(data["files"], dict):
        raise ValueError(f"Invalid snapshot format: {snapshot_path}")
    return data


def compare_files(
    baseline_files: Dict[str, Dict[str, object]],
    current_files: Dict[str, Dict[str, object]],
) -> Dict[str, List[Dict[str, object]]]:
    baseline_paths = set(baseline_files)
    current_paths = set(current_files)

    added_paths = sorted(current_paths - baseline_paths)
    removed_paths = sorted(baseline_paths - current_paths)
    shared_paths = sorted(baseline_paths & current_paths)

    added = [{"path": path, **current_files[path]} for path in added_paths]
    removed = [{"path": path, **baseline_files[path]} for path in removed_paths]

    modified: List[Dict[str, object]] = []
    for path in shared_paths:
        old = baseline_files[path]
        new = current_files[path]
        if old.get("sha256") != new.get("sha256"):
            modified.append({"path": path, "before": old, "after": new})

    return {"added": added, "removed": removed, "modified": modified}


def build_ioc_report(diff: Dict[str, List[Dict[str, object]]]) -> Dict[str, object]:
    entries: List[Dict[str, object]] = []

    for added in diff["added"]:
        entries.append(
            {
                "status": "added",
                "path": added["path"],
                "size": added.get("size"),
                "mtime": added.get("mtime"),
                "sha256": added.get("sha256"),
            }
        )

    for removed in diff["removed"]:
        entries.append(
            {
                "status": "removed",
                "path": removed["path"],
                "size": removed.get("size"),
                "mtime": removed.get("mtime"),
                "sha256": removed.get("sha256"),
            }
        )

    for modified in diff["modified"]:
        after = modified["after"]
        entries.append(
            {
                "status": "modified",
                "path": modified["path"],
                "size": after.get("size"),
                "mtime": after.get("mtime"),
                "sha256": after.get("sha256"),
            }
        )

    return {
        "generated_at": utc_now_iso(),
        "total_entries": len(entries),
        "entries": entries,
    }


def build_scan_result(
    folder: Path,
    baseline_snapshot: Dict[str, object],
    exclude_paths: Set[Path] | None = None,
) -> Dict[str, object]:
    current_snapshot = build_snapshot(folder, exclude_paths=exclude_paths)
    baseline_files = baseline_snapshot.get("files", {})
    current_files = current_snapshot.get("files", {})
    diff = compare_files(baseline_files, current_files)

    summary = {
        "added": len(diff["added"]),
        "removed": len(diff["removed"]),
        "modified": len(diff["modified"]),
    }

    return {
        "generated_at": utc_now_iso(),
        "folder": str(folder.resolve()),
        "baseline_generated_at": baseline_snapshot.get("generated_at"),
        "summary": summary,
        "changes": diff,
    }

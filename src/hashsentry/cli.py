from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import build_ioc_report, build_scan_result, build_snapshot, load_snapshot, save_snapshot


def _validate_folder(path_text: str) -> Path:
    folder = Path(path_text).expanduser().resolve()
    if not folder.exists():
        raise argparse.ArgumentTypeError(f"Folder not found: {path_text}")
    if not folder.is_dir():
        raise argparse.ArgumentTypeError(f"Not a folder: {path_text}")
    return folder


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hashsentry",
        description="Create and compare SHA-256 file baseline snapshots.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    baseline_cmd = subparsers.add_parser("baseline", help="Create a baseline snapshot JSON.")
    baseline_cmd.add_argument("folder", type=_validate_folder, help="Folder to hash.")
    baseline_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("hashsentry-baseline.json"),
        help="Output file path for baseline JSON.",
    )
    baseline_cmd.add_argument(
        "--compact",
        action="store_true",
        help="Write compact JSON output instead of pretty-printed JSON.",
    )

    scan_cmd = subparsers.add_parser("scan", help="Compare folder contents with a baseline snapshot.")
    scan_cmd.add_argument("folder", type=_validate_folder, help="Folder to scan.")
    scan_cmd.add_argument(
        "-b",
        "--baseline",
        type=Path,
        required=True,
        help="Path to baseline JSON snapshot.",
    )
    scan_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Optional path to save full scan result JSON.",
    )
    scan_cmd.add_argument(
        "--ioc-report",
        type=Path,
        default=None,
        help="Optional path to save an IOC-style report JSON.",
    )
    scan_cmd.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress per-file listings and print summary only.",
    )
    return parser


def _print_scan_summary(scan_result: dict, quiet: bool) -> None:
    summary = scan_result["summary"]
    print("Scan summary")
    print(f"  Added:    {summary['added']}")
    print(f"  Removed:  {summary['removed']}")
    print(f"  Modified: {summary['modified']}")

    if quiet:
        return

    changes = scan_result["changes"]
    if changes["added"]:
        print("\nAdded files")
        for item in changes["added"]:
            print(f"  + {item['path']}")
    if changes["removed"]:
        print("\nRemoved files")
        for item in changes["removed"]:
            print(f"  - {item['path']}")
    if changes["modified"]:
        print("\nModified files")
        for item in changes["modified"]:
            print(f"  * {item['path']}")


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)

    if args.command == "baseline":
        snapshot = build_snapshot(args.folder)
        save_snapshot(snapshot, args.output, pretty=not args.compact)
        print(f"Baseline saved to {args.output}")
        return 0

    if args.command == "scan":
        if not args.baseline.exists():
            print(f"Baseline file not found: {args.baseline}", file=sys.stderr)
            return 2

        try:
            baseline_snapshot = load_snapshot(args.baseline)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2

        excluded_paths = set()
        folder_root = args.folder.resolve()
        for candidate in (args.baseline, args.output, args.ioc_report):
            if candidate is None:
                continue
            candidate_path = candidate.expanduser().resolve()
            if candidate_path == folder_root or candidate_path.is_relative_to(folder_root):
                excluded_paths.add(candidate_path)

        scan_result = build_scan_result(args.folder, baseline_snapshot, exclude_paths=excluded_paths)
        _print_scan_summary(scan_result, quiet=args.quiet)

        if args.output is not None:
            _write_json(args.output, scan_result)
            print(f"\nFull scan JSON saved to {args.output}")

        if args.ioc_report is not None:
            ioc = build_ioc_report(scan_result["changes"])
            _write_json(args.ioc_report, ioc)
            print(f"IOC-style report saved to {args.ioc_report}")

        has_changes = any(scan_result["summary"].values())
        return 1 if has_changes else 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

# HashSentry

HashSentry is a lightweight Python CLI for filesystem integrity checks.

It can:
- Compute SHA-256 hashes for all regular files in a folder.
- Save a baseline snapshot as JSON.
- Re-scan later and report added, removed, and modified files.
- Optionally export an IOC-style JSON report with paths, sizes, and timestamps.

## Install (local editable mode)

```bash
cd hashsentry
python -m pip install -e .
```

## Usage

Create a baseline snapshot:

```bash
hashsentry baseline /path/to/target -o baseline.json
```

Scan against an existing baseline:

```bash
hashsentry scan /path/to/target -b baseline.json
```

During `scan`, HashSentry automatically excludes the baseline file and any report output files if they are inside the scanned folder.

Save scan output and IOC report:

```bash
hashsentry scan /path/to/target -b baseline.json \
  -o scan-result.json \
  --ioc-report ioc-report.json
```

Exit codes:
- `0`: scan completed and no changes detected.
- `1`: scan completed and changes were detected.
- `2`: usage/input error.

## Snapshot Format

Baseline JSON includes:
- `schema_version`
- `generated_at`
- `root`
- `files` keyed by relative path, each with `sha256`, `size`, and `mtime` (epoch seconds).

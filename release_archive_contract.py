"""Check a release archive for one root-level executable, without extracting it."""
import argparse
import json
import stat
import sys
import tarfile
import zipfile
from pathlib import Path, PurePosixPath


def entries(path):
    if path.name.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as archive:
            for item in archive.infolist():
                mode = item.external_attr >> 16
                yield item.filename, not item.is_dir() and stat.S_IFMT(mode) in (
                    0, stat.S_IFREG
                ), mode, item.file_size
    elif path.name.lower().endswith((".tar.gz", ".tgz")):
        with tarfile.open(path, "r|gz") as archive:
            for item in archive:
                yield item.name, item.isfile(), item.mode, item.size
    else:
        raise ValueError("expected .zip, .tar.gz, or .tgz")


def check(path, name, require_unix_exec=False):
    if name in ("", ".", "..") or any(c in name for c in "/\\"):
        raise ValueError("expected a single filename, not a path")
    matches, root, total = [], [], 0
    for index, (raw, regular, mode, size) in enumerate(entries(path), 1):
        total += size
        if index > 100_000 or total > 2 * 1024**3:
            raise ValueError("archive inventory exceeds scan limits")
        shown = raw
        while shown.startswith("./"):
            shown = shown[2:]
        if shown == name:
            root.append((regular, mode, size))
        elif PurePosixPath(shown).name == name:
            matches.append(raw)
    reason = None
    if len(root) != 1:
        reason = "missing-root-entry" if not root else "ambiguous-root-entry"
    elif not root[0][0] or root[0][2] <= 0:
        reason = "not-a-nonempty-regular-file"
    elif require_unix_exec and not root[0][1] & 0o111:
        reason = "unix-execute-bit-missing"
    return {"ok": reason is None, "expected": name, "root_entries": len(root),
            "nested_candidates": matches[:20], "reason": reason}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("filename")
    parser.add_argument("--require-unix-exec", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = check(args.archive, args.filename, args.require_unix_exec)
    except (OSError, ValueError, EOFError, tarfile.TarError, zipfile.BadZipFile) as error:
        print(f"cannot check archive: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

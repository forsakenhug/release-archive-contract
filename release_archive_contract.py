"""Check a release archive for a required file, without extracting it."""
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


def check(path, name, require_unix_exec=False, exact_path=False):
    if exact_path:
        if "\\" in name or ":" in name or any(ord(c) < 32 for c in name) or any(
            part in ("", ".", "..") for part in name.split("/")
        ):
            raise ValueError("expected a canonical relative archive path")
    elif name in ("", ".", "..") or any(c in name for c in "/\\"):
        raise ValueError("expected a single filename, not a path")
    basename = PurePosixPath(name).name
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
        elif len(matches) < 20 and PurePosixPath(shown).name == basename:
            matches.append(raw)
    reason = None
    if len(root) != 1:
        scope = "exact" if exact_path else "root"
        reason = f"missing-{scope}-entry" if not root else f"ambiguous-{scope}-entry"
    elif not root[0][0] or root[0][2] <= 0:
        reason = "not-a-nonempty-regular-file"
    elif require_unix_exec and not root[0][1] & 0o111:
        reason = "unix-execute-bit-missing"
    if exact_path:
        return {"ok": reason is None, "expected": name, "exact_entries": len(root),
                "same_name_elsewhere": matches, "reason": reason}
    return {"ok": reason is None, "expected": name, "root_entries": len(root),
            "nested_candidates": matches, "reason": reason}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("filename")
    parser.add_argument("--require-unix-exec", action="store_true")
    parser.add_argument("--exact-path", action="store_true", help="check a relative path instead of a root filename")
    args = parser.parse_args(argv)
    try:
        result = check(args.archive, args.filename, args.require_unix_exec, args.exact_path)
    except (OSError, ValueError, EOFError, tarfile.TarError, zipfile.BadZipFile) as error:
        print(f"cannot check archive: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

# Release Archive Contract

Check that the binary your installer expects is a regular, nonempty file at
the root of a release archive. A build can ship successfully while its ZIP
still carries the build directory and breaks automated installation.

```sh
python release_archive_contract.py app-windows-x64.zip app.exe
python release_archive_contract.py app-linux-x64.tar.gz app --require-unix-exec
```

Run this against the final artifacts, after packing and before publishing.
The tool supports ZIP and gzip-compressed tar, and returns JSON with the
observed root count and up to 20 matching nested paths. Exit status: 0 for a
match, 1 for an unmet contract, and 2 when the archive cannot be checked.
Matching is case-sensitive. A regular file, not a directory or a symbolic
link, must occupy the expected root path. The Unix option checks mode bits.

The tool reads metadata only. It does not extract or run files, validate
executable format or certify the archive for safe extraction.


## Check a path inside an archive

Use `--exact-path` for a file that belongs in a specific subdirectory:

```sh
python release_archive_contract.py rootfs.tar.gz usr/share/zoneinfo/Asia/Tokyo --exact-path
```

The path is relative to the archive root, uses forward slashes, and is
case-sensitive. A match under an extra directory does not pass. JSON includes
the count of exact entries and up to 20 same-name entries elsewhere. This
still requires a nonempty regular file; symlink targets are not followed. Run
once per expected file. The root-only contract is unchanged without the flag.

## Verified example

- [BoneDry v0.2.0 Windows ZIP](https://github.com/wrong-nebula/bonedry/releases/download/v0.2.0/bonedry-windows-x86_64.zip): fails a root contract for `bonedry.exe`; the match is nested under `target/x86_64-pc-windows-msvc/release/`.
- [BoneDry v0.2.0 Linux x64 tarball](https://github.com/wrong-nebula/bonedry/releases/download/v0.2.0/bonedry-linux-x86_64.tar.gz): passes for top-level `bonedry` with Unix execute bits.

Both downloaded artifacts were matched to GitHub's asset digests before
inspection. No installer interaction was tested. See [BoneDry #20](https://github.com/wrong-nebula/bonedry/issues/20).

## Development

Python 3, standard library only. Run `python -m unittest -v`.

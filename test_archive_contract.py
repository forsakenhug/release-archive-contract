import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile


class ContractTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def check(self, archive, name, *flags):
        return subprocess.run([sys.executable, str(Path(__file__).with_name("release_archive_contract.py")),
                               str(archive), name, *flags], capture_output=True, text=True)

    def make_zip(self, names):
        path = self.folder / "out.zip"
        with zipfile.ZipFile(path, "w") as archive:
            for name in names:
                archive.writestr(name, b"example")
        return path

    def make_tar(self, mode=0o755, link=False, name="./tool"):
        path = self.folder / "out.tar.gz"
        with tarfile.open(path, "w:gz") as archive:
            entry = tarfile.TarInfo(name)
            entry.mode = mode
            if link:
                entry.type = tarfile.SYMTYPE
                entry.linkname = "other"
                archive.addfile(entry)
            else:
                entry.size = 1
                archive.addfile(entry, io.BytesIO(b"x"))
        return path

    def test_root_zip(self):
        self.assertEqual(self.check(self.make_zip(["tool.exe", "README.md"]), "tool.exe").returncode, 0)

    def test_nested_zip(self):
        result = self.check(self.make_zip(["target/release/tool.exe"]), "tool.exe")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["nested_candidates"], ["target/release/tool.exe"])

    def test_ambiguous_root(self):
        result = self.check(self.make_zip(["tool", "./tool"]), "tool")
        self.assertEqual(json.loads(result.stdout)["reason"], "ambiguous-root-entry")

    def test_tar_root_exec(self):
        self.assertEqual(self.check(self.make_tar(), "tool", "--require-unix-exec").returncode, 0)

    def test_tar_missing_exec(self):
        result = self.check(self.make_tar(0o644), "tool", "--require-unix-exec")
        self.assertEqual(json.loads(result.stdout)["reason"], "unix-execute-bit-missing")

    def test_tar_link_is_not_binary(self):
        result = self.check(self.make_tar(link=True), "tool")
        self.assertEqual(json.loads(result.stdout)["reason"], "not-a-nonempty-regular-file")

    def test_invalid_archive_is_not_a_layout_failure(self):
        path = self.folder / "broken.zip"
        path.write_bytes(b"not a zip")
        self.assertEqual(self.check(path, "tool").returncode, 2)



    def test_exact_path_requires_full_location(self):
        required = "usr/share/zoneinfo/Asia/Tokyo"
        wrong = self.make_zip(["usr/share/zoneinfo/Etc/UTC", "debug/" + required])
        result = self.check(wrong, required, "--exact-path")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["same_name_elsewhere"], ["debug/" + required])
        correct = self.make_zip(["./" + required, "usr/share/zoneinfo/Etc/UTC"])
        result = self.check(correct, required, "--exact-path")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["exact_entries"], 1)

    def test_exact_tar_requires_regular_file_at_path(self):
        path = "usr/share/zoneinfo/Asia/Tokyo"
        self.assertEqual(self.check(self.make_tar(name="./" + path), path, "--exact-path").returncode, 0)
        result = self.check(self.make_tar(link=True, name=path), path, "--exact-path")
        self.assertEqual(json.loads(result.stdout)["reason"], "not-a-nonempty-regular-file")

    def test_exact_path_rejects_duplicates_and_noncanonical_requests(self):
        required = "share/Asia/Tokyo"
        result = self.check(self.make_zip([required, "./" + required]), required, "--exact-path")
        self.assertEqual(json.loads(result.stdout)["reason"], "ambiguous-exact-entry")
        for name in ("/" + required, "share//Tokyo", "share/../Tokyo", "share/./Tokyo", "C:/Tokyo"):
            self.assertEqual(self.check(self.make_zip([required]), name, "--exact-path").returncode, 2)
        self.assertEqual(self.check(self.make_zip([required]), required).returncode, 2)


if __name__ == "__main__":
    unittest.main()

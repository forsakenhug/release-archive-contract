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

    def make_tar(self, mode=0o755, link=False):
        path = self.folder / "out.tar.gz"
        with tarfile.open(path, "w:gz") as archive:
            entry = tarfile.TarInfo("./tool")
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


if __name__ == "__main__":
    unittest.main()

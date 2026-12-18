"""Exercise staging decisions with inert fixtures, not a replacement for JavaHLSmoke."""
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(platform.system() == "Linux" and platform.machine() == "x86_64",
                     "Linux x86_64 staging only")
class LinuxStageTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        tools = self.root / "releng/javahl"
        tools.mkdir(parents=True)
        self.stage = tools / "stage-linux.sh"
        shutil.copyfile(Path(__file__).with_name(self.stage.name), self.stage)
        self.host = self.root / "bundles/svnapi.javahl/lib"
        self.native = self.root / "bundles/svnapi.javahl.linux.x86_64/native"
        for folder in (self.host.parent, self.native.parent):
            (folder / "META-INF").mkdir(parents=True)
            (folder / "META-INF/MANIFEST.MF").write_text("Bundle-Version: 1.15.0.qualifier\n")
        vendor = self.host.parent / "vendor"
        vendor.mkdir()
        (vendor / "adapter-javahl-1.9.4.jar").write_bytes(b"adapter")
        (self.root / "api").write_bytes(b"api")
        (self.root / "notes").write_text("1.15.0 " + "a" * 128)
        header = bytes.fromhex("7f454c4602010100000000000000000003003e00")
        self.client = self.root / "libsvn_client-1.so.0"
        self.client.write_bytes(header)
        (self.root / "jni").write_bytes(header)
        (tools / "smoke-linux.sh").write_text("""set -eu
touch checked
[[ $1 == 1.15.0 && $(cat "$2") == api && -f "$3" && -d "$4" ]]
if [[ -f change ]]; then printf x >> "$3"; fi
""")
        patch = self.root / "patchelf"
        patch.write_text("""#!/usr/bin/env bash
case $1 in
    --print-soname) basename "$2" ;;
    --print-needed) echo libsvn_client-1.so.0 ;;
    --force-rpath) printf x >> "$4" ;;
    --print-rpath) echo '$ORIGIN' ;;
    *) exit 2 ;;
esac
""")
        patch.chmod(0o700)

    def invoke(self, *options):
        return subprocess.run(
            ["bash", self.stage, *options, "api", ".", "jni", "notes", "notes", "notes"],
            cwd=self.root, capture_output=True, text=True,
            env={**os.environ, "PATH": str(self.root) + os.pathsep + os.environ["PATH"]})

    def assert_rejected(self, smoke=False, options=("--run-smoke",)):
        self.assertNotEqual(0, self.invoke(*options).returncode)
        self.assertEqual(smoke, (self.root / "checked").exists())
        self.assertFalse(self.native.exists() or self.host.exists())
        self.assertEqual([], list((self.root / "bundles").glob(".stage-linux.*")))

    def test_legacy_arguments_do_not_execute_code(self):
        self.assert_rejected(options=())

    def test_missing_provenance_digest(self):
        (self.root / "notes").write_text("1.15.0")
        self.assert_rejected()

    def test_incompatible_optional_module(self):
        (self.root / "libsvn_extra-1.so.0").write_bytes(b"not an ELF")
        self.assert_rejected()

    def test_missing_dependency(self):
        self.client.rename(self.root / "libsvn_wc-1.so.0")
        self.assert_rejected()

    def test_smoke_failure(self):
        (self.root / "api").write_bytes(b"old")
        self.assert_rejected(smoke=True)

    def test_changed_input(self):
        (self.root / "change").touch()
        self.assert_rejected(smoke=True)

    def test_hashes_before_and_after_rpath_and_no_overwrite(self):
        result = self.invoke("--run-smoke")
        self.assertEqual(0, result.returncode, result.stderr)
        raw = (self.native / "INPUT-SHA256SUMS").read_text()
        self.assertIn(hashlib.sha256(self.client.read_bytes()).hexdigest() +
                      "  native/" + self.client.name, raw)
        files = [*self.host.iterdir(), *self.native.iterdir()]
        hashes = {hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.parent.name +
                  "/" + p.name for p in files if p.name != "SHA256SUMS"}
        self.assertNotEqual(0, self.invoke("--run-smoke").returncode)
        self.assertEqual(sorted(hashes), sorted((self.native / "SHA256SUMS").read_text().splitlines()))


if __name__ == "__main__":
    unittest.main()

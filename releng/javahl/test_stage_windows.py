"""Use #57's non-executable PE test fixtures. No candidate DLL is loaded."""
import os
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from stage_native import NOTICES
from stage_windows import ARCH, JNI, stage
from test_preflight_native import dll, imports


class StageWindowsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.host = self.root / "bundles/svnapi.javahl"
        (self.host / "vendor").mkdir(parents=True)
        (self.host / "vendor/adapter-javahl-1.9.4.jar").write_bytes(b"fixture")
        self.api = self.root / "api.jar"
        with ZipFile(self.api, "w") as jar:
            jar.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\r\n"
                         "Bundle-SymbolicName: org.apache.subversion.javahl\r\n"
                         "Bundle-Version: 1.15.0\r\n\r\n")
            for cls in ("SVNClient", "NativeResources"):
                jar.writestr(f"org/apache/subversion/javahl/{cls}.class", b"test")
        self.out = self.root / f"bundles/svnapi.javahl.win32.{ARCH}/native"
        self.out.parent.mkdir()
        self.source = self.root / "inputs"
        self.source.mkdir()
        for name in NOTICES:
            (self.source / name).write_text("TEST ONLY", encoding="ascii")
        (self.source / JNI).write_bytes(imports("libsvn_client-1.dll"))
        self.client = self.source / "libsvn_client-1.dll"
        self.client.write_bytes(imports("LiBaPr-1.DLL", "Kernel32.dll"))
        (self.source / "libapr-1.dll").write_bytes(dll())

    def rejected(self):
        with self.assertRaises(ValueError):
            stage(self.root, self.api, self.source)
        self.assertFalse(self.out.exists())
        self.assertFalse((self.host / "lib").exists())

    def test_matching(self):
        stage(self.root, self.api, self.source)
        for path in self.source.iterdir():
            self.assertEqual((self.out / path.name).read_bytes(), path.read_bytes())
        lines = (self.out / "SHA256SUMS").read_text().splitlines()
        names = [line.split("  ", 1)[1] for line in lines]
        self.assertEqual(["lib/adapter-javahl.jar", "lib/svn-javahl.jar",
                          *["native/" + name for name in sorted((*NOTICES, JNI,
                                                               "libsvn_client-1.dll",
                                                               "libapr-1.dll"))]], names)

    def test_external_runtime_imports(self):
        self.client.write_bytes(imports("ODBC32.dll", "VCRUNTIME140.dll"))
        (self.source / "libapr-1.dll").write_bytes(imports("WLDAP32.dll", "MSVCP140.dll"))
        stage(self.root, self.api, self.source)

    def test_wrong_arch(self):
        self.client.write_bytes(dll(0xAA64))
        self.rejected()

    def test_missing_dependency(self):
        (self.source / "libapr-1.dll").unlink()
        self.rejected()

    def test_delay_load(self):
        self.client.write_bytes(imports("Kernel32.dll", "libapr-1.dll"))
        self.rejected()

    def test_notice_missing(self):
        (self.source / "NOTICE").unlink()
        self.rejected()

    def test_system_and_reserved_names(self):
        for item in ("Kernel32.DLL", "ODBC32.dll", "WLDAP32.dll", "VCRUNTIME140.dll",
                     "api-ms-win-core-test.dll", "nul.dll", "aux.1.dll",
                     "user:stream.dll", "LPT1.dll", "unexpected.exe"):
            with self.subTest(item=item):
                file = self.source / item
                if item.lower() in {"nul.dll", "aux.1.dll", "user:stream.dll", "lpt1.dll"}:
                    # Avoid opening a device or alternate stream on Windows.
                    if os.name == "nt":
                        continue
                file.write_bytes(dll())
                self.rejected()
                file.unlink()


if __name__ == "__main__":
    unittest.main()

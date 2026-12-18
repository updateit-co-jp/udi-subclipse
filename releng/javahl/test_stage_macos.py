"""Use synthetic headers from #37. No native library is loaded or distributed."""
import tempfile
import unittest
import zipfile
from pathlib import Path

from preflight_native import MAC_CPU
from stage_macos import ARCHES, JNI, NOTICES, stage
from test_preflight_native import dylib


class StageMacTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.host = self.root / "bundles/svnapi.javahl"
        (self.host / "vendor").mkdir(parents=True)
        (self.host / "vendor/adapter-javahl-1.9.4.jar").write_bytes(b"adapter test")
        self.api = self.root / "api.jar"
        self.write_api("1.15.0")
        self.inputs = []
        self.outputs = []
        for arch in ARCHES:
            source = self.root / arch
            dest = self.root / f"bundles/svnapi.javahl.macosx.{arch}/native"
            source.mkdir()
            dest.parent.mkdir()
            cpu = MAC_CPU[f"macosx-{arch}"]
            for name in NOTICES:
                (source / name).write_text(f"{arch} TEST ONLY: {name}", encoding="ascii")
            client = "libsvn_client-1.0.dylib"
            (source / client).write_bytes(dylib(cpu, [(0xD, "@rpath/" + client)]))
            (source / JNI).write_bytes(dylib(cpu, [(0xD, "@rpath/" + JNI),
                                                   (0xC, "@loader_path/" + client)]))
            self.inputs.append(source)
            self.outputs.append(dest)

    def write_api(self, version):
        with zipfile.ZipFile(self.api, "w") as jar:
            jar.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\r\n"
                         "Bundle-SymbolicName: org.apache.subversion.javahl\r\n"
                         f"Bundle-Version: {version}\r\n\r\n")
            for cls in ("SVNClient", "NativeResources"):
                jar.writestr(f"org/apache/subversion/javahl/{cls}.class", b"test")

    def rejected(self):
        with self.assertRaises((ValueError, OSError)):
            stage(self.root, self.api, *self.inputs)
        for dest in [*self.outputs, self.host / "lib"]:
            self.assertFalse(dest.exists(), dest)

    def test_matching(self):
        stage(self.root, self.api, *self.inputs)
        for source, dest in zip(self.inputs, self.outputs):
            for name in (*NOTICES, JNI, "libsvn_client-1.0.dylib"):
                self.assertEqual((source / name).read_bytes(), (dest / name).read_bytes())
            self.assertEqual(7, len((dest / "SHA256SUMS").read_text().splitlines()))
        with self.assertRaisesRegex(ValueError, "existing staging area"):
            stage(self.root, self.api, *self.inputs)

    def test_bad_version(self):
        self.write_api("1.14.5")
        self.rejected()

    def test_wrong_cpu(self):
        self.inputs.reverse()
        self.rejected()

    def test_mixed_cpu(self):
        (self.inputs[1] / JNI).write_bytes((self.inputs[0] / JNI).read_bytes())
        self.rejected()

    def test_missing_sibling(self):
        (self.inputs[1] / "libsvn_client-1.0.dylib").unlink()
        self.rejected()

    def test_missing_notice(self):
        (self.inputs[1] / "NOTICE").unlink()
        self.rejected()

    def test_unexpected_file(self):
        (self.inputs[0] / "unused.so").write_bytes(b"unexpected")
        self.rejected()

    def test_empty_license(self):
        (self.inputs[0] / "LICENSE").write_bytes(b"")
        self.rejected()

    def test_unexpected_link(self):
        (self.inputs[0] / "unused.dylib").symlink_to(self.inputs[0] / JNI)
        self.rejected()


if __name__ == "__main__":
    unittest.main()

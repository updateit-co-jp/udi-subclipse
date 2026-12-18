import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from prepare_macos_release import API, NOTICES, api_contents, prepare, read_candidate


class OfficialMacOSLayoutTests(unittest.TestCase):
    def input(self, root, year=2025, java=b"class"):
        (root / "lib").mkdir(parents=True)
        (root / "native").mkdir()
        with ZipFile(root / API, "w") as jar:
            jar.writestr(ZipInfo("A.class", (year, 1, 1, 0, 0, 0)), java)
        jni = "native/libsvnjavahl-1.dylib"
        (root / jni).write_bytes(b"test native, not executable")
        for name in NOTICES:
            (root / name).write_text(name)
        (root / "SHA256SUMS").write_text("".join(
            f"{hashlib.sha256((root / name).read_bytes()).hexdigest()}  {name}\n"
            for name in (API, jni)
        ))
        return root

    def test_official_layout_and_api_container_timestamp(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            arm = self.input(root / "arm")
            intel = self.input(root / "intel", year=2026)
            self.assertNotEqual((arm / API).read_bytes(), (intel / API).read_bytes())
            self.assertEqual(api_contents(arm / API), api_contents(intel / API))

            def check_stage(repo, api, aarch64, x86):
                self.assertEqual(repo, root)
                self.assertEqual(api, arm / API)
                for src in (aarch64, x86):
                    self.assertEqual({p.name for p in src.iterdir()}, {*NOTICES, "libsvnjavahl-1.dylib"})

            with patch("prepare_macos_release.stage", side_effect=check_stage) as stage:
                prepare(root, arm, intel)
                stage.assert_called_once()

    def test_mismatched_native_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.input(Path(directory))
            (root / "native/libsvnjavahl-1.dylib").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                read_candidate(root)

    def test_rejects_different_api_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            arm = self.input(root / "arm")
            intel = self.input(root / "intel", java=b"other class")
            with patch("prepare_macos_release.stage") as stage:
                with self.assertRaisesRegex(ValueError, "contents differ"):
                    prepare(root, arm, intel)
                stage.assert_not_called()


if __name__ == "__main__":
    unittest.main()

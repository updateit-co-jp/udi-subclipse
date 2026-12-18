"""Use empty files and a mock process. No JVM or native code is run."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import smoke_platform as smoke
from test_preflight_native import dll, dylib


class SmokeLauncherTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.api = self.root / "JavaHL API.jar"
        self.api.touch()
        self.libs = self.root / "native libraries"
        self.libs.mkdir()
        (self.root / "bin").mkdir()
        self.environment = patch.dict(os.environ, JAVA_HOME=str(self.root),
                                      SystemRoot=str(self.root), JAVA_TOOL_OPTIONS="ignored",
                                      DYLD_INSERT_LIBRARIES="ignored")
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def check_launch(self, target, platform, binary, jni):
        (self.root / "bin" / binary).touch()
        with patch.object(smoke.sys, "platform", platform), patch.object(smoke.subprocess, "run") as run:
            smoke.launch(target, "1.15.0", self.api, self.libs)
            run.assert_called_once()
            cmd = run.call_args.args[0]
            self.assertIn(f"-Dsubversion.native.library={self.libs / jni}", cmd)
            self.assertIn(str(self.api), cmd)
            self.assertEqual(target, cmd[-1])
            options = run.call_args.kwargs
            self.assertTrue(options["check"])
            self.assertFalse(options["cwd"].exists())
            self.assertEqual(str(options["cwd"]), options["env"]["HOME"])
            self.assertNotIn("JAVA_TOOL_OPTIONS", options["env"])
            self.assertNotIn("DYLD_INSERT_LIBRARIES", options["env"])

    def test_windows(self):
        for name in ("libsvnjavahl-1.dll", "libsvn_client-1.dll"):
            (self.libs / name).write_bytes(dll())
        self.check_launch("win32-x86_64", "win32", "java.exe", "libsvnjavahl-1.dll")

    def test_mac(self):
        for name in ("libsvnjavahl-1.jnilib", "libsvn_client-1.0.dylib"):
            (self.libs / name).write_bytes(dylib(0x0100000C, [(0xD, "@loader_path/" + name)]))
        self.check_launch("macosx-aarch64", "darwin", "java", "libsvnjavahl-1.jnilib")
        (self.libs / "libsvnjavahl-1.dylib").touch()
        with self.assertRaisesRegex(ValueError, "exactly one"):
            smoke.jni_for("macosx-aarch64", self.libs)

    def test_reject_before_launch(self):
        with patch.object(smoke.subprocess, "run") as run:
            with patch.object(smoke.sys, "platform", "linux"), self.assertRaisesRegex(
                    ValueError, "operating system"):
                smoke.launch("win32-x86_64", "1.15.0", self.api, self.libs)
            (self.root / "bin" / "java.exe").touch()
            with patch.object(smoke.sys, "platform", "win32"), self.assertRaisesRegex(
                    ValueError, "missing"):
                smoke.launch("win32-x86_64", "1.15.0", self.api, self.libs)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()

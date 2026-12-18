import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import prepare_windows_release as prepare


def write_zip(entries):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for n, data in entries.items():
            z.writestr(n, data)
    return out.getvalue()

def archive(**kwargs):
    data = {prepare.API: b"api", "native/libsvnjavahl-1.dll": b"jni",
            "LICENSE": b"license", "NOTICE": b"notice", "PROVENANCE.md": b"origin"}
    data["SHA256SUMS"] = "".join(
        f"{prepare.digest(v)}  {k}\n" for k, v in data.items() if "/" in k).encode()
    data.update(kwargs)
    return write_zip(data)

class PrepareTest(unittest.TestCase):
    def test_archive(self):
        self.assertEqual(prepare.unpack(archive())[prepare.API], b"api")

    def test_bad_checksums(self):
        for entries in ({prepare.API: b"different"}, {"native/extra.dll": b"extra"},
                        {"SHA256SUMS": b"broken\n"}):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                prepare.unpack(archive(**entries))

    def test_bad_layout(self):
        for path in ("lib/../svn-javahl.jar", "native/notes.txt", "native/LIBSVNJAVAHL-1.dll"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                prepare.unpack(archive(**{path: b"new file"}))

    def test_release_refuses_unapproved_pin_before_staging(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            conf = root / "releng/javahl"
            conf.mkdir(parents=True)
            pin = prepare.MISSING_OSGI_ZIP
            (conf / "javahl-release.properties").write_text(
                f"repo=updateit-co-jp/udi-javahl\ntag=v1.15.0\nsha256.windows-x86_64={pin}\n")
            (conf / "windows-distribution.properties").write_text(
                f"approved.sha256={pin}\napproval.record=https://github.com/updateit-co-jp/udi-subclipse/issues/2#issuecomment-1\n")
            # Even coding an approval cannot enable a rebuilt candidate on the release path.
            with self.assertRaisesRegex(ValueError, "no approval"):
                prepare.prepare(root, root / "not-read.zip", "release")

    def test_patch_preserves_non_manifest_entries_and_rejects_other_jars(self):
        data = b'class-file-bytes'
        old = write_zip({prepare.MANIFEST: b"Manifest-Version: 1.0\r\n\r\n",
                         "org/apache/subversion/javahl/SVNClient.class": data})
        with self.assertRaises(ValueError):
            prepare.candidate_api(old)
        with patch.object(prepare, "MISSING_OSGI_JAR", prepare.digest(old)):
            modified = prepare.candidate_api(old)
            self.assertEqual(modified, prepare.candidate_api(old))
        with zipfile.ZipFile(io.BytesIO(modified)) as z:
            self.assertIn(b"Bundle-Version: 1.15.0", z.read(prepare.MANIFEST))
            self.assertEqual(z.read("org/apache/subversion/javahl/SVNClient.class"), data)

if __name__ == "__main__":
    unittest.main()

"""Exercise the Linux About checker without native binaries or an Eclipse install."""
from hashlib import sha256
from io import BytesIO
from lzma import compress
from pathlib import Path
import unittest
from zipfile import ZipFile

from verify_linux_notices import FEATURE, FRAGMENT, NOTICES, verify


def jar(entries):
    result = BytesIO()
    with ZipFile(result, "w") as output:
        for path, data in entries.items():
            output.writestr(path, data)
    return result.getvalue()


class NoticeTest(unittest.TestCase):
    def setUp(self):
        self.docs = {"native/" + k: k.encode() for k in NOTICES if k != "SHA256SUMS"}
        self.docs["native/SHA256SUMS"] = b"".join(
            sha256(data).hexdigest().encode() + b"  " + path.encode() + b"\n"
            for path, data in self.docs.items())
        self.docs["about.html"] = "".join(f'<a href="{path}">info</a>' for path in self.docs)
        self.docs["META-INF/MANIFEST.MF"] = b"Eclipse-BundleShape: dir\r\n"
        self.feature = f'<feature><plugin id="{FRAGMENT}" version="1" fragment="true"/></feature>'
        self.meta = (f'<repository><units><unit id="{FRAGMENT}" version="1"><touchpointData>'
                     '<instructions><instruction key="zipped">true</instruction></instructions>'
                     '</touchpointData></unit></units></repository>').encode()
        self.xz = compress(self.meta)

    def check(self):
        verify(BytesIO(jar({
            "content.jar": jar({"content.xml": self.meta}),
            "content.xml.xz": self.xz,
            f"features/{FEATURE}_1.jar": jar({"feature.xml": self.feature}),
            f"plugins/{FRAGMENT}_1.jar": jar(self.docs),
        })))

    def test_expanded(self):
        self.check()
        self.feature = self.feature.replace('fragment="true"', 'fragment="true" unpack="true"')
        self.check()

    def test_bad_install_shape(self):
        for field, value in (
                ("meta", self.meta.replace(b"true", b"false")),
                ("xz", compress(self.meta.replace(b"true", b"false"))),
                ("feature", self.feature.replace('fragment="true"', 'fragment="true" unpack="false"')),
                ("feature", self.feature.replace('version="1"', 'version="2"'))):
            with self.subTest(field=field):
                original = getattr(self, field)
                setattr(self, field, value)
                with self.assertRaises(SystemExit):
                    self.check()
                setattr(self, field, original)
        self.docs["META-INF/MANIFEST.MF"] = b"Eclipse-BundleShape: jar\n"
        with self.assertRaises(SystemExit):
            self.check()

    def test_missing_content_and_link(self):
        for name in NOTICES:
            path = "native/" + name
            with self.subTest(path=path):
                original = self.docs.pop(path)
                with self.assertRaises(SystemExit):
                    self.check()
                self.docs[path] = original
                about = self.docs["about.html"]
                self.docs["about.html"] = about.replace(path, "missing")
                with self.assertRaises(SystemExit):
                    self.check()
                self.docs["about.html"] = about

    def test_links_must_be_unique_anchors(self):
        original = self.docs["about.html"]
        anchor = '<a href="native/LICENSE">info</a>'
        for replacement in (
                f"<!-- {anchor} -->",
                '<span data-href="native/LICENSE">info</span>',
                anchor * 2):
            with self.subTest(replacement=replacement):
                self.docs["about.html"] = original.replace(anchor, replacement)
                with self.assertRaises(SystemExit):
                    self.check()

    def test_links_with_single_quotes(self):
        self.docs["about.html"] = self.docs["about.html"].replace('"', "'")
        self.check()

    def test_checked_in_about(self):
        root = Path(__file__).resolve().parents[2]
        self.docs["about.html"] = (root / "bundles/svnapi.javahl.linux.x86_64/about.html").read_bytes()
        self.check()

    def test_invalid_digests(self):
        for name in NOTICES:
            path = "native/" + name
            with self.subTest(path=path):
                original = self.docs[path]
                self.docs[path] = original + b"changed" if name != "SHA256SUMS" else original * 2
                with self.assertRaises(SystemExit):
                    self.check()
                self.docs[path] = original


if __name__ == "__main__":
    unittest.main()

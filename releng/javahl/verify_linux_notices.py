"""Verify offline access to the notices in the Linux JavaHL candidate."""
from argparse import ArgumentParser
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
from lzma import decompress
from xml.etree import ElementTree
from zipfile import ZipFile


FEATURE = "jp.updateit.subclipse.javahl.linux"
FRAGMENT = FEATURE + ".x86_64"
NOTICES = ("LICENSE", "NOTICE", "PROVENANCE.md", "INPUT-SHA256SUMS", "SHA256SUMS")


class AboutLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = next((value for key, value in attrs if key == "href"), None)
            if href is not None:
                self.hrefs.append(href)


def read(archive, path):
    if archive.namelist().count(path) != 1:
        raise SystemExit(f"Expected one copy of {path}")
    data = archive.read(path)
    if not data.strip():
        raise SystemExit(f"Empty entry: {path}")
    return data


def member(site, folder, identifier):
    matches = [path for path in site.namelist()
               if path.startswith(f"{folder}/{identifier}_") and path.endswith(".jar")]
    if len(matches) != 1:
        raise SystemExit(f"Expected one {identifier} JAR in {folder}")
    return ZipFile(BytesIO(site.read(matches[0])))


def check_metadata(xml, version):
    metadata = ElementTree.fromstring(xml)
    units = metadata.findall(f"units/unit[@id='{FRAGMENT}'][@version='{version}']")
    if len(units) != 1:
        raise SystemExit(f"Expected one installable unit for {FRAGMENT} {version}")
    zipped = units[0].findall("touchpointData/instructions/instruction[@key='zipped']")
    if len(zipped) != 1 or (zipped[0].text or "").strip() != "true":
        raise SystemExit("p2 must install the native fragment as a directory")


def verify(site_path):
    with ZipFile(site_path) as site, member(site, "features", FEATURE) as feature, \
            member(site, "plugins", FRAGMENT) as plugin:
        # A directory bundle can link directly to native/ next to about.html.
        metadata = ElementTree.fromstring(read(feature, "feature.xml"))
        entries = metadata.findall(f"plugin[@id='{FRAGMENT}']")
        # Tycho omits the default unpack="true" in a generated feature.xml.
        if (len(entries) != 1 or entries[0].get("fragment") != "true"
                or entries[0].get("unpack", "true") != "true"):
            raise SystemExit(f"Feature must unpack {FRAGMENT}")
        version = entries[0].get("version")
        if not version or f"plugins/{FRAGMENT}_{version}.jar" not in site.namelist():
            raise SystemExit("Native fragment and feature versions differ")
        with ZipFile(BytesIO(read(site, "content.jar"))) as content:
            check_metadata(read(content, "content.xml"), version)
        if "content.xml.xz" in site.namelist():
            check_metadata(decompress(read(site, "content.xml.xz")), version)
        manifest = read(plugin, "META-INF/MANIFEST.MF").splitlines()
        if b"Eclipse-BundleShape: dir" not in manifest:
            raise SystemExit("Expected a directory bundle for native About links")
        about = AboutLinks()
        about.feed(read(plugin, "about.html").decode("utf-8"))
        about.close()
        sums = read(plugin, "native/SHA256SUMS").splitlines()
        for name in NOTICES:
            path = "native/" + name
            data = read(plugin, path)
            if about.hrefs.count(path) != 1:
                raise SystemExit(f"Expected exactly one About link to {path}")
            if name != "SHA256SUMS":
                suffix = b"  " + path.encode()
                rows = [row for row in sums if row.endswith(suffix)]
                if rows != [sha256(data).hexdigest().encode() + suffix]:
                    raise SystemExit(f"Missing, duplicate or stale SHA-256 for {path}")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("site", help="Linux x86_64 JavaHL p2 ZIP")
    args = parser.parse_args()
    verify(args.site)
    print(f"{FRAGMENT}: {len(NOTICES)} offline About links verified")

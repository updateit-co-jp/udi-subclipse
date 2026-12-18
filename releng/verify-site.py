"""Check what p2 will actually ship, not just the build's JDK version."""
import argparse
import re
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile


BUNDLES = {
    "org.tigris.subversion.clientadapter",
    "org.tigris.subversion.subclipse.core",
    "org.tigris.subversion.subclipse.ui",
    "org.tigris.subversion.subclipse.graph",
    "org.tigris.subversion.subclipse.mylyn",
    "com.collabnet.subversion.merge",
}
FEATURES = {
    "org.tigris.subversion.subclipse",
    "org.tigris.subversion.subclipse.graph.feature",
    "org.tigris.subversion.subclipse.mylyn.feature",
}


def check_offline_epl(jar, name):
    # Installation Details extracts about.html and its about_files/ directory.
    epl = "about_files/epl-v10.html"
    original = Path(__file__).resolve().parents[1] / "features/feature.subclipse/licenses/epl-v10.html"
    if (f'href="{epl}"'.encode() not in jar.read("about.html")
            or jar.namelist().count(epl) != 1 or jar.read(epl) != original.read_bytes()):
        raise SystemExit(f"{name}: missing or inconsistent offline EPL notice")


def check_bundle(jar, name):
    check_lucide_notices(jar, name)
    # Tycho 5 translates the PDE execution environment to an OSGi capability.
    manifest = jar.read("META-INF/MANIFEST.MF").decode().replace("\r\n ", "")
    if 'osgi.ee;filter:="(&(osgi.ee=JavaSE)(version=21))"' not in manifest:
        raise SystemExit(f"{name}: missing JavaSE-21")
    if name.startswith("plugins/org.tigris.subversion.subclipse.ui_"):
        check_context_help(jar)
    # Nested third-party JARs are not compiled by this build.
    classes = [path for path in jar.namelist() if path.endswith(".class")]
    if not classes:
        raise SystemExit(f"{name}: missing classes")
    for path in classes:
        with jar.open(path) as stream:
            if stream.read(8) != bytes.fromhex("CA FE BA BE 00 00 00 41"):
                raise SystemExit(f"{name}: {path} is not Java 21 (major 65, no preview)")
    print(f"{name}: {len(classes)} Java 21 classes")
    check_offline_epl(jar, name)
    for line in manifest.splitlines():
        if line.startswith("Bundle-SymbolicName:"):
            return line.split(":", 1)[1].partition(";")[0].strip()
    raise SystemExit(f"{name}: missing Bundle-SymbolicName")


def check_context_help(jar):
    # The shipped interface contains the fully qualified Help IDs as String constants.
    ids = jar.read("org/tigris/subversion/subclipse/ui/IHelpContextIds.class")
    expected = {s.decode("ascii") for s in re.findall(
        rb"org\.tigris\.subversion\.subclipse\.ui\.([a-z0-9_]+_context)", ids)}
    if not expected:
        raise SystemExit("No context IDs in IHelpContextIds")
    for prefix in ("", "nl/ja/"):
        path = prefix + "help_contexts.xml"
        contexts = ElementTree.fromstring(jar.read(path))
        guide = ElementTree.fromstring(jar.read(prefix + "help/svn.html"))
        headings = {"help/svn.html#" + h.attrib["id"]: h.text for h in guide.iter("h2")}
        found = set()
        for context in contexts.findall("context"):
            key = context.attrib["id"]
            if key in found or not context.findtext("description", "").strip():
                raise SystemExit(f"{path}: duplicate or empty context {key}")
            found.add(key)
            topics = context.findall("topic")
            if not topics:
                raise SystemExit(f"{path}: missing topic for {key}")
            for topic in topics:
                href = topic.attrib["href"]
                if href not in headings or headings[href] != topic.attrib["label"]:
                    raise SystemExit(f"{path}: unresolved or mislabeled topic {href}")
        if expected - found:
            raise SystemExit(f"{path}: missing context IDs: {sorted(expected - found)}")


def check_feature(jar, name):
    feature = ElementTree.fromstring(jar.read("feature.xml"))
    platform = feature.find("requires/import[@feature='org.eclipse.platform']")
    if (platform is None or platform.get("version") != "4.36.0"
            or platform.get("match") != "greaterOrEqual"):
        raise SystemExit(f"{name}: missing Eclipse Platform 4.36 requirement")
    return feature.get("id")


def check_distribution_notices(jar, name):
    # These texts describe the installed product, not the history of the fork.
    obsolete = (b"this product includes svnkit", b"svnkit: svnkit", b"ganymed ssh-2:")
    for path in ("about.html", "about.properties", "feature.properties", "license.html"):
        if path in jar.namelist():
            text = b" ".join(jar.read(path).lower().split())
            if any(claim in text for claim in obsolete):
                raise SystemExit(f"{name}: obsolete distribution notice in {path}")
    for path in ("licenses/SVNKit.txt", "licenses/Ganymed.txt"):
        if path in jar.namelist():
            raise SystemExit(f"{name}: historical license still included: {path}")


def verify():
    base = Path(__file__).resolve().parent
    site, = (base / "update-site/target").glob("*.zip")
    with ZipFile(site) as archive:
        for folder, expected, check in (("plugins", BUNDLES, check_bundle),
                                        ("features", FEATURES, check_feature)):
            found = set()
            for entry in archive.infolist():
                if not (entry.filename.startswith(folder + "/") and entry.filename.endswith(".jar")):
                    continue
                with ZipFile(BytesIO(archive.read(entry))) as jar:
                    identifier = check(jar, entry.filename)
                    check_distribution_notices(jar, entry.filename)
                if identifier not in expected or identifier in found:
                    raise SystemExit(f"{entry.filename}: unexpected or duplicate {identifier!r}")
                found.add(identifier)
            if found != expected:
                raise SystemExit(f"{site}: missing {folder}: {sorted(expected - found)}")


def check_javahl_site():
    site, = (Path(__file__).resolve().parent / "javahl-site/target").glob("*.zip")
    bundles = {
        "jp.updateit.subclipse.javahl": ("lib/svn-javahl.jar", "lib/adapter-javahl.jar"),
        "jp.updateit.subclipse.javahl.linux.x86_64": (
            "native/libsvnjavahl-1.so", "native/LICENSE", "native/NOTICE",
            "native/PROVENANCE.md", "native/SHA256SUMS",
        ),
    }
    with ZipFile(site) as archive:
        for bundle, required in bundles.items():
            name, = (name for name in archive.namelist()
                     if name.startswith(f"plugins/{bundle}_") and name.endswith(".jar"))
            with ZipFile(BytesIO(archive.read(name))) as jar:
                if bundle == "jp.updateit.subclipse.javahl":
                    check_offline_epl(jar, name)
                for path in required:
                    if not jar.getinfo(path).file_size:
                        raise SystemExit(f"{name}: empty {path}")
                if bundle.endswith(".linux.x86_64") and not any(
                    re.fullmatch(r"native/libsvn_client-1\.so\.[0-9]", entry.filename)
                    and entry.file_size for entry in jar.infolist()
                ):
                    raise SystemExit(f"{name}: missing libsvn_client")
            print(f"{name}: JavaHL content verified")


def check_lucide_notices(jar, name):
    if name.startswith("plugins/org.tigris.subversion.subclipse.ui_"):
        icons = "icons/full/lucide/"
    elif name.startswith(("plugins/org.tigris.subversion.subclipse.graph_",
                          "plugins/com.collabnet.subversion.merge_")):
        icons = "icons/lucide/"
    else:
        return
    about = jar.read("about.html")
    for notice in ("ATTRIBUTION.txt", "LICENSE.lucide", "LICENSE.feather"):
        source = icons + notice
        local = "about_files/lucide/" + notice
        if (jar.namelist().count(source) != 1 or jar.namelist().count(local) != 1
                or f'href="{local}"'.encode() not in about
                or not jar.read(source).strip() or jar.read(local) != jar.read(source)):
            raise SystemExit(f"{name}: missing or inconsistent Lucide notice: {notice}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--javahl", action="store_true", help="also verify the Linux JavaHL site")
    args = parser.parse_args()
    verify()
    if args.javahl:
        check_javahl_site()

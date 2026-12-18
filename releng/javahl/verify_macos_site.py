"""Check both architecture filters and final bytes of the macOS JavaHL p2 site."""
from io import BytesIO
import hashlib
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from stage_macos import ARCHES, JNI, NOTICES, VERSION, check_api

HOST = "jp.updateit.subclipse.javahl"
FEATURE = HOST + ".macosx"


def require(value, message):
    if not value:
        raise ValueError(message)


def one(items, label):
    matches = list(items)
    require(len(matches) == 1, f"expected exactly one {label}, got {len(matches)}")
    return matches[0]


def plugin(site, bundle):
    name = one((n for n in site.namelist()
                if n.startswith(f"plugins/{bundle}_{VERSION}.") and n.endswith(".jar")), bundle)
    return ZipFile(BytesIO(site.read(name)))


def payload(jar, folder):
    entries = [n for n in jar.namelist() if n.startswith(folder + "/") and not n.endswith("/")]
    require(len(set(entries)) == len(entries), f"duplicate {folder} entries")
    return {n: jar.read(n) for n in entries}


def verify(root, archive):
    # Compare to the staged files, not just hashes written inside the same archive.
    from preflight_native import verify as preflight
    lib = root / "bundles/svnapi.javahl/lib"
    check_api(lib / "svn-javahl.jar")
    with ZipFile(archive) as site, plugin(site, HOST) as host:
        jars = payload(host, "lib")
        expected = {"lib/" + n: (lib / n).read_bytes() for n in ("svn-javahl.jar", "adapter-javahl.jar")}
        require(jars == expected, "JavaHL host jars differ from staging")
        prefix = "org/tigris/subversion/clientadapter/javahl/"
        for name in ("BundledJavaHL", "MacLibraryPaths"):
            require(host.read(prefix + name + ".class")[:8] == bytes.fromhex("cafebabe00000041"),
                    f"{name} is not a Java 21 class")
        with ZipFile(BytesIO(site.read("content.jar"))) as content:
            units = ElementTree.fromstring(content.read("content.xml")).findall("units/unit")

        def unit(name):
            return one((u for u in units if u.get("id") == name), name)

        group = unit(FEATURE + ".feature.group")
        expected_group = "(&(osgi.os=macosx)(osgi.ws=cocoa)(|(osgi.arch=aarch64)(osgi.arch=x86_64)))"
        require(group.findtext("filter", "").strip() == expected_group, "unexpected macOS group filter")
        unit(HOST)
        require(group.find(f"requires/required[@name='{HOST}']") is not None,
                "missing JavaHL host requirement")
        arch_ids = {FEATURE + "." + arch for arch in ARCHES}
        native_ids = {u.get("id") for u in units if u.get("id", "").startswith(HOST + ".")
                      and ".feature." not in u.get("id", "")}
        require(native_ids == arch_ids, f"unexpected fragments: {native_ids}")
        for arch in ARCHES:
            name = FEATURE + "." + arch
            dependency = one(group.findall(f"requires/required[@name='{name}']"), name + " requirement")
            selector = f"(&(osgi.arch={arch})(osgi.os=macosx)(osgi.ws=cocoa))"
            for node in (unit(name), dependency):
                require(node.findtext("filter", "").strip() == selector, f"unexpected filter: {name}")
            with plugin(site, name) as fragment:
                manifest = fragment.read("META-INF/MANIFEST.MF").decode().replace("\r\n ", "")
                require("Eclipse-BundleShape: dir" in manifest and f"Fragment-Host: {HOST};" in manifest,
                        f"wrong host or shape: {name}")
                files = payload(fragment, "native")
            native = root / f"bundles/svnapi.javahl.macosx.{arch}/native"
            preflight("macosx-" + arch, native)
            stages = {"native/" + p.name: p.read_bytes() for p in native.iterdir()}
            require(files == stages, f"{arch} fragment differs from staging")
            hashes = files.pop("native/SHA256SUMS").decode("ascii").splitlines()
            require(all(files.get("native/" + n) for n in (*NOTICES, JNI)), "missing notices or JNI")
            expected_hashes = [hashlib.sha256(data).hexdigest() + "  " + path
                               for path, data in sorted({**jars, **files}.items())]
            require(hashes == expected_hashes, f"incorrect {arch} checksums")
            print(f"PASS: {name}: p2 selectors, host, {len(files)} native payload files and checksums")


if __name__ == "__main__":
    base = Path(__file__).resolve().parents[2]
    site = one((base / "releng/javahl-macos-site/target").glob("*.zip"), "macOS site")
    verify(base, site)

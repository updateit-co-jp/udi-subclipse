"""Check selectors and staged contents of platform-specific JavaHL p2 sites."""
from io import BytesIO
import hashlib
from lzma import decompress
from xml.etree import ElementTree
from zipfile import ZipFile

from stage_native import NOTICES, VERSION, check_api

HOST = "jp.updateit.subclipse.javahl"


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


def verify_about(fragment, unit, name):
    # About links to a sibling directory, not the extractable about_files/ of a JAR.
    zipped = one(unit.findall("touchpointData/instructions/instruction[@key='zipped']"),
                 name + " unpack instruction")
    require((zipped.text or "").strip() == "true", f"p2 must unpack {name}")
    require(fragment.namelist().count("about.html") == 1, f"missing or duplicate About: {name}")
    about = ElementTree.fromstring(fragment.read("about.html"))
    links = [anchor.get("href") for anchor in about.iter("a")]
    for notice in (*NOTICES, "SHA256SUMS"):
        path = "native/" + notice
        require(links.count(path) == 1, f"expected one About link to {path}: {name}")
        require(fragment.read(path).strip(), f"empty {path}: {name}")


def verify_site(root, archive, *, platform, ws, arches, group_filter, jni, check, extra=()):
    feature = HOST + "." + platform
    # Compare to the staged files, not just hashes written inside the same archive.
    lib = root / "bundles/svnapi.javahl/lib"
    check_api(lib / "svn-javahl.jar")
    with ZipFile(archive) as site, plugin(site, HOST) as host:
        host_files = host.namelist()
        require(not any(n.startswith("com/sun/jna/") or "/jna-" in n for n in host_files),
                "unexpected JNA classes or libraries in the host")
        jars = payload(host, "lib")
        expected = {"lib/" + n: (lib / n).read_bytes() for n in ("svn-javahl.jar", "adapter-javahl.jar")}
        require(jars == expected, "JavaHL host jars differ from staging")
        prefix = "org/tigris/subversion/clientadapter/javahl/"
        for name in ("BundledJavaHL", "MacLibraryPaths", "WindowsNativeLibraries"):
            require(host.read(prefix + name + ".class")[:8] == bytes.fromhex("cafebabe00000041"),
                    f"{name} is not a Java 21 class")
        with ZipFile(BytesIO(site.read("content.jar"))) as content:
            xml = content.read("content.xml")
        if "content.xml.xz" in site.namelist():
            require(decompress(site.read("content.xml.xz")) == xml, "p2 metadata differs in content.xml.xz")
        units = ElementTree.fromstring(xml).findall("units/unit")

        def unit(name):
            return one((u for u in units if u.get("id") == name), name)

        group = unit(feature + ".feature.group")
        require(group.findtext("filter", "").strip() == group_filter, f"unexpected {platform} group filter")
        jna = one(unit(HOST).findall("requires/required[@name='com.sun.jna']"), "JNA host dependency")
        require(jna.get("optional") == "true" and jna.get("range") == "[5.17.0,6.0.0)",
                "JNA must remain optional for other platforms")
        for bundle in extra:
            requirement = one(group.findall(f"requires/required[@name='{bundle}']"), bundle)
            require(requirement.get("optional") != "true" and requirement.get("range") == jna.get("range"),
                    f"missing or incompatible platform dependency: {bundle}")
            require(not any(p.startswith("plugins/" + bundle + "_") for p in site.namelist()),
                    f"unexpected redistribution: {bundle}")
        unit(HOST)
        require(group.find(f"requires/required[@name='{HOST}']") is not None,
                "missing JavaHL host requirement")
        arch_ids = {feature + "." + arch for arch in arches}
        native_ids = {u.get("id") for u in units if u.get("id", "").startswith(HOST + ".")
                      and ".feature." not in u.get("id", "")}
        require(native_ids == arch_ids, f"unexpected fragments: {native_ids}")
        for arch in arches:
            name = feature + "." + arch
            dependency = one(group.findall(f"requires/required[@name='{name}']"), name + " requirement")
            selector = f"(&(osgi.arch={arch})(osgi.os={platform})(osgi.ws={ws}))"
            for node in (unit(name), dependency):
                require(node.findtext("filter", "").strip() == selector, f"unexpected filter: {name}")
            with plugin(site, name) as fragment:
                manifest = fragment.read("META-INF/MANIFEST.MF").decode().replace("\r\n ", "")
                require("Eclipse-BundleShape: dir" in manifest and f"Fragment-Host: {HOST};" in manifest,
                        f"wrong host or shape: {name}")
                verify_about(fragment, unit(name), name)
                files = payload(fragment, "native")
            native = root / f"bundles/svnapi.javahl.{platform}.{arch}/native"
            check(arch, native)
            stages = {"native/" + p.name: p.read_bytes() for p in native.iterdir()}
            require(files == stages, f"{arch} fragment differs from staging")
            hashes = files.pop("native/SHA256SUMS").decode("ascii").splitlines()
            require(all(files.get("native/" + n) for n in (*NOTICES, jni)), "missing notices or JNI")
            expected_hashes = [hashlib.sha256(data).hexdigest() + "  " + path
                               for path, data in sorted({**jars, **files}.items())]
            require(hashes == expected_hashes, f"incorrect {arch} checksums")
            print(f"PASS: {name}: p2 selectors, host, {len(files)} native payload files and checksums")

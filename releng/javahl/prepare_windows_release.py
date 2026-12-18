"""Authenticate an official Windows JavaHL ZIP and stage a Windows p2 input.

The one public ZIP with no OSGi manifest can be used only inside candidate CI.
An explicitly approved, OSGi-ready ZIP is required for release artifacts.
"""
import argparse
import hashlib
import io
from pathlib import Path
import re
import tempfile
import zipfile

from stage_native import VERSION, NOTICES, check_api
from stage_windows import stage

MISSING_OSGI_ZIP = "6868575209c6001334297d3028987c48a45300c9c498ba9741130409053d12ab"
MISSING_OSGI_JAR = "ca6b29c52fadfb8c70d51a993407159e33de19e921c6edb8047817346a94d4a0"
MANIFEST = "META-INF/MANIFEST.MF"
API = "lib/svn-javahl.jar"
def input_pin(directory):
    pin = properties(directory / "javahl-release.properties")
    expected = pin["sha256.windows-x86_64"]
    tag = pin.get("tag.windows-x86_64", pin["tag"])
    repo = pin["repo"]
    if (repo != "updateit-co-jp/udi-javahl"
            or not re.fullmatch(rf"v{re.escape(VERSION)}(?:-windows-r[1-9][0-9]*)?", tag)
            or not re.fullmatch(r"[0-9a-f]{64}", expected)):
        raise ValueError("Windows JavaHL repository, tag or pinned SHA-256 is invalid")
    return expected, tag, repo


def digest(data):
    return hashlib.sha256(data).hexdigest()


def properties(path):
    props = {}
    for line in path.read_text(encoding="ascii").splitlines():
        if not line or line.startswith("#"):
            continue
        k, eq, v = line.partition("=")
        if not eq or k in props or not re.fullmatch(r"[a-zA-Z0-9._-]+", k):
            raise ValueError(f"invalid property in {path.name}")
        props[k] = v
    return props


def candidate_api(api):
    if digest(api) != MISSING_OSGI_JAR:
        raise ValueError("candidate-only JavaHL manifest repair is limited to one exact API JAR")
    manifest = (b"Manifest-Version: 1.0\r\nCreated-By: 21.0.13.1 (Eclipse Adoptium)\r\n"
                b"Bundle-ManifestVersion: 2\r\nBundle-SymbolicName: org.apache.subversion.javahl\r\n"
                + f"Bundle-Version: {VERSION}\r\n\r\n".encode("ascii"))
    buffer = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(api)) as src, zipfile.ZipFile(buffer, "w") as dest:
        for member in src.infolist():
            content = manifest if member.filename == MANIFEST else src.read(member)
            # Keep all entry metadata and all non-manifest entry bytes (including Java classes).
            dest.writestr(member, content)
    return buffer.getvalue()


def unpack(payload):
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        entries = {}
        directories = {"lib/", "native/"}
        for e in z.infolist():
            name = e.filename
            if name in directories and e.is_dir():
                continue
            if (name.lower() in {p.lower() for p in entries}
                    or (name not in (*NOTICES, API, "SHA256SUMS")
                        and not re.fullmatch(r"native/[a-zA-Z0-9_+.-]+\.dll", name, re.I))
                    or (e.external_attr >> 16 & 0o170000) == 0o120000
                    or not e.file_size):
                raise ValueError(f"unexpected ZIP entry: {name}")
            entries[name] = z.read(e)
    declared = {}
    for line in entries["SHA256SUMS"].decode("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match or match[2] in declared:
            raise ValueError("malformed or duplicate input SHA256SUMS entry")
        declared[match[2]] = match[1]
    expected = {k: digest(v) for k, v in entries.items() if k == API or k.startswith("native/")}
    if not all(n in entries for n in NOTICES) or API not in expected or expected != declared:
        raise ValueError("JavaHL internal SHA256SUMS does not match the API JAR and all DLLs")
    return entries


def prepare(root, source, mode):
    directory = root / "releng/javahl"
    expected, tag, repo = input_pin(directory)
    if mode == "release":
        approval = properties(directory / "windows-distribution.properties")
        if (approval.get("approved.sha256") != expected or expected == MISSING_OSGI_ZIP
                or not re.fullmatch(r"https://github\.com/updateit-co-jp/udi-subclipse/issues/\d+#issuecomment-\d+",
                                     approval.get("approval.record", ""))):
            raise ValueError("Windows redistribution has no approval for this exact OSGi-ready ZIP")
    payload = source.read_bytes()
    if digest(payload) != expected:
        raise ValueError("Windows JavaHL input ZIP SHA-256 does not match the pinned release")
    entries = unpack(payload)
    original = entries.pop(API)
    corrected = candidate_api(original) if mode == "candidate" and expected == MISSING_OSGI_ZIP else original
    provenance = [f"Input archive ({repo} {tag}, windows-x86_64): SHA-256 `{expected}`.",
                  f"Input API JAR: SHA-256 `{digest(original)}`.",
                  f"Staged API JAR: SHA-256 `{digest(corrected)}`.",
                  "All DLL bytes copied without modification; upstream SHA256SUMS were verified."]
    if corrected != original:
        provenance += ["**Validation-only candidate, not approved for upload or release.**",
                       "Subclipse added Bundle-ManifestVersion, Bundle-SymbolicName and Bundle-Version "
                       "to META-INF/MANIFEST.MF; all other JavaHL entries were copied unchanged."]
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        jar = work / "svn-javahl.jar"
        jar.write_bytes(corrected)
        check_api(jar)
        native = work / "native"
        native.mkdir()
        for name, content in entries.items():
            if not name.startswith("native/") and name not in NOTICES:
                continue
            if name == "PROVENANCE.md":
                content += ("\n\n## Subclipse packaging verification\n\n"
                            + "\n".join("- " + s for s in provenance) + "\n").encode("utf-8")
            (native / Path(name).name).write_bytes(content)
        stage(root, jar, native)
    print(f"Windows JavaHL {mode}: input SHA-256 {expected}, API SHA-256 {digest(corrected)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path, nargs="?")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--mode", choices=("candidate", "release"))
    mode.add_argument("--download-tag", action="store_true")
    args = parser.parse_args()
    try:
        root = Path(__file__).resolve().parents[2]
        if args.download_tag and not args.zip:
            print(input_pin(root / "releng/javahl")[1])
        elif args.mode and args.zip:
            prepare(root, args.zip, args.mode)
        else:
            parser.error("supply either a ZIP and --mode, or only --download-tag")
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as e:
        parser.exit(1, f"{e}\n")

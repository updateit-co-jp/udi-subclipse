"""Stage extracted, hash-pinned macOS inputs without executing Mach-O files."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

from stage_macos import NOTICES, stage

API = "lib/svn-javahl.jar"


def read_candidate(root):
    native = root / "native"
    if native.is_symlink() or (root / "lib").is_symlink():
        raise ValueError("native and lib must be real directories")
    docs = {name: root / name for name in ("SHA256SUMS", *NOTICES)}
    payload = {API: root / API}
    for item in native.iterdir():
        if not re.fullmatch(r"[A-Za-z0-9_+.-]+\.dylib", item.name):
            raise ValueError(f"unexpected macOS native entry: {item.name}")
        payload[f"native/{item.name}"] = item
    for item in (*docs.values(), *payload.values()):
        if item.is_symlink() or not item.is_file() or item.stat().st_size == 0:
            raise ValueError(f"expected nonempty regular file: {item.name}")
    declared = {}
    for line in docs["SHA256SUMS"].read_text(encoding="ascii").splitlines():
        entry = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not entry or entry[2] in declared:
            raise ValueError("malformed or duplicate input SHA256SUMS entry")
        declared[entry[2]] = entry[1]
    if set(declared) != set(payload):
        raise ValueError("input SHA256SUMS must cover exactly the API JAR and dylibs")
    for name, item in payload.items():
        with item.open("rb") as stream:
            if hashlib.sha256(stream.read()).hexdigest() != declared[name]:
                raise ValueError(f"input SHA256SUMS mismatch: {name}")
    return payload, docs


def api_contents(path):
    with zipfile.ZipFile(path) as jar:
        names = jar.namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate JavaHL API JAR member")
        return {name: jar.read(name) for name in names if not name.endswith("/")}


def prepare(repo, arm, intel):
    left, right = read_candidate(arm), read_candidate(intel)
    if api_contents(left[0][API]) != api_contents(right[0][API]):
        raise ValueError("macOS JavaHL API JAR contents differ by architecture")
    with tempfile.TemporaryDirectory() as temp:
        dirs = []
        for arch, (payload, docs) in zip(("aarch64", "x86_64"), (left, right)):
            target = Path(temp) / arch
            target.mkdir()
            dirs.append(target)
            for name, file in payload.items():
                if name != API:
                    shutil.copyfile(file, target / file.name)
            for name in NOTICES:
                shutil.copyfile(docs[name], target / name)
        stage(repo, left[0][API], *dirs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("aarch64", type=Path)
    parser.add_argument("x86_64", type=Path)
    args = parser.parse_args()
    try:
        prepare(Path(__file__).resolve().parents[2], args.aarch64, args.x86_64)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(1, f"macOS JavaHL: {error}\n")

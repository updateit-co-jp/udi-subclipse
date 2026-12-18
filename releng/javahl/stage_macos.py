"""Prepare both signed, independently reviewed macOS JavaHL payloads. Never fetch or run them."""
import argparse
import hashlib
from pathlib import Path
import shutil
import tempfile
import zipfile


VERSION = "1.15.0"
JNI = "libsvnjavahl-1.dylib"
NOTICES = ("LICENSE", "NOTICE", "PROVENANCE.md")
ARCHES = ("aarch64", "x86_64")


def regular(path):
    if path.is_symlink() or not path.is_file() or not path.stat().st_size:
        raise ValueError(f"expected a nonempty regular file (not a link): {path}")
    return path


def check_api(path):
    with zipfile.ZipFile(regular(path)) as jar:
        manifest = jar.read("META-INF/MANIFEST.MF").replace(b"\r\n", b"\n").replace(b"\n ", b"")
        attrs = manifest.partition(b"\n\n")[0].splitlines()
        for name, value in ((b"Bundle-Version", VERSION.encode()),
                            (b"Bundle-SymbolicName", b"org.apache.subversion.javahl")):
            values = [line.split(b":", 1)[1].strip() for line in attrs
                      if line.lower().startswith(name.lower() + b":")]
            if values != [value]:
                raise ValueError(f"unexpected JavaHL {name.decode()}: {values}")
        for cls in ("SVNClient", "NativeResources"):
            if not jar.getinfo(f"org/apache/subversion/javahl/{cls}.class").file_size:
                raise ValueError(f"missing JavaHL API: {cls}")


def stage(root, api, arm, intel):
    # The same preflight used by the standalone smoke test must examine the bytes being packaged.
    if not Path(__file__).with_name("preflight_native.py").is_file():
        raise ValueError("apply the JavaHL preflight (#37) before staging macOS inputs")
    from preflight_native import verify

    host = root / "bundles/svnapi.javahl"
    fragments = [root / f"bundles/svnapi.javahl.macosx.{arch}/native" for arch in ARCHES]
    targets = [host / "lib", *fragments]
    if any(p.exists() or p.is_symlink() for p in targets):
        raise ValueError("existing staging area: start with a separate clean worktree")
    scratch = root / "target"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        tmp = Path(temp)
        lib = tmp / "lib"
        lib.mkdir()
        shutil.copyfile(regular(api), lib / "svn-javahl.jar")
        check_api(lib / "svn-javahl.jar")
        adapter = regular(host / "vendor/adapter-javahl-1.9.4.jar")
        shutil.copyfile(adapter, lib / "adapter-javahl.jar")

        for arch, source in zip(ARCHES, (arm, intel)):
            native = tmp / arch
            native.mkdir()
            if source.is_symlink() or not source.is_dir():
                raise ValueError(f"expected a directory for {arch}: {source}")
            filenames = set()
            for f in sorted(source.iterdir()):
                if f.name not in NOTICES and f.suffix != ".dylib":
                    raise ValueError(f"unexpected macOS payload: {f}")
                if not f.name.isascii() or not f.name.isprintable() or "\\" in f.name:
                    raise ValueError(f"ambiguous macOS filename: {f}")
                if f.name.lower() in filenames:
                    raise ValueError(f"duplicate filename: {f.name}")
                filenames.add(f.name.lower())
                shutil.copyfile(regular(f), native / f.name)
            for name in (*NOTICES, JNI):
                regular(native / name)
            verify(f"macosx-{arch}", native)
            files = [*sorted(lib.iterdir()), *sorted(native.iterdir())]
            with (native / "SHA256SUMS").open("w", encoding="ascii", newline="\n") as out:
                for path in files:
                    folder = "lib" if path.parent == lib else "native"
                    out.write(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {folder}/{path.name}\n")

        # Publish the host last so an incomplete run cannot be mistaken for a usable adapter.
        published = []
        try:
            for source, dest in zip((tmp / ARCHES[0], tmp / ARCHES[1], lib), (*fragments, host / "lib")):
                if dest.exists() or dest.is_symlink():
                    raise ValueError(f"staging area changed: {dest}")
                source.rename(dest)
                published.append((source, dest))
        except (OSError, ValueError):
            for source, dest in reversed(published):
                dest.rename(source)
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("api", type=Path)
    parser.add_argument("aarch64", type=Path)
    parser.add_argument("x86_64", type=Path)
    args = parser.parse_args()
    try:
        stage(Path(__file__).resolve().parents[2], args.api, args.aarch64, args.x86_64)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(1, f"macOS: {error}\n")

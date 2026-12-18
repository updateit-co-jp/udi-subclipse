"""Stage reviewed JavaHL libraries for a Windows x86_64 Eclipse. Never run the inputs."""
import argparse
from pathlib import Path
import re
import zipfile

from stage_native import stage_all

JNI = "libsvnjavahl-1.dll"
ARCH = "x86_64"


def check(arch, native):
    from preflight_native import verify, WINDOWS_REDISTRIBUTABLE, WINDOWS_SYSTEM
    for p in native.iterdir():
        name = p.name.lower()
        if not name.endswith(".dll"):
            continue
        if (not re.fullmatch(r"[a-z0-9_][a-z0-9_+.-]*\.dll", name)
                or name in WINDOWS_SYSTEM or name in WINDOWS_REDISTRIBUTABLE
                or name.startswith(("api-ms-win-", "ext-ms-win-"))
                or re.fullmatch(r"con|prn|aux|nul|com[1-9]|lpt[1-9]", name.split(".", 1)[0])):
            raise ValueError(f"unexpected Windows DLL: {p.name}")
    verify("win32-" + arch, native, reject_bundled_delay=True)


def stage(root, api, source):
    if not Path(__file__).with_name("preflight_native.py").is_file():
        raise ValueError("apply the JavaHL preflight (#57) before staging Windows inputs")
    stage_all(root, api, "win32", {ARCH: source}, JNI, check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("api", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        stage(Path(__file__).resolve().parents[2], args.api, args.directory)
    except (OSError, ValueError, KeyError, ImportError, TypeError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Windows: {error} (requires preflight #57)\n")

"""Prepare both independently reviewed macOS JavaHL payloads."""
import argparse
from pathlib import Path
import zipfile

from stage_native import NOTICES, stage_all

ARCHES = ("aarch64", "x86_64")
JNI = "libsvnjavahl-1.dylib"


def check(arch, native):
    from preflight_native import verify
    verify(f"macosx-{arch}", native)


def stage(root, api, arm, intel):
    if not Path(__file__).with_name("preflight_native.py").is_file():
        raise ValueError("apply the JavaHL preflight (#37) before staging macOS inputs")
    stage_all(root, api, "macosx", dict(zip(ARCHES, (arm, intel))), JNI, check)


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

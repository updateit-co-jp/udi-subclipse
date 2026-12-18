"""Check both architecture filters and final bytes of the macOS JavaHL p2 site."""
from pathlib import Path

from stage_macos import ARCHES, JNI, check
from verify_native_site import one, verify_site


def verify(root, archive):
    verify_site(root, archive, platform="macosx", ws="cocoa", arches=ARCHES, jni=JNI, check=check,
                group_filter="(&(osgi.os=macosx)(osgi.ws=cocoa)(|(osgi.arch=aarch64)(osgi.arch=x86_64)))")


if __name__ == "__main__":
    base = Path(__file__).resolve().parents[2]
    site = one((base / "releng/javahl-macos-site/target").glob("*.zip"), "macOS site")
    verify(base, site)

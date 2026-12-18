#!/usr/bin/env python3
# Copyright (c) 2026 udi-subclipse contributors.
# SPDX-License-Identifier: EPL-1.0
"""Verify the Linux packaging and dev1 migration in an isolated Eclipse installation."""
import argparse
from pathlib import Path
import platform
import tarfile

from test_windows_eclipse import Runner, require, single


class LinuxRunner(Runner):
    fragment_name = "jp.updateit.subclipse.javahl.linux.x86_64"
    platform_label = "Linux x86_64"

    def unpack_sdk(self, dest):
        # The official Eclipse archive must have been checked against its pinned digest.
        with tarfile.open(self.args.eclipse, "r:gz") as archive:
            archive.extractall(dest, filter="data")
        return (dest / "eclipse").resolve(strict=True)

    def client_library(self, native):
        return single(native.glob("libsvn_client-1.so.[0-9]"), "bundled libsvn_client")

    def verify_modules(self, mode, pid, native):
        libraries = set()
        for line in Path(f"/proc/{pid}/maps").read_text(encoding="utf-8").splitlines():
            parts = line.split(maxsplit=5)
            if len(parts) != 6 or not parts[5].startswith("/"):
                continue
            path = Path(parts[5])
            if not path.name.startswith(("libsvn", "liblibsvnjavahl", "svnjavahl")):
                continue
            if ".so" not in path.name:
                continue
            path = path.resolve(strict=True)
            require(path.parent == native, f"external JavaHL/libsvn: {path}")
            libraries.add(path)
        if mode == "broken":
            require(not libraries, f"unexpected fallback after missing client: {libraries}")
        else:
            require({native / "libsvnjavahl-1.so", self.client_library(native)} <= libraries,
                    f"bundled JNI/libsvn_client were not both mapped: {libraries}")
        for path in sorted(libraries):
            print(f"Mapped {path}", flush=True)


def main():
    require(platform.system() == "Linux" and platform.machine() == "x86_64",
            "A native Linux x86_64 runner is required")
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("site", "work", "legacy", "eclipse", "legacy-svnkit"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    args.feature = "jp.updateit.subclipse.javahl.linux.feature.group"
    args.version = "1.15.0"
    LinuxRunner(args).execute()


if __name__ == "__main__":
    main()

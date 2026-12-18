#!/usr/bin/env python3
# Copyright (c) 2026 udi-subclipse contributors.
# SPDX-License-Identifier: EPL-1.0
"""Install local p2 repositories into isolated Eclipse SDKs and test the Win32 runtime."""

import argparse
import base64
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from zipfile import ZipFile


CORE_IU = "org.tigris.subversion.subclipse.feature.group"
CORE_BUNDLE = "org.tigris.subversion.subclipse.core"
LEGACY_IU = "org.tigris.subversion.clientadapter.svnkit.feature.feature.group"
FRAGMENT = "jp.updateit.subclipse.javahl.win32.x86_64"
PROBE = "jp.updateit.subclipse.p2smoke"
JNI = "libsvnjavahl-1.dll"
CLIENT = "libsvn_client-1.dll"
HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def p2_location(path):
    path = path.resolve(strict=True)
    if path.is_dir():
        return path.as_uri() + "/"
    return "jar:" + path.as_uri() + "!/"


def unpack(path, dest):
    # The inputs must be SHA-256-verified by the workflow before invoking the harness.
    with ZipFile(path) as archive:
        for name in archive.namelist():
            require("\\" not in name and ":" not in name
                    and not name.startswith("/") and ".." not in name.split("/"),
                    f"invalid Eclipse ZIP member: {name}")
        archive.extractall(dest)
    return dest / "eclipse"


def single(items, description):
    items = list(items)
    require(len(items) == 1, f"expected one {description}: {items}")
    return items[0]


class Runner:
    def __init__(self, args):
        self.args = args
        self.root = args.work.resolve()
        self.root.mkdir(parents=True, exist_ok=False)
        self.logs = self.root / "logs"
        self.logs.mkdir()
        self.home = self.root / "home"
        self.home.mkdir()
        self.tmp = self.root / "tmp"
        self.tmp.mkdir()
        self.fixture = self.root / "fixture"
        self.fixture.mkdir()
        self.jdk_bin = Path(os.environ["JAVA_HOME"]).resolve() / "bin"
        self.env = dict(os.environ)
        for name in ("CLASSPATH", "_JAVA_OPTIONS", "JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS"):
            self.env.pop(name, None)
        if sys.platform == "win32":
            system = Path(os.environ["SystemRoot"])
            self.env["PATH"] = os.pathsep.join(map(str, [self.jdk_bin, system / "System32", system]))
            self.env["USERPROFILE"] = str(self.home)
            for key, folder in (("APPDATA", "Roaming"), ("LOCALAPPDATA", "Local")):
                profile = self.home / "AppData" / folder
                profile.mkdir(parents=True)
                self.env[key] = str(profile)
        self.env["TEMP"] = str(self.tmp)
        self.env["TMP"] = str(self.tmp)
        self.env["HOME"] = str(self.home)
        self.empty_native_search = self.root / "empty-native-search"
        self.empty_native_search.mkdir()

    def run(self, label, command, cwd=None, timeout=240):
        print(f"== {label}", flush=True)
        log = self.logs / (label + ".log")
        with log.open("wb") as out:
            result = subprocess.run(command, cwd=cwd, env=self.env, stdout=out,
                                    stderr=subprocess.STDOUT, timeout=timeout, check=False)
        raw = log.read_bytes().decode("utf-8", errors="replace")
        print(raw, end="", flush=True)
        require(result.returncode == 0, f"{label} failed ({result.returncode}); see {log}")
        return raw

    def java_args(self, eclipse, native_search=None):
        jar = single((eclipse / "plugins").glob("org.eclipse.equinox.launcher_*.jar"), "launcher")
        native_search = native_search or self.empty_native_search
        return [str(self.jdk_bin / "java"), f"-Duser.home={self.home}",
                f"-Djava.io.tmpdir={self.tmp}", f"-Djava.library.path={native_search}",
                "-Dfile.encoding=UTF-8", "-jar", str(jar), "-nosplash", "-consoleLog", "-nl", "en"]

    def director(self, label, eclipse, *ops):
        return self.run(label, self.java_args(eclipse)
                        + ["-application", "org.eclipse.equinox.p2.director", *ops], cwd=eclipse)

    def installed_root(self, label, eclipse, feature):
        output = self.director(label, eclipse, "-listInstalledRoots")
        expression = r"^" + re.escape(feature) + r"/([^\s]+)\s*$"
        matches = re.findall(expression, output, flags=re.M)
        return single(matches, f"installed {feature} version")

    @staticmethod
    def bundle_cfg(eclipse):
        return eclipse / "configuration/org.eclipse.equinox.simpleconfigurator/bundles.info"

    def bundle(self, eclipse, name):
        cfg = self.bundle_cfg(eclipse)
        for line in cfg.read_text(encoding="utf-8").splitlines():
            parts = line.split(",")
            if parts[0] == name:
                require(len(parts) == 5 and ":" not in parts[2], f"unexpected p2 bundle path: {line}")
                src = (eclipse / parts[2]).resolve(strict=True)
                require(src.is_relative_to(eclipse), f"p2 bundle outside installation: {src}")
                return parts[1], src
        raise RuntimeError(f"missing bundle {name} in {cfg}")

    def build_probe(self, eclipse):
        _, adapter = self.bundle(eclipse, "org.tigris.subversion.clientadapter")
        output = self.root / "probe"
        output.mkdir()
        manifest = output / "manifest.mf"
        manifest.write_text(
            "Manifest-Version: 1.0\nBundle-ManifestVersion: 2\n"
            f"Bundle-SymbolicName: {PROBE};singleton:=true\nBundle-Version: 1.0.0\n"
            "Bundle-RequiredExecutionEnvironment: JavaSE-21\n"
            "Require-Bundle: org.eclipse.core.runtime,org.eclipse.equinox.app,\n"
            " org.eclipse.equinox.preferences,org.tigris.subversion.clientadapter,\n"
            " org.tigris.subversion.subclipse.core\n"
            "Import-Package: org.osgi.framework,org.osgi.service.prefs\n\n", encoding="ascii")
        plugin = output / "plugin.xml"
        plugin.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<plugin>'
            '<extension id="run" point="org.eclipse.core.runtime.applications"><application>'
            f'<run class="{PROBE}.EclipseWindowsSmoke"/></application></extension></plugin>\n',
            encoding="utf-8")
        with ZipFile(adapter) as outer:
            contents = single((n for n in outer.namelist() if re.fullmatch(r"lib/adapter-base(?:-[^/]+)?[.]jar", n)),
                              "core adapter's nested API jar")
            api = output / "adapter-base.jar"
            api.write_bytes(outer.read(contents))
        classes = output / "classes"
        classes.mkdir()
        self.run("probe-compile", [str(self.jdk_bin / "javac"), "--release", "21", "-proc:none",
                                  "-cp", os.pathsep.join([str(api), str(eclipse / "plugins" / "*")]),
                                  "-d", str(classes), str(HERE / "EclipseWindowsSmoke.java")])
        jar = output / (PROBE + "_1.0.0.jar")
        self.run("probe-jar", [str(self.jdk_bin / "jar"), "cfm", str(jar), str(manifest),
                              "-C", str(output), plugin.name, "-C", str(classes), "."])
        return jar

    def modules(self, pid):
        # Ask Win32 for the current isolated JVM's real module paths, not configured search paths.
        ps = (Path(os.environ["SystemRoot"])
              / "System32/WindowsPowerShell/v1.0/powershell.exe")
        script = ("$ErrorActionPreference='Stop'; "
                  "[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false); "
                  f"(Get-Process -Id {pid} -ErrorAction Stop).Modules | "
                  "ForEach-Object { $_.FileName }")
        encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        output = subprocess.check_output([str(ps), "-NoProfile", "-NonInteractive",
                                          "-EncodedCommand", encoded], env=self.env, timeout=20)
        return [Path(line) for line in output.decode("utf-8").splitlines() if line.strip()]

    def verify_modules(self, mode, pid, native_dir):
        paths = [p.resolve(strict=True) for p in self.modules(pid)
                 if p.name.lower().startswith(("libsvn", "svnjavahl")) and p.suffix.lower() == ".dll"]
        require(all(p.is_relative_to(native_dir) for p in paths),
                f"non-bundled native module loaded: {paths}")
        names = {p.name.lower() for p in paths}
        if mode == "broken":
            require(CLIENT not in names, f"client unexpectedly loaded: {names}")
        else:
            require({JNI, CLIENT} <= names, f"bundled JNI/libsvn not mapped: {names}")
        for p in sorted(paths):
            print(f"Loaded {p}", flush=True)

    def probe(self, mode, eclipse, jar, workspace, native_search=None, *, installed_svnkit=False):
        label = mode + ("-with-svnkit" if installed_svnkit else "")
        target = eclipse / "plugins" / jar.name
        shutil.copy2(jar, target)
        config = self.bundle_cfg(eclipse)
        rows = [row for row in config.read_text(encoding="utf-8").splitlines()
                if not row.startswith(PROBE + ",")]
        config.write_text("\n".join(rows + [f"{PROBE},1.0.0,plugins/{target.name},4,false"]) + "\n",
                          encoding="utf-8")
        core_version, _ = self.bundle(eclipse, CORE_BUNDLE)
        command = self.java_args(eclipse, native_search) + [
            "-clean", "-data", str(workspace), "-application", PROBE + ".run",
            mode, str(self.fixture), self.args.version, core_version,
            str(installed_svnkit).lower(),
        ]
        if mode == "legacy":
            raw = self.run(label, command, cwd=eclipse)
        else:
            # A fresh process is needed: native-loaded classes cache success or failure.
            _, fragment = self.bundle(eclipse, self.fragment_name)
            native = (fragment / "native").resolve(strict=True)
            log = self.logs / (label + ".log")
            print(f"== {label}", flush=True)
            with log.open("wb") as out:
                with subprocess.Popen(command, cwd=eclipse, env=self.env, stdout=out,
                                      stderr=subprocess.STDOUT) as child:
                    try:
                        ready = self.fixture / (mode + ".ready")
                        until = time.monotonic() + 165
                        while child.poll() is None and not ready.exists() and time.monotonic() < until:
                            time.sleep(0.1)
                        require(ready.exists(), f"{mode} did not reach native verification; see {log}")
                        self.verify_modules(mode, child.pid, native)
                        (self.fixture / (mode + ".checked")).touch(exist_ok=False)
                        require(child.wait(timeout=40) == 0, f"{mode} application reported failure")
                    finally:
                        if child.poll() is None:
                            child.kill()
                            child.wait()
                        raw = log.read_text(encoding="utf-8", errors="replace")
                        print(raw, end="", flush=True)
        require(f"PASS SUBCLIPSE_ECLIPSE {mode}" in raw, f"{mode} success marker not found")

    # Small platform hooks keep p2 transactions and the OSGi/FSFS probe identical.
    fragment_name = FRAGMENT
    platform_label = "Windows x64"

    def unpack_sdk(self, dest):
        return unpack(self.args.eclipse, dest).resolve(strict=True)

    def copy_installed(self, source, dest):
        target = dest / "eclipse"
        shutil.copytree(source, target)
        return target

    def client_library(self, native):
        return native / CLIENT

    def upgrade(self, candidate, fresh_version, jar, legacy_svnkit=None):
        # Start from a different installation and workspace for each dev1 profile.
        suffix = "-with-svnkit" if legacy_svnkit else ""
        upgrade = self.unpack_sdk(self.root / ("upgrade" + suffix))
        legacy = p2_location(self.args.legacy)
        legacy_ius = CORE_IU
        if legacy_svnkit:
            legacy += "," + p2_location(legacy_svnkit)
            legacy_ius += "," + LEGACY_IU
        self.director("dev1-install" + suffix, upgrade, "-repository", legacy, "-installIU", legacy_ius)
        old_version = self.installed_root("dev1-list" + suffix, upgrade, CORE_IU)
        require(old_version != fresh_version, "dev1 and candidate must have distinct p2 versions")
        if legacy_svnkit:
            old_svnkit = self.installed_root("dev1-svnkit-root", upgrade, LEGACY_IU)
        workspace = self.root / ("upgrade-workspace" + suffix)
        self.probe("legacy", upgrade, jar, workspace, installed_svnkit=bool(legacy_svnkit))
        # The old dependency repository is deliberately not passed to the replacement operation.
        self.director("replace" + suffix, upgrade, "-repository", candidate,
                      "-uninstallIU", f"{CORE_IU}/{old_version}",
                      "-installIU", CORE_IU + "," + self.args.feature)
        require(self.installed_root("replaced-list" + suffix, upgrade, CORE_IU) == fresh_version,
                "p2 did not install the same core root as the fresh install")
        if legacy_svnkit:
            require(self.installed_root("replaced-svnkit-root", upgrade, LEGACY_IU) == old_svnkit,
                    "p2 did not preserve the independent dev1 SVNKit root")
        self.probe("upgrade", upgrade, jar, workspace, installed_svnkit=bool(legacy_svnkit))

    def execute(self):
        fresh = self.unpack_sdk(self.root / "fresh")
        candidate = p2_location(self.args.site)
        self.director("fresh-install", fresh, "-repository", candidate,
                      "-installIU", CORE_IU + "," + self.args.feature)
        fresh_version = self.installed_root("fresh-list", fresh, CORE_IU)
        jar = self.build_probe(fresh)
        self.probe("fresh", fresh, jar, self.root / "fresh-workspace")
        https_tools = getattr(self.args, "https_tools", None)
        if https_tools:
            from windows_https_fixture import server
            with server(https_tools, self.fixture / "https-fixture"):
                self.probe("https-untrusted", fresh, jar, self.root / "https-untrusted-workspace")
                self.probe("https", fresh, jar, self.root / "https-workspace")
        self.upgrade(candidate, fresh_version, jar)
        if self.args.legacy_svnkit:
            # No fixture files (including the working copy) carry over from the JavaHL seed.
            self.fixture = self.root / "fixture-with-svnkit"
            self.fixture.mkdir()
            self.upgrade(candidate, fresh_version, jar, self.args.legacy_svnkit)

        # Use a second fresh process and profile. Deliberately remove only the fragment's
        # client DLL; keep a complete, valid native alternative on java.library.path.
        broken = self.copy_installed(fresh, self.root / "broken")
        _, fragment = self.bundle(broken, self.fragment_name)
        native = fragment / "native"
        alternative = self.root / "available-alternative"
        shutil.copytree(native, alternative)
        self.client_library(native).unlink()
        self.probe("broken", broken, jar, self.root / "broken-workspace", alternative)
        print(f"PASS: {self.platform_label} Eclipse p2 install, dev1 replacement, JavaHL operations and no fallback")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("site", "work", "legacy", "eclipse"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--legacy-svnkit", type=Path)
    parser.add_argument("--https-tools", type=Path)
    parser.add_argument("--feature", required=True)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    require(sys.platform == "win32" and os.environ.get("PROCESSOR_ARCHITECTURE") == "AMD64",
            "Windows x64 test runner required")
    Runner(args).execute()


if __name__ == "__main__":
    main()
